from unittest.mock import AsyncMock, MagicMock

import pytest
from ophyd_async.core import init_devices, set_mock_attr

from dodal.devices.beamlines.i17.i17_apple2 import I17Apple2Controller
from dodal.devices.insertion_device import (
    Apple2PhasesVal,
    Apple2Val,
    Pol,
    UndulatorGap,
    UndulatorPhaseAxes,
)
from dodal.devices.insertion_device.energy_motor_lookup import EnergyMotorLookup
from dodal.testing.devices.apple2 import set_mock_apple2_values

# mock_id_gap, mock_phase and mock_jaw_phase_axes to pytest.
pytest_plugins = ["dodal.testing.fixtures.devices.apple2"]


@pytest.fixture
async def mock_id_controller(
    mock_id_gap: UndulatorGap, mock_phase_axes: UndulatorPhaseAxes
) -> I17Apple2Controller:
    mock_gap_energy_motor_lut = EnergyMotorLookup()
    mock_gap_energy_motor_lut.find_value_in_lookup_table = MagicMock(return_value=42.0)
    mock_phase_energy_motor_lut = EnergyMotorLookup()
    mock_phase_energy_motor_lut.find_value_in_lookup_table = MagicMock(return_value=7.5)
    async with init_devices(mock=True):
        mock_id_controller = I17Apple2Controller(
            gap=mock_id_gap,
            phase=mock_phase_axes,
            gap_energy_motor_lut=mock_gap_energy_motor_lut,
            phase_energy_motor_lut=mock_phase_energy_motor_lut,
        )
    set_mock_apple2_values(mock_id_controller)
    return mock_id_controller


async def test_set_motors_from_energy_and_polarisation_sets_correct_values(
    mock_id_controller: I17Apple2Controller,
):
    mock_set = set_mock_attr(mock_id_controller, "move_motors", AsyncMock())
    # Mock polarisation setpoint check
    mock_id_controller._check_and_get_pol_setpoint = AsyncMock(return_value=Pol.LH)
    await mock_id_controller.energy.set(100.0)
    mock_id_controller.gap_energy_motor_converter.assert_called_once_with(  # type:ignore
        value=100.0, pol=Pol.LH
    )
    mock_id_controller.phase_energy_motor_converter.assert_called_once_with(  # type:ignore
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
