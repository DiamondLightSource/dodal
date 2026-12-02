from typing import Generic

from dodal.devices.beamlines.i06_shared.i06_epics_lookup import (
    I06EpicsPolynomialDevice,
)
from dodal.devices.insertion_device import (
    Apple2Controller,
    Apple2PhasesVal,
    Apple2Val,
    PhaseAxesType,
    Pol,
    UndulatorGap,
)


class I06Apple2Controller(Apple2Controller[PhaseAxesType], Generic[PhaseAxesType]):
    """I06Apple2Controller extends Apple2Controller to provide specialized lookup-table
    control for the I06 Insertion Device.

    It manages bidirectional conversions between energy and motor positions (gap/phase)
    using polynomial lookup tables whose coefficients are read from EPICS. Trigger
    the `polynomial` child device to refresh the lookup tables.

    Args:
        gap (UndulatorGap): The gap motor of the undulator.
        phase (PhaseAxesType): The phase motors of the undulator.
        polynomial (I06EpicsPolynomialDevice): Device providing the Energy -> Gap,
            Energy -> Phase and Gap -> Energy lookups.
        units (str, optional): The units for energy values. Defaults to "eV".
        name (str, optional): Name of the controller device.
    """

    def __init__(
        self,
        gap: UndulatorGap,
        phase: PhaseAxesType,
        polynomial: I06EpicsPolynomialDevice,
        units: str = "eV",
        name: str = "",
    ) -> None:
        self.polynomial = polynomial
        super().__init__(
            gap=gap,
            phase=phase,
            gap_energy_motor_converter=polynomial.energy_gap_motor_lookup.find_value_in_lookup_table,
            phase_energy_motor_converter=polynomial.energy_phase_motor_lookup.find_value_in_lookup_table,
            inverse_gap_energy_motor_converter=polynomial.gap_motor_energy_lookup.find_value_in_lookup_table,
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
