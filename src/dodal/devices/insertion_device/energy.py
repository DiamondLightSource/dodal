import asyncio

from bluesky.protocols import Flyable, Movable, Preparable
from ophyd_async.core import (
    AsyncStatus,
    FlyMotorInfo,
    Reference,
    StandardReadable,
    StandardReadableFormat,
    WatchableAsyncStatus,
    error_if_none,
    soft_signal_rw,
)
from ophyd_async.epics.motor import Motor

from dodal.devices.insertion_device import (
    MAXIMUM_MOVE_TIME,
    Apple2Controller,
    Apple2Type,
)
from dodal.log import LOGGER


class InsertionDeviceEnergy(StandardReadable, Movable[float], Preparable, Flyable):
    """Apple2 ID energy movable device."""

    def __init__(
        self, id_controller: Apple2Controller[Apple2Type], name: str = ""
    ) -> None:
        self.energy = Reference(id_controller.energy)
        self.id_controller = Reference(id_controller)
        super().__init__(name=name)

        self.add_readables([self.energy()], StandardReadableFormat.HINTED_SIGNAL)
        # The gap is flown by prepare/kickoff/complete but is not a child, so stage
        # it with this device: ophyd-async>=0.22 flyers must be staged before prepare.
        self._stage_funcs += (self._stage_gap,)
        self._unstage_funcs += (self._unstage_gap,)

    async def _stage_gap(self) -> None:
        await self.id_controller().apple2_ref().gap_ref().stage()

    async def _unstage_gap(self) -> None:
        await self.id_controller().apple2_ref().gap_ref().unstage()

    @AsyncStatus.wrap
    async def set(self, energy: float) -> None:
        LOGGER.info(f"Setting insertion device energy to {energy}.")
        await self.energy().set(energy, timeout=MAXIMUM_MOVE_TIME)

    @AsyncStatus.wrap
    async def prepare(self, value: FlyMotorInfo) -> None:
        """Convert FlyMotorInfo from energy to gap motion and move phase motor to mid point."""
        mid_energy = (value.start_position + value.end_position) / 2.0
        id_controller = self.id_controller()
        LOGGER.info(
            f"Preparing for fly energy scan, move {id_controller.apple2_ref().phase_ref()} to {mid_energy}"
        )
        await self.set(energy=mid_energy)
        current_pol = await id_controller.polarisation_setpoint.get_value()
        start_position = id_controller.gap_energy_motor_converter(
            value=value.start_position,
            pol=current_pol,
        )
        end_position = id_controller.gap_energy_motor_converter(
            value=value.end_position, pol=current_pol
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
        await id_controller.apple2_ref().gap_ref().prepare(value=gap_fly_motor_info)

    @AsyncStatus.wrap
    async def kickoff(self):
        await self.id_controller().apple2_ref().gap_ref().kickoff()

    def complete(self) -> WatchableAsyncStatus:
        return self.id_controller().apple2_ref().gap_ref().complete()

    async def get_id_acceleration_time(self) -> float:
        return (
            await self.id_controller()
            .apple2_ref()
            .gap_ref()
            .acceleration_time.get_value()
        )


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
                self.id_energy().energy(),
                self.mono_energy().user_readback,
            ],
            StandardReadableFormat.HINTED_SIGNAL,
        )

        with self.add_children_as_readables(StandardReadableFormat.CONFIG_SIGNAL):
            self.id_energy_offset = soft_signal_rw(float, initial_value=0)
        super().__init__(name=name)
        # Both flyers are references rather than children, so stage them with this
        # device: ophyd-async>=0.22 flyers must be staged before prepare.
        self._stage_funcs += (self._stage_flyers,)
        self._unstage_funcs += (self._unstage_flyers,)

    async def _stage_flyers(self) -> None:
        await asyncio.gather(self.id_energy().stage(), self.mono_energy().stage())

    async def _unstage_flyers(self) -> None:
        await asyncio.gather(self.id_energy().unstage(), self.mono_energy().unstage())

    @AsyncStatus.wrap
    async def set(self, energy: float) -> None:
        LOGGER.info(f"Moving {self.name} energy to {energy}.")
        await asyncio.gather(
            self.id_energy().set(
                energy=energy + await self.id_energy_offset.get_value()
            ),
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
