from dodal.devices.insertion_device import (
    Apple2Controller,
    Apple2PhasesVal,
    Apple2Val,
    Pol,
    UndulatorGap,
    UndulatorPhaseAxes,
)
from dodal.devices.insertion_device.energy_motor_lookup import EnergyMotorLookup


class I17Apple2Controller(Apple2Controller[UndulatorPhaseAxes]):
    """I17Apple2Controller is an extension of Apple2Controller for the I17 insertion
    device.

    Args:
        gap (UndulatorGap): The gap motor of the undulator.
        phase (UndulatorPhaseAxes): The phase motors of the undulator.
        gap_energy_motor_lut (EnergyMotorLookup): The class that handles the gap
            look up table logic for the insertion device.
        phase_energy_motor_lut (EnergyMotorLookup): The class that handles the phase
            look up table logic for the insertion device.
        units (str, optional): The units of this device. Defaults to eV.
        name (str, optional): New device name.
    """

    def __init__(
        self,
        gap: UndulatorGap,
        phase: UndulatorPhaseAxes,
        gap_energy_motor_lut: EnergyMotorLookup,
        phase_energy_motor_lut: EnergyMotorLookup,
        units: str = "eV",
        name: str = "",
    ) -> None:
        self.gap_energy_motor_lut = gap_energy_motor_lut
        self.phase_energy_motor_lut = phase_energy_motor_lut
        super().__init__(
            gap=gap,
            phase=phase,
            gap_energy_motor_converter=gap_energy_motor_lut.find_value_in_lookup_table,
            phase_energy_motor_converter=phase_energy_motor_lut.find_value_in_lookup_table,
            units=units,
            name=name,
        )

    def _get_apple2_value(self, gap: float, phase: float, pol: Pol) -> Apple2Val:
        return Apple2Val(
            gap=gap,
            phase=Apple2PhasesVal(
                top_outer=phase,
                top_inner=0.0,
                btm_inner=phase,
                btm_outer=0.0,
            ),
        )
