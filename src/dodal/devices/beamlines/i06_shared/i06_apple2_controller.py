from dodal.devices.beamlines.i06_shared.i06_epics_lookup import (
    I06EpicsPolynomialDevice,
)
from dodal.devices.insertion_device import (
    Apple2Controller,
    Apple2PhasesVal,
    Apple2Val,
    Pol,
    UndulatorGap,
    UndulatorLockedPhaseAxes,
)


class I06Apple2Controller(Apple2Controller[UndulatorLockedPhaseAxes]):
    """I06Apple2Controller extends Apple2Controller to provide specialized lookup-table
    control for the I06 Insertion Device.

    It manages bidirectional conversions between energy and motor positions (gap/phase)
    using dynamically updated polynomial lookup tables.

    Args:
        prefix (str): The insertion device PV prefix.
        polynomial_prefix (str): The PV prefix of the polynomial coefficients for the
            Energy -> Gap, Energy -> Phase and Gap -> Energy lookups.
        units (str, optional): The units for energy values. Defaults to "eV".
        name (str, optional): Name of the controller device.
    """

    def __init__(
        self,
        prefix: str,
        polynomial_prefix: str,
        units: str = "eV",
        name: str = "",
    ) -> None:
        self.polynomial = I06EpicsPolynomialDevice(prefix=polynomial_prefix)
        super().__init__(
            gap=UndulatorGap(prefix=prefix),
            phase=UndulatorLockedPhaseAxes(
                prefix=prefix, top_outer="PL", btm_inner="PU"
            ),
            gap_energy_motor_converter=self.polynomial.energy_gap_motor_lookup.find_value_in_lookup_table,
            phase_energy_motor_converter=self.polynomial.energy_phase_motor_lookup.find_value_in_lookup_table,
            inverse_gap_energy_motor_converter=self.polynomial.gap_motor_energy_lookup.find_value_in_lookup_table,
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
