from collections.abc import Awaitable, Callable
from pathlib import Path

import numpy as np
from daq_config_server.client import ConfigClient
from ophyd_async.core import SignalR, derived_signal_r, soft_signal_rw

from dodal.devices.insertion_device import (
    MAXIMUM_MOVE_TIME,
    Apple2Controller,
    Apple2PhasesVal,
    Apple2Val,
    UndulatorGap,
    UndulatorJawPhase,
    UndulatorPhaseAxes,
)
from dodal.devices.insertion_device.energy_motor_lookup import (
    ConfigServerEnergyMotorLookup,
)
from dodal.devices.insertion_device.enum import Pol
from dodal.devices.insertion_device.lookup_table_models import (
    DEFAULT_GAP_FILE,
    DEFAULT_PHASE_FILE,
    LookupTableColumnConfig,
    Source,
)
from dodal.devices.movable import CallbackMovable

ROW_PHASE_MOTOR_TOLERANCE = 0.004
MAXIMUM_ROW_PHASE_MOTOR_POSITION = 24.0
MAXIMUM_GAP_MOTOR_POSITION = 100
DEFAULT_JAW_PHASE_POLY_PARAMS = [1.0 / 7.5, -120.0 / 7.5]
ALPHA_OFFSET = 180


class I10Apple2Controller(Apple2Controller[UndulatorPhaseAxes]):
    """I10Apple2Controller is a extension of Apple2Controller which provide linear
    arbitrary angle control.

    Args:
        prefix (str): The insertion device PV prefix.
        source (str): The value in the lookup tables' Source column for this ID.
        config_client (ConfigClient): The config server client.
        look_up_table_dir (str): The directory containing the lookup tables.
        jaw_phase_limit (float, optional): The maximum allowed jaw_phase movement.
            The default is 12.0
        jaw_phase_poly_param (list[float], optional): polynomial parameters highest
            power first. The default is DEFAULT_JAW_PHASE_POLY_PARAMS
        angle_threshold_deg (float, optional): The angle threshold to switch between
            0-180 and 180-360 range. The default is 30.0
        units (str, optional): the units of this device. Defaults to eV.
        name (str, optional): New device name.
    """

    def __init__(
        self,
        prefix: str,
        source: str,
        config_client: ConfigClient,
        look_up_table_dir: str,
        jaw_phase_limit: float = 12.0,
        jaw_phase_poly_param: list[float] = DEFAULT_JAW_PHASE_POLY_PARAMS,
        angle_threshold_deg=30.0,
        units: str = "eV",
        name: str = "",
    ) -> None:
        lut_config = LookupTableColumnConfig(
            source=Source(column="Source", value=source)
        )
        self.gap_energy_motor_lut = ConfigServerEnergyMotorLookup(
            config_client=config_client,
            lut_config=lut_config,
            path=Path(look_up_table_dir, DEFAULT_GAP_FILE),
        )
        self.phase_energy_motor_lut = ConfigServerEnergyMotorLookup(
            config_client=config_client,
            lut_config=lut_config,
            path=Path(look_up_table_dir, DEFAULT_PHASE_FILE),
        )
        super().__init__(
            gap=UndulatorGap(prefix=prefix),
            phase=UndulatorPhaseAxes(
                prefix=prefix,
                top_outer="RPQ1",
                top_inner="RPQ2",
                btm_inner="RPQ3",
                btm_outer="RPQ4",
            ),
            gap_energy_motor_converter=self.gap_energy_motor_lut.find_value_in_lookup_table,
            phase_energy_motor_converter=self.phase_energy_motor_lut.find_value_in_lookup_table,
            units=units,
            name=name,
        )
        self.jaw_phase_from_angle = np.poly1d(jaw_phase_poly_param)
        self.angle_threshold_deg = angle_threshold_deg
        self.jaw_phase_limit = jaw_phase_limit
        with self.add_children_as_readables():
            self.jaw_phase = UndulatorJawPhase(prefix=prefix, move_pv="JAW")

        # Not added as a readable, since its readback raises when not in LA mode.
        self.linear_arbitrary_angle = LinearArbitraryAngle(
            read_angle=self._read_linear_arbitrary_angle,
            move_callback=self._set_linear_arbitrary_angle,
            polarisation=self.polarisation.user_readback,
        )

    def _read_linear_arbitrary_angle(self, pol_angle: float, pol: Pol) -> float:
        self._raise_if_not_la(pol)
        return pol_angle

    async def _set_linear_arbitrary_angle(self, pol_angle: float) -> None:
        pol = await self.polarisation.user_readback.get_value()
        self._raise_if_not_la(pol)
        # Moving to real angle which is 210 to 30.
        alpha_real = (
            pol_angle
            if pol_angle > self.angle_threshold_deg
            else pol_angle + ALPHA_OFFSET
        )
        jaw_phase = self.jaw_phase_from_angle(alpha_real)
        if abs(jaw_phase) > self.jaw_phase_limit:
            raise RuntimeError(
                f"jaw_phase position for angle ({pol_angle}) is outside permitted range"
                f" [-{self.jaw_phase_limit}, {self.jaw_phase_limit}]"
            )
        await self.jaw_phase.set(jaw_phase)
        await self.linear_arbitrary_angle.user_setpoint.set(pol_angle)

    def _get_apple2_value(self, gap: float, phase: float, pol: Pol) -> Apple2Val:
        phase3 = phase * (-1 if pol == Pol.LA else 1)
        return Apple2Val(
            gap=gap,
            phase=Apple2PhasesVal(
                top_outer=phase,
                top_inner=0.0,
                btm_inner=phase3,
                btm_outer=0.0,
            ),
        )

    async def _set_motors_from_energy_and_polarisation(
        self, energy: float, pol: Pol
    ) -> None:
        await super()._set_motors_from_energy_and_polarisation(energy, pol)
        if pol != Pol.LA:
            await self.jaw_phase.set(0)

    def _raise_if_not_la(self, pol: Pol) -> None:
        if pol != Pol.LA:
            raise RuntimeError(
                "Angle control is not available in polarisation"
                + f" {pol} with {self.name}"
            )


class LinearArbitraryAngle(CallbackMovable[float]):
    """Polarisation angle of the Apple2 undulator in Linear Arbitrary (LA) mode.

    The setpoint holds the requested angle. Reading or moving it raises an error if
    the ID is not in LA polarisation.

    Args:
        read_angle: Function to calculate the angle readback. It is called with
            keyword arguments ``pol_angle`` (the setpoint) and ``pol`` (the
            polarisation readback).
        move_callback: Async callable that moves to a new angle.
        polarisation (SignalR[Pol]): The polarisation readback.
        move_timeout (float | None, optional): Timeout for a move. Defaults to
            MAXIMUM_MOVE_TIME.
        name (str, optional): New device name.
    """

    def __init__(
        self,
        read_angle: Callable[..., float],
        move_callback: Callable[[float], Awaitable[None]],
        polarisation: SignalR[Pol],
        move_timeout: float | None = MAXIMUM_MOVE_TIME,
        name: str = "",
    ) -> None:
        user_setpoint = soft_signal_rw(float, initial_value=None)
        super().__init__(
            user_setpoint=user_setpoint,
            user_readback=derived_signal_r(
                read_angle, pol_angle=user_setpoint, pol=polarisation
            ),
            move_callback=move_callback,
            move_timeout=move_timeout,
            name=name,
        )
