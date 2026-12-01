from ophyd_async.core import StandardReadable
from ophyd_async.epics.core import epics_signal_r


class DetectorRobotPosition(StandardReadable):
    """Read-only position of the robot arm carrying the diffraction detector.

    The position is given both in detector coordinates (alpha, beta, gamma, radius)
    and in the robot's user frame (x, y, z, rx, ry, rz).

    Args:
        prefix: PV prefix of the robot, e.g. "BL11K-MO-ROBOT-01:".
        name: Name of the device.
    """

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables():
            self.alpha = epics_signal_r(float, prefix + "ALPHA")
            self.beta = epics_signal_r(float, prefix + "BETA")
            self.gamma = epics_signal_r(float, prefix + "GAMMA")
            self.radius = epics_signal_r(float, prefix + "RADIUS")
            self.x = epics_signal_r(float, prefix + "X")
            self.y = epics_signal_r(float, prefix + "Y")
            self.z = epics_signal_r(float, prefix + "Z")
            self.rx = epics_signal_r(float, prefix + "RX")
            self.ry = epics_signal_r(float, prefix + "RY")
            self.rz = epics_signal_r(float, prefix + "RZ")
        super().__init__(name=name)
