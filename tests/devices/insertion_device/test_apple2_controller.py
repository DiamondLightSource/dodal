from unittest.mock import AsyncMock

import pytest
from ophyd_async.core import (
    init_devices,
    set_mock_attr,
    set_mock_value,
)

from dodal.devices.insertion_device import (
    Apple2Controller,
    Apple2LockedPhasesVal,
    Apple2Val,
    EnergyMotorConvertor,
    Pol,
    UndulatorGap,
    UndulatorLockedPhaseAxes,
)
from dodal.testing.devices.apple2 import set_mock_apple2_values

pytest_plugins = ["dodal.testing.fixtures.devices.apple2"]

TEST_MAXIMUM_ROW_PHASE_MOTOR_POSITION = 24.0


class DummyLockedApple2Controller(Apple2Controller[UndulatorLockedPhaseAxes]):
    """Dummy class to test core logic of Apple2Controller."""

    def __init__(
        self,
        gap: UndulatorGap,
        phase: UndulatorLockedPhaseAxes,
        gap_energy_motor_converter: EnergyMotorConvertor,
        phase_energy_motor_converter: EnergyMotorConvertor,
        name: str = "",
    ) -> None:
        super().__init__(
            gap=gap,
            phase=phase,
            gap_energy_motor_converter=gap_energy_motor_converter,
            phase_energy_motor_converter=phase_energy_motor_converter,
            maximum_phase_motor_position=TEST_MAXIMUM_ROW_PHASE_MOTOR_POSITION,
            name=name,
        )

    def _get_apple2_value(self, gap: float, phase: float, pol: Pol) -> Apple2Val:
        return Apple2Val(
            phase=Apple2LockedPhasesVal(top_outer=phase, btm_inner=phase),
            gap=gap,
        )


class DummyEnergyReadbackApple2Controller(Apple2Controller[UndulatorLockedPhaseAxes]):
    """Dummy class to test core logic of Apple2Controller."""

    def __init__(
        self,
        gap: UndulatorGap,
        phase: UndulatorLockedPhaseAxes,
        gap_energy_motor_converter: EnergyMotorConvertor,
        phase_energy_motor_converter: EnergyMotorConvertor,
        inverse_gap_energy_motor_converter: EnergyMotorConvertor,
        name: str = "",
    ) -> None:
        super().__init__(
            gap=gap,
            phase=phase,
            gap_energy_motor_converter=gap_energy_motor_converter,
            phase_energy_motor_converter=phase_energy_motor_converter,
            inverse_gap_energy_motor_converter=inverse_gap_energy_motor_converter,
            maximum_phase_motor_position=TEST_MAXIMUM_ROW_PHASE_MOTOR_POSITION,
            name=name,
        )

    def _get_apple2_value(self, gap: float, phase: float, pol: Pol) -> Apple2Val:
        return Apple2Val(
            phase=Apple2LockedPhasesVal(top_outer=phase, btm_inner=phase),
            gap=gap,
        )


@pytest.fixture
def configured_gap() -> float:
    return 42.0


@pytest.fixture
def configured_phase() -> float:
    return 7.5


@pytest.fixture
def configured_energy() -> float:
    return 700.5


@pytest.fixture
async def mock_locked_controller(
    mock_id_gap: UndulatorGap,
    mock_locked_phase_axes: UndulatorLockedPhaseAxes,
    configured_gap: float,
    configured_phase: float,
) -> DummyLockedApple2Controller:
    async with init_devices(mock=True):
        mock_locked_controller = DummyLockedApple2Controller(
            gap=mock_id_gap,
            phase=mock_locked_phase_axes,
            gap_energy_motor_converter=lambda value, pol: configured_gap,
            phase_energy_motor_converter=lambda value, pol: configured_phase,
        )
    set_mock_apple2_values(mock_locked_controller)
    return mock_locked_controller


