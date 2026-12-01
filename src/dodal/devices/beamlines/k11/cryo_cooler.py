from ophyd_async.core import StandardReadable
from ophyd_async.epics.core import epics_signal_r


class CryoCooler(StandardReadable):
    """Read-only status of the K11 cryocooler (subcooler and phase separator).

    Args:
        prefix: PV prefix of the cryocooler, e.g. "BL11K-CG-CRYO-01:CC:".
        name: Name of the device.
    """

    def __init__(self, prefix: str, name: str = "") -> None:
        with self.add_children_as_readables():
            self.subcooler_fill_level = epics_signal_r(float, prefix + "L:SC:STAT")
            self.forward_pressure = epics_signal_r(float, prefix + "P:FWD:STAT")
            self.forward_temperature = epics_signal_r(float, prefix + "T:FWD:STAT")
            self.return_temperature = epics_signal_r(float, prefix + "T:RET:STAT")
            self.return_flow = epics_signal_r(float, prefix + "F:RET:STAT")
            self.consumer_power = epics_signal_r(float, prefix + "power")
            self.forward_valve = epics_signal_r(str, prefix + "V:FWD:STAT")
            self.return_valve = epics_signal_r(str, prefix + "V:RET:STAT")
            self.bypass_valve = epics_signal_r(float, prefix + "V:BYP:STAT")
            self.vessel_pressure = epics_signal_r(float, prefix + "P:PV:STAT")
            self.vessel_fill_level = epics_signal_r(float, prefix + "L:PV:STAT")
            self.vessel_inlet_valve = epics_signal_r(str, prefix + "V:PV:FILL:STAT")
            self.tank_inlet_valve = epics_signal_r(str, prefix + "V:SC:FILL:STAT")
        super().__init__(name=name)
