from unittest.mock import AsyncMock, MagicMock

import pytest
from ophyd_async.core import init_devices, set_mock_attr

from dodal.devices.beamlines.i06_shared import (
    I06Apple2Controller,
    I06EpicsPolynomialDevice,
)
from dodal.devices.insertion_device import (
    Apple2PhasesVal,
    Apple2Val,
    Pol,
    UndulatorGap,
    UndulatorPhaseAxes,
)
from dodal.testing.devices.apple2 import set_mock_apple2_values

# add mock_id_gap, mock_phase and mock_phase_axes
pytest_plugins = ["dodal.testing.fixtures.devices.apple2"]


@pytest.fixture
def mock_polynomial() -> I06EpicsPolynomialDevice:
    polynomial = I06EpicsPolynomialDevice(prefix="BLXX-OP-IDD-01:")
    polynomial.energy_gap_motor_lookup.find_value_in_lookup_table = MagicMock(
        return_value=42.0
    )
    polynomial.energy_phase_motor_lookup.find_value_in_lookup_table = MagicMock(
        return_value=7.5
    )
    polynomial.gap_motor_energy_lookup.find_value_in_lookup_table = MagicMock(
        return_value=100
    )
    return polynomial


@pytest.fixture
async def mock_i06_controller(
    mock_id_gap: UndulatorGap,
    mock_phase_axes: UndulatorPhaseAxes,
    mock_polynomial: I06EpicsPolynomialDevice,
) -> I06Apple2Controller[UndulatorPhaseAxes]:
    async with init_devices(mock=True):
        mock_i06_controller = I06Apple2Controller[UndulatorPhaseAxes](
            gap=mock_id_gap,
            phase=mock_phase_axes,
            polynomial=mock_polynomial,
        )
    set_mock_apple2_values(mock_i06_controller)
    return mock_i06_controller


async def test_polynomial_is_a_child_device(
    mock_i06_controller: I06Apple2Controller[UndulatorPhaseAxes],
    mock_polynomial: I06EpicsPolynomialDevice,
):
    assert mock_i06_controller.polynomial is mock_polynomial
    assert mock_polynomial.parent is mock_i06_controller


async def test_set_motors_from_energy_and_polarisation_sets_correct_values(
    mock_i06_controller: I06Apple2Controller[UndulatorPhaseAxes],
):
    mock_set = set_mock_attr(mock_i06_controller, "move_motors", AsyncMock())
    # Mock polarisation setpoint check
    mock_i06_controller._check_and_get_pol_setpoint = AsyncMock(return_value=Pol.LH)
    await mock_i06_controller.energy.set(100.0)
    mock_i06_controller.gap_energy_motor_converter.assert_called_once_with(  # type:ignore
        value=100.0, pol=Pol.LH
    )
    mock_i06_controller.phase_energy_motor_converter.assert_called_once_with(  # type:ignore
        value=100.0, pol=Pol.LH
    )
    expected_val = Apple2Val(
        gap=42.0,
        phase=Apple2PhasesVal(
            top_outer=7.5,
            top_inner=0.0,
            btm_inner=7.5,
            btm_outer=0.0,
        ),
    )
    mock_set.assert_awaited_once_with(expected_val)


async def test_energy_readback_with_inverse_lut(
    mock_i06_controller: I06Apple2Controller[UndulatorPhaseAxes],
):
    assert await mock_i06_controller.energy.user_readback.get_value() == 100
