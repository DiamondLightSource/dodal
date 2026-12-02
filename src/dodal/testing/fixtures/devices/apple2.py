import pytest
from ophyd_async.core import init_devices

from dodal.devices.insertion_device import (
    Apple2,
    UndulatorGap,
    UndulatorJawPhase,
    UndulatorLockedPhaseAxes,
    UndulatorPhaseAxes,
)
from dodal.testing.devices.apple2 import (
    set_mock_apple2_values,
    set_mock_id_gap_values,
    set_mock_jaw_phase_values,
    set_mock_phase_axes_values,
)


@pytest.fixture
async def mock_id_gap(prefix: str = "BLXX-EA-DET-007:") -> UndulatorGap:
    async with init_devices(mock=True):
        mock_id_gap = UndulatorGap(prefix)
    set_mock_id_gap_values(mock_id_gap)
    return mock_id_gap


@pytest.fixture
async def mock_phase_axes(prefix: str = "BLXX-EA-DET-007:") -> UndulatorPhaseAxes:
    async with init_devices(mock=True):
        mock_phase_axes = UndulatorPhaseAxes(
            prefix=prefix,
            top_outer="RPQ1",
            top_inner="RPQ2",
            btm_outer="RPQ3",
            btm_inner="RPQ4",
        )
    assert mock_phase_axes.name == "mock_phase_axes"
    set_mock_phase_axes_values(mock_phase_axes)
    return mock_phase_axes


@pytest.fixture
async def mock_jaw_phase(prefix: str = "BLXX-EA-DET-007:") -> UndulatorJawPhase:
    async with init_devices(mock=True):
        mock_jaw_phase = UndulatorJawPhase(
            prefix=prefix, move_pv="RPQ1", jaw_phase="JAW"
        )
    set_mock_jaw_phase_values(mock_jaw_phase)
    return mock_jaw_phase


@pytest.fixture
async def mock_locked_phase_axes(
    prefix: str = "BLXX-EA-DET-007:",
) -> UndulatorLockedPhaseAxes:
    async with init_devices(mock=True):
        mock_phase_axes = UndulatorLockedPhaseAxes(
            prefix=prefix,
            top_outer="RPQ1",
            btm_inner="RPQ4",
        )
    assert mock_phase_axes.name == "mock_phase_axes"
    set_mock_phase_axes_values(mock_phase_axes)
    return mock_phase_axes


@pytest.fixture
async def mock_locked_apple2(
    mock_id_gap: UndulatorGap,
    mock_locked_phase_axes: UndulatorLockedPhaseAxes,
) -> Apple2[UndulatorLockedPhaseAxes]:
    async with init_devices(mock=True):
        mock_locked_apple2 = Apple2[UndulatorLockedPhaseAxes](
            gap=mock_id_gap,
            phase=mock_locked_phase_axes,
        )
    set_mock_apple2_values(mock_locked_apple2)
    return mock_locked_apple2
