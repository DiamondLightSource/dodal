from bluesky.protocols import Movable
from ophyd_async.core import AsyncStatus, StandardReadable
from ophyd_async.epics.core import epics_signal_r, epics_signal_rw


class FrontEndShutter(StandardReadable, Movable[str]):
    """Beamline-side control of the front end shutter.

    Demands are sent to the beamline control PV (BLCON) and the state is read from the
    status PV.

    Args:
        prefix: PV prefix of the front end beam control, e.g. "FE11K-CS-BEAM-01:".
        name: Name of the device.
    """

    def __init__(self, prefix: str, name: str = "") -> None:
        self.control = epics_signal_rw(str, prefix + "BLCON")
        with self.add_children_as_readables():
            self.status = epics_signal_r(str, prefix + "STA")
        super().__init__(name=name)

    @AsyncStatus.wrap
    async def set(self, value: str) -> None:
        await self.control.set(value)


class FrontEndStatus(StandardReadable):
    """Read-only status of the front end absorber and shutters.

    Args:
        prefix: Front end prefix, e.g. "FE11K".
        name: Name of the device.
    """

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables():
            self.absorber = epics_signal_r(str, f"{prefix}-RS-ABSB-01:STA")
            self.shutter = epics_signal_r(str, f"{prefix}-PS-SHTR-01:STA")
            self.port_shutter = epics_signal_r(str, f"{prefix}-PS-SHTR-02:STA")
        super().__init__(name=name)
