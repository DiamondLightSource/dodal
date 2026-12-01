from ophyd_async.core import StandardReadable
from ophyd_async.epics.motor import Motor

from dodal.devices.motors import XYStage, XYZThetaStage


class GTSStage(XYZThetaStage):
    """The K11 GTS sample stage: x, y, z, rotation, pitch and roll.

    The three y jacks behind the pitch and roll axes are available but not read by
    default.
    """

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables():
            self.pitch = Motor(prefix + "PITCH")
            self.roll = Motor(prefix + "ROLL")
        self.y1 = Motor(prefix + "Y1")
        self.y2 = Motor(prefix + "Y2")
        self.y3 = Motor(prefix + "Y3")
        super().__init__(prefix, name, theta_infix="ROT")


class SmaractStage(XYStage):
    """SmarAct stage with x and y translations and rotations about x and z."""

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables():
            self.x_rot = Motor(prefix + "XROT")
            self.z_rot = Motor(prefix + "ZROT")
        super().__init__(prefix, name)


class YPitchRollStage(StandardReadable):
    """Three-axis stage with a y translation, pitch and roll."""

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables():
            self.y = Motor(prefix + "Y")
            self.pitch = Motor(prefix + "PITCH")
            self.roll = Motor(prefix + "ROLL")
        super().__init__(name=name)


class ImagingRail(StandardReadable):
    """Rail carrying the PCO imaging camera, with its focus motor."""

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables():
            self.x = Motor(prefix + "X")
            self.z = Motor(prefix + "Z")
            self.focus = Motor(prefix + "PCO01:FOCUS")
        super().__init__(name=name)
