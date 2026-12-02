import pytest
from ophyd_async.core import init_devices

from dodal.devices.insertion_device import (
    Apple2,
    UndulatorGap,
    UndulatorJawPhase,
    UndulatorLockedPhaseAxes,
    UndulatorPhaseAxes,
)

# These devices have default mocks that leave them enabled and ready to move, so no
# extra mock values are needed here. This also means the defaults are reapplied when
# they are connected again as children of another device.


@pytest.fixture
async def mock_id_gap(prefix: str = "BLXX-EA-DET-007:") -> UndulatorGap:
    async with init_devices(mock=True):
        mock_id_gap = UndulatorGap(prefix)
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
    return mock_phase_axes


@pytest.fixture
async def mock_jaw_phase(prefix: str = "BLXX-EA-DET-007:") -> UndulatorJawPhase:
    async with init_devices(mock=True):
        mock_jaw_phase = UndulatorJawPhase(
            prefix=prefix, move_pv="RPQ1", jaw_phase="JAW"
        )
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
    return mock_locked_apple2
