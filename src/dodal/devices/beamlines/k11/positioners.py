from bluesky.protocols import Movable
from ophyd_async.core import AsyncStatus, StandardReadable
from ophyd_async.epics.core import epics_signal_rw
from ophyd_async.epics.motor import Motor


class MotorWithPositions(StandardReadable, Movable[str]):
    """A single motor with a table of named positions, e.g. a filter stick.

    Positions are handled as strings rather than an enum because the K11 position
    tables are edited in EPICS and are not fixed. Moving the device selects a named
    position. The motor can still be moved directly.

    Args:
        prefix: PV prefix of the device, e.g. "BL11K-AL-ATTN-02:".
        motor_suffix: Suffix of the motor record.
        positioner_suffix: Suffix of the named position PV.
        name: Name of the device.
    """

    def __init__(
        self,
        prefix: str,
        motor_suffix: str = "Y",
        positioner_suffix: str = "MP:SELECT",
        name: str = "",
    ) -> None:
        with self.add_children_as_readables():
            self.motor = Motor(prefix + motor_suffix)
            self.position = epics_signal_rw(str, prefix + positioner_suffix)
        super().__init__(name=name)

    @AsyncStatus.wrap
    async def set(self, value: str) -> None:
        await self.position.set(value)
