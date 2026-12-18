import asyncio
import math
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from bluesky.protocols import Preparable, Stageable
from daq_config_server.client import ConfigClient
from daq_config_server.models.i15_1.temperature_calibration import (
    TemperatureCalibration,
)
from daq_config_server.models.i15_1.xpdf_parameters import (
    TemperatureControllerParams,
)
from ophyd_async.core import (
    AsyncStatus,
    MovableLogic,
    Reference,
    SignalR,
    SignalRW,
    StandardMovable,
    StandardReadable,
    TimeoutCalculator,
    derived_signal_rw,
    set_and_wait_for_other_value,
    soft_signal_rw,
)
from ophyd_async.core import StandardReadableFormat as Format
from ophyd_async.epics.core import epics_signal_r, epics_signal_rw

from dodal.common.enums import ValveState
from dodal.devices.beamlines.i15_1.safe_or_beam_positioner import SafeOrBeamPositioner
from dodal.log import LOGGER


@dataclass
class TemperatureMoveLogic(MovableLogic[float]):
    pneumatic: SignalR[ValveState]
    settle_time_s: SignalRW[float]
    rbv_tolerance: SignalRW[float]

    # We could work this out better based on ramp rate but would need more calibration
    # to make sure it's accurate, for now an hour is fine
    TIMEOUT = 60 * 60

    async def ensure_stopped(self):
        await self.setpoint.set(0)

    async def move(self, new_position: float, timeout: TimeoutCalculator) -> None:
        pneumatic_state = await self.pneumatic.get_value()
        if new_position > 0 and pneumatic_state != ValveState.OPEN:
            raise ValueError("Blower cannot be turned on pneumatic is not open")

        # If we're turning the blower off we do not need to wait as the temperature
        # reading is just the latent heat in the device and the sample is not being heated
        if new_position == 0:
            await self.setpoint.set(0)
        else:
            rbv_tolerance = await self.rbv_tolerance.get_value()
            await set_and_wait_for_other_value(
                self.setpoint,
                new_position,
                self.readback,
                lambda v: math.isclose(v, new_position, abs_tol=rbv_tolerance),
                timeout=self.TIMEOUT,
            )
            settle_time = self.settle_time_s.get_value()
            LOGGER.info(
                f"Temp setpoint {self.readback} reached, waiting settle time {settle_time}"
            )
            await asyncio.sleep(await settle_time)


class Temperature(StandardReadable, StandardMovable[float]):
    def __init__(
        self,
        prefix: str,
        pneumatic_pv: str,
        settle_time_s: Reference[SignalRW[float]],
        rbv_tolerance: Reference[SignalRW[float]],
    ) -> None:
        with self.add_children_as_readables(format=Format.HINTED_SIGNAL):
            self._temperature_rbv = epics_signal_r(float, f"{prefix}PV:RBV")

        with self.add_children_as_readables(format=Format.CONFIG_SIGNAL):
            self._temperature_sp = epics_signal_rw(float, f"{prefix}SP")
            self._pneumatic = epics_signal_r(ValveState, pneumatic_pv)

        self._settle_time_s = settle_time_s
        self._rbv_tolerance = rbv_tolerance
        super().__init__()

    @cached_property
    def logic(self) -> MovableLogic:
        return TemperatureMoveLogic(
            setpoint=self._temperature_sp,
            readback=self._temperature_rbv,
            pneumatic=self._pneumatic,
            settle_time_s=self._settle_time_s(),
            rbv_tolerance=self._rbv_tolerance(),
        )


class Blower(SafeOrBeamPositioner, Preparable, Stageable):
    """Blows hot air on to the sample, can be moved out of the beam to allow room for
    a robot load.

    Temperatures are set in C. When a temperature is set the device will wait until the
    readback temperature is within `rbv_tolerance` of the setpoint and then wait a
    settle time as defined in `settle_time_s`.

    Setting a temperature of 0 will turn the blower off.

    For safety reasons the heater should only be turned on (set to a >0 temperature) if
    the given pneumatic is open to allow airflow.
    """

    DEFAULT_SETTLE_TIME = 180
    DEFAULT_RBV_TOLERANCE = 1

    def __init__(
        self,
        prefix: str,
        motion_pv: str,
        pneumatic_pv: str,
        config_client: ConfigClient,
        xpdf_parameters_path: str,
        name: str = "",
    ):
        self.ramp_rate_c_per_sec = epics_signal_rw(
            float, f"{prefix}RR", f"{prefix}RR:RBV"
        )

        self.settle_time_s = soft_signal_rw(float, self.DEFAULT_SETTLE_TIME)
        self.rbv_tolerance = soft_signal_rw(float, self.DEFAULT_RBV_TOLERANCE)
        self.temperature_calibration_path = soft_signal_rw(str, "")

        with self.add_children_as_readables():
            self.raw_temperature = Temperature(
                prefix,
                pneumatic_pv,
                Reference(self.settle_time_s),
                Reference(self.rbv_tolerance),
            )
            self.temperature = derived_signal_rw(
                raw_to_derived=self.get_temperature,
                set_derived=self.set_temperature,
                raw_temperature=self.raw_temperature,
                temperature_calibration_path=self.temperature_calibration_path,
            )

        super().__init__(motion_pv, config_client, xpdf_parameters_path, name)

    def get_temperature_calibration(self, filepath: str) -> TemperatureCalibration:
        return self.config_client.get_file_contents(
            filepath, desired_return_type=TemperatureCalibration
        )

    def get_config(self) -> TemperatureControllerParams:
        return self.get_full_config().blower

    def get_temperature(
        self,
        raw_temperature: float,
        temperature_calibration_path: str,
    ) -> float:
        if temperature_calibration_path:
            calibration = self.get_temperature_calibration(temperature_calibration_path)
            return calibration.real_to_setpoint.inverse_calc(raw_temperature)
        return raw_temperature

    async def set_temperature(self, desired_temp: float):
        if calibration_path := await self.temperature_calibration_path.get_value():
            calibration = self.get_temperature_calibration(calibration_path)
            raw_temp = calibration.real_to_setpoint.calc(desired_temp)
        else:
            raw_temp = desired_temp
        await self.raw_temperature.set(raw_temp)

    @AsyncStatus.wrap
    async def prepare(self, value: Path):
        self.config_client.reset_cache()
        assert value.is_file(), f"File path {value} does not exist."
        await self.temperature_calibration_path.set(str(value))

    @AsyncStatus.wrap
    async def unstage(self):
        await self.temperature_calibration_path.set("")
