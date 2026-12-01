from ophyd_async.core import StandardReadable, StandardReadableFormat
from ophyd_async.epics.core import epics_signal_r
from ophyd_async.epics.motor import Motor


class K11Mirror(StandardReadable):
    """One of the K11 mirrors M1-M4.

    The virtual axes (x, y, roll, pitch, yaw) are read during scans. The raw jacks
    they are built from (x1, x2, y1, y2, y3) are available but not read by default.

    Args:
        prefix: PV prefix of the mirror, e.g. "BL11K-OP-MR-01:".
        bendable: Whether the mirror has upstream/downstream benders (M2, M4).
        gutter_fins: Whether the mirror has gutter fin thermocouples (M1, M3).
        name: Name of the device.
    """

    def __init__(
        self,
        prefix: str,
        bendable: bool = False,
        gutter_fins: bool = False,
        name: str = "",
    ) -> None:
        with self.add_children_as_readables():
            self.x = Motor(prefix + "X")
            self.y = Motor(prefix + "Y")
            self.roll = Motor(prefix + "ROLL")
            self.pitch = Motor(prefix + "PITCH")
            self.yaw = Motor(prefix + "YAW")
            if bendable:
                self.bend_upstream = Motor(prefix + "BENDUS")
                self.bend_downstream = Motor(prefix + "BENDDS")
            self.temp_x1 = epics_signal_r(float, prefix + "TEMP:X1")
            self.temp_x2 = epics_signal_r(float, prefix + "TEMP:X2")
            self.temp_mask = epics_signal_r(float, prefix + "TEMP:MSK")
            self.temp_mask_spare = epics_signal_r(float, prefix + "TEMP:MSKSPR")
            if gutter_fins:
                self.temp_fin_upstream = epics_signal_r(float, prefix + "TEMP:GFNU")
                self.temp_fin_downstream = epics_signal_r(float, prefix + "TEMP:GFND")

        self.x1 = Motor(prefix + "X1")
        self.x2 = Motor(prefix + "X2")
        self.y1 = Motor(prefix + "Y1")
        self.y2 = Motor(prefix + "Y2")
        self.y3 = Motor(prefix + "Y3")
        super().__init__(name=name)


class KBBendableMirror(StandardReadable):
    """A single bendable mirror (VFM or HFM) of the K11 KB pair."""

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables():
            self.pitch = Motor(prefix + "PITCH")
            self.bend_upstream = Motor(prefix + "BENDUS")
            self.bend_downstream = Motor(prefix + "BENDDS")
        super().__init__(name=name)


class K11KBMirrors(StandardReadable):
    """The K11 Kirkpatrick-Baez mirror pair.

    The x and y motors here are the raw KB stage axes. The coordinate system motors
    (CS:X and CS:Y) which move the beam in the sample frame are exposed separately as
    kb_x and kb_y in the K11 beamline module. The coefficients of the kinematic
    transform between the two are recorded as configuration.

    Args:
        prefix: PV prefix of the KB mirrors, e.g. "BL11K-OP-KBM-01:".
        name: Name of the device.
    """

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables():
            self.x = Motor(prefix + "X")
            self.y = Motor(prefix + "Y")
            self.vfm = KBBendableMirror(prefix + "VFM:")
            self.hfm = KBBendableMirror(prefix + "HFM:")

        with self.add_children_as_readables(StandardReadableFormat.CONFIG_SIGNAL):
            self.cs_x_kbx_scale = epics_signal_r(float, prefix + "CS:X:KBXSCALE")
            self.cs_x_kby_scale = epics_signal_r(float, prefix + "CS:X:KBYSCALE")
            self.cs_x_offset = epics_signal_r(float, prefix + "CS:X:OFFSET")
            self.cs_y_kbx_scale = epics_signal_r(float, prefix + "CS:Y:KBXSCALE")
            self.cs_y_kby_scale = epics_signal_r(float, prefix + "CS:Y:KBYSCALE")
            self.cs_y_offset = epics_signal_r(float, prefix + "CS:Y:OFFSET")
        super().__init__(name=name)
