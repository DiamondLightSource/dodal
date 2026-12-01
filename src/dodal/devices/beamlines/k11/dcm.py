from ophyd_async.core import StandardReadable
from ophyd_async.epics.core import epics_signal_r, epics_signal_rw
from ophyd_async.epics.motor import Motor


class K11DCM(StandardReadable):
    """One of the two K11 double crystal monochromators.

    These do not provide the energy/wavelength virtual axes that
    dodal.devices.common_dcm.DoubleCrystalMonochromator expects, so are modelled
    directly from their real axes.

    Args:
        prefix: PV prefix of the DCM, e.g. "BL11K-OP-DCM-01:".
        name: Name of the device.
    """

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables():
            self.y = Motor(prefix + "Y")
            self.bragg = Motor(prefix + "BRAGG")
            self.z = Motor(prefix + "Z")
            self.roll = Motor(prefix + "ROLL")
            self.pitch = Motor(prefix + "PITCH")
            # Named in/out positions of the y axis
            self.y_position = epics_signal_rw(str, prefix + "Y:SELECT")

            self.temp_heater_1 = epics_signal_r(float, prefix + "HEATER1:T")
            self.temp_heater_2 = epics_signal_r(float, prefix + "HEATER2:T")
            self.temp_heater_3 = epics_signal_r(float, prefix + "HEATER3:T")
            self.temp_heater_4 = epics_signal_r(float, prefix + "HEATER4:T")
            self.temp_xtal_1_upstream = epics_signal_r(float, prefix + "TEMP:XTAL1U")
            self.temp_xtal_1_downstream = epics_signal_r(float, prefix + "TEMP:XTAL1D")
            self.temp_xtal_2_upstream = epics_signal_r(float, prefix + "TEMP:XTAL2U")
            self.temp_xtal_2_downstream = epics_signal_r(float, prefix + "TEMP:XTAL2D")
        super().__init__(name=name)
