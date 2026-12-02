import asyncio
from collections.abc import Awaitable, Callable

from bluesky.protocols import Flyable, Movable, Preparable
from ophyd_async.core import (
    AsyncStatus,
    FlyMotorInfo,
    Reference,
    SignalR,
    StandardReadable,
    StandardReadableFormat,
    WatchableAsyncStatus,
    derived_signal_r,
    error_if_none,
    soft_signal_rw,
)
from ophyd_async.epics.motor import Motor

from dodal.devices.insertion_device.apple2_undulator_base import MAXIMUM_MOVE_TIME
from dodal.devices.insertion_device.apple2_undulator_gap import UndulatorGap
from dodal.devices.insertion_device.enum import Pol
from dodal.devices.movable import CallbackMovable
from dodal.log import LOGGER


class InsertionDeviceEnergy(CallbackMovable[float], Preparable, Flyable):
    """Apple2 ID energy as a standard movable that can also be flown.

    The setpoint holds the requested energy. The readback is calculated by
    ``read_energy``, e.g. from the gap position via an inverse lookup, or simply the
    setpoint. Fly scans are done by converting the energy range to a gap range and
    flying the gap motor.

    Args:
        read_energy: Function to calculate the energy readback. It is called with
            keyword arguments ``energy`` (the setpoint), ``pol`` (the polarisation
            readback) and ``gap`` (the gap readback).
        move_callback: Async callable that moves the ID to a new energy.
        gap (UndulatorGap): The gap motor, used for the readback and fly scans.
        polarisation (SignalR[Pol]): The polarisation readback.
        energy_to_gap: Async callable converting an energy to a gap position for the
            current polarisation.
        units (str, optional): The energy units. Defaults to eV.
        move_timeout (float | None, optional): Timeout for an energy move. Defaults
            to MAXIMUM_MOVE_TIME.
        name (str, optional): Name of the device.
    """

    def __init__(
        self,
        read_energy: Callable[..., float],
        move_callback: Callable[[float], Awaitable[None]],
        gap: UndulatorGap,
        polarisation: SignalR[Pol],
        energy_to_gap: Callable[[float], Awaitable[float]],
        units: str = "eV",
        move_timeout: float | None = MAXIMUM_MOVE_TIME,
        name: str = "",
    ) -> None:
        self._gap_ref = Reference(gap)
        self._energy_to_gap = energy_to_gap
        user_setpoint = soft_signal_rw(float, initial_value=None, units=units)
        user_readback = derived_signal_r(
            read_energy,
            energy=user_setpoint,
            pol=polarisation,
            gap=gap.user_readback,
            derived_units=units,
        )
        super().__init__(
            user_setpoint=user_setpoint,
            user_readback=user_readback,
            move_callback=move_callback,
            move_timeout=move_timeout,
            name=name,
        )

    @AsyncStatus.wrap
    async def prepare(self, value: FlyMotorInfo) -> None:
        """Move to the mid point energy, then convert FlyMotorInfo from energy to gap
        and prepare the gap motor.
        """
        mid_energy = (value.start_position + value.end_position) / 2.0
        LOGGER.info(
            f"Preparing {self.name} for fly energy scan, moving to {mid_energy}"
        )
        await self.set(mid_energy)
        start_position, end_position = await asyncio.gather(
            self._energy_to_gap(value.start_position),
            self._energy_to_gap(value.end_position),
        )
        gap_fly_motor_info = FlyMotorInfo(
            start_position=start_position,
            end_position=end_position,
            time_for_move=value.time_for_move,
        )
        LOGGER.info(
            f"Flyscan info in energy: {value}. "
            + f"Flyscan info in gap: {gap_fly_motor_info}. "
            + f"Speed: {gap_fly_motor_info.speed}."
        )
        await self._gap_ref().prepare(value=gap_fly_motor_info)

    @AsyncStatus.wrap
    async def kickoff(self):
        await self._gap_ref().kickoff()

    def complete(self) -> WatchableAsyncStatus:
        return self._gap_ref().complete()

    async def get_id_acceleration_time(self) -> float:
        return await self._gap_ref().acceleration_time.get_value()


class BeamEnergy(StandardReadable, Movable[float], Preparable, Flyable):
    """Compound device to set both ID and energy motor at the same time with an option to add an offset.

    Args:
        id_energy (InsertionDeviceEnergy): An InsertionDeviceEnergy device.
        mono (Motor): A Motor(energy) device.
        name: New device name.
    """

    def __init__(
        self, id_energy: InsertionDeviceEnergy, mono: Motor, name: str = ""
    ) -> None:
        self.id_energy = Reference(id_energy)
        self.mono_energy = Reference(mono)

        self.add_readables(
            [
                id_energy.user_readback,
                mono.user_readback,
            ],
            StandardReadableFormat.HINTED_SIGNAL,
        )

        with self.add_children_as_readables(StandardReadableFormat.CONFIG_SIGNAL):
            self.id_energy_offset = soft_signal_rw(float, initial_value=0)
        self._fly_status: AsyncStatus | None = None
        super().__init__(name=name)

    @AsyncStatus.wrap
    async def set(self, energy: float) -> None:
        LOGGER.info(f"Moving {self.name} energy to {energy}.")
        await asyncio.gather(
            self.id_energy().set(energy + await self.id_energy_offset.get_value()),
            self.mono_energy().set(energy),
        )

    @AsyncStatus.wrap
    async def prepare(self, value: FlyMotorInfo) -> None:
        await asyncio.gather(
            self.id_energy().prepare(value), self.mono_energy().prepare(value)
        )

    @AsyncStatus.wrap
    async def kickoff(self):
        pgm_acceleration_time, gap_acceleration_time = await asyncio.gather(
            self.mono_energy().acceleration_time.get_value(),
            self.id_energy().get_id_acceleration_time(),
        )

        (t_first, first), (t_second, second) = sorted(
            [
                (gap_acceleration_time, self.id_energy()),
                (pgm_acceleration_time, self.mono_energy()),
            ],
            key=lambda x: x[0],
            reverse=True,
        )

        first_kickoff = first.kickoff()

        if delay := t_first - t_second:
            await asyncio.sleep(delay)

        await second.kickoff()
        await first_kickoff

        self._fly_status = self._combined_fly_status()

    def complete(self) -> AsyncStatus:
        """Stop when both pgm and id is done moving."""
        fly_status = error_if_none(self._fly_status, "kickoff not called")
        return fly_status

    @AsyncStatus.wrap
    async def _combined_fly_status(self):
        status_pgm = self.mono_energy().complete()
        status_id = self.id_energy().complete()
        await asyncio.gather(status_pgm, status_id)
