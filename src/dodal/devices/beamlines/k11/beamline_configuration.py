from ophyd_async.core import StandardReadable, StandardReadableFormat
from ophyd_async.epics.core import epics_signal_r


class ImagingConfiguration(StandardReadable):
    """The configuration the beamline was last set up with for imaging.

    Args:
        prefix: PV prefix of the imaging settings, e.g. "BL11K-BL-SET-01:".
        name: Name of the device.
    """

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables(StandardReadableFormat.CONFIG_SIGNAL):
            self.beam = epics_signal_r(str, prefix + "IMG:SET:SELECT")
            self.type = epics_signal_r(str, prefix + "IMG:TYPE:SET:SELECT")
            self.m3 = epics_signal_r(str, prefix + "IMG:M3:SET:SELECT")
            self.m4 = epics_signal_r(str, prefix + "IMG:M4:SET:SELECT")
            self.filter = epics_signal_r(str, prefix + "IMG:FILTER:SET:SELECT")
            self.nominal_energy = epics_signal_r(float, prefix + "IMG:ENERGY:SET")
            self.scintillator = epics_signal_r(str, prefix + "SCINTILLATOR")
        super().__init__(name=name)


class DiffractionConfiguration(StandardReadable):
    """The configuration the beamline was last set up with for diffraction.

    Args:
        prefix: PV prefix of the diffraction settings, e.g. "BL11K-BL-SET-02:".
        name: Name of the device.
    """

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables(StandardReadableFormat.CONFIG_SIGNAL):
            self.m1 = epics_signal_r(str, prefix + "DIFFR:M1:SET:SELECT")
            self.m2 = epics_signal_r(str, prefix + "DIFFR:M2:SET:SELECT")
            self.spot = epics_signal_r(str, prefix + "DIFFR:SPOT:SET:SELECT")
            self.energy = epics_signal_r(float, prefix + "DIFFR:ENERGY:SET")
        super().__init__(name=name)
