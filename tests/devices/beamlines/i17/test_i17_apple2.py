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

PREFIX = "BLXX-EA-DET-007:"


@pytest.fixture
async def mock_id_controller() -> I17Apple2Controller:
    mock_gap_energy_motor_lut = EnergyMotorLookup()
    mock_gap_energy_motor_lut.find_value_in_lookup_table = MagicMock(return_value=42.0)
    mock_phase_energy_motor_lut = EnergyMotorLookup()
    mock_phase_energy_motor_lut.find_value_in_lookup_table = MagicMock(return_value=7.5)
    async with init_devices(mock=True):
        mock_id_controller = I17Apple2Controller(
            gap=UndulatorGap(PREFIX),
            phase=UndulatorPhaseAxes(
                prefix=PREFIX,
                top_outer="RPQ1",
                top_inner="RPQ2",
                btm_outer="RPQ3",
                btm_inner="RPQ4",
            ),
            gap_energy_motor_lut=mock_gap_energy_motor_lut,
            phase_energy_motor_lut=mock_phase_energy_motor_lut,
        )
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
    mock_set.assert_awaited_once_with(id_motor_values=expected_val)