@pytest.fixture
async def mock_energy_readback_controller(
    mock_id_gap: UndulatorGap,
    mock_locked_phase_axes: UndulatorLockedPhaseAxes,
    configured_gap: float,
    configured_phase: float,
    configured_energy: float,
) -> DummyEnergyReadbackApple2Controller:
    async with init_devices(mock=True):
        mock_locked_controller = DummyEnergyReadbackApple2Controller(
            gap=mock_id_gap,
            phase=mock_locked_phase_axes,
            gap_energy_motor_converter=lambda value, pol: configured_gap,
            phase_energy_motor_converter=lambda value, pol: configured_phase,
            inverse_gap_energy_motor_converter=lambda value, pol: configured_energy,
        )
    set_mock_apple2_values(mock_locked_controller)
    return mock_locked_controller


@pytest.mark.parametrize(
    "pol, expect_top_outer, expect_btm_inner",
    [
        (Pol.LH, 0.0, 0.0),
        (
            Pol.LV,
            TEST_MAXIMUM_ROW_PHASE_MOTOR_POSITION,
            TEST_MAXIMUM_ROW_PHASE_MOTOR_POSITION,
        ),
        (
            Pol.LV,
            -TEST_MAXIMUM_ROW_PHASE_MOTOR_POSITION,
            -TEST_MAXIMUM_ROW_PHASE_MOTOR_POSITION,
        ),
        (Pol.PC, 16.5, 16.5),
        (Pol.NC, -15.5, -15.5),
        (Pol.LA, -16.4, 16.4),
        (Pol.LA, 16.4, -16.4),
    ],
)
async def test_id_polarisation_set_for_id_controller(
    mock_locked_controller: DummyLockedApple2Controller,
    pol: Pol,
    expect_top_outer: float,
    expect_btm_inner: float,
):
    await mock_locked_controller.polarisation.set(pol)
    phase = mock_locked_controller.phase
    set_mock_value(phase.top_outer.user_readback, expect_top_outer)
    set_mock_value(phase.btm_inner.user_readback, expect_btm_inner)
    assert await mock_locked_controller.polarisation.user_readback.get_value() == pol


async def test_id_controller_energy_sets_correct_values(
    mock_locked_controller: DummyLockedApple2Controller,
    configured_gap: float,
    configured_phase: float,
):
    mock_set = set_mock_attr(mock_locked_controller, "move_motors", AsyncMock())
    mock_locked_controller._check_and_get_pol_setpoint = AsyncMock(return_value=Pol.LH)
    await mock_locked_controller.energy.set(100.0)
    expected_val = Apple2Val(
        phase=Apple2LockedPhasesVal(
            top_outer=configured_phase,
            btm_inner=configured_phase,
        ),
        gap=configured_gap,
    )
    mock_set.assert_awaited_once_with(expected_val)


async def test_id_controller_energy_read_correct_values_using_readback(
    mock_energy_readback_controller: DummyEnergyReadbackApple2Controller,
    configured_energy: float,
):
    await mock_energy_readback_controller.polarisation.user_setpoint.set(Pol.LH)
    assert (
        await mock_energy_readback_controller.energy.user_readback.get_value()
        == configured_energy
    )


async def test_id_controller_energy_readback_falls_back_to_setpoint_if_pol_unknown(
    mock_energy_readback_controller: DummyEnergyReadbackApple2Controller,
):
    # Gap open so polarisation is NONE and the inverse converter cannot be used.
    set_mock_value(mock_energy_readback_controller.gap.user_readback, 1000)
    await mock_energy_readback_controller.energy.user_setpoint.set(123.0)
    assert (
        await mock_energy_readback_controller.energy.user_readback.get_value() == 123.0
    )


async def test_id_controller_hints_include_energy_and_polarisation(
    mock_locked_controller: DummyLockedApple2Controller,
):
    fields = mock_locked_controller.hints.get("fields", [])
    assert "mock_locked_controller-energy" in fields
    assert "mock_locked_controller-polarisation" in fields


async def test_id_controller_reads_motors_energy_and_polarisation(
    mock_locked_controller: DummyLockedApple2Controller,
):
    reading = await mock_locked_controller.read()
    assert set(reading) == {
        "mock_locked_controller-gap",
        "mock_locked_controller-phase-top_outer",
        "mock_locked_controller-phase-btm_inner",
        "mock_locked_controller-polarisation",
        "mock_locked_controller-energy",
    }
