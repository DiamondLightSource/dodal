from ophyd_async.core import set_mock_value

from dodal.common.enums import EnabledDisabledUpper
from dodal.devices.insertion_device import (
    Apple2,
    UndulatorGap,
    UndulatorGateStatus,
    UndulatorJawPhase,
    UndulatorLockedPhaseAxes,
    UndulatorPhaseAxes,
)

# Connecting a parent device in mock mode reconnects its children with new mock
# signals, losing any mock values already set on them. So these helpers are used to
# (re)apply sensible defaults after a device containing these motors is connected.


def set_mock_id_gap_values(gap: UndulatorGap) -> None:
    set_mock_value(gap.gate, UndulatorGateStatus.CLOSE)
    set_mock_value(gap.velocity, 1)
    set_mock_value(gap.user_readback, 1)
    set_mock_value(gap.user_setpoint_str, "1")
    set_mock_value(gap.status, EnabledDisabledUpper.ENABLED)


def set_mock_phase_axes_values(
    phase: UndulatorLockedPhaseAxes | UndulatorPhaseAxes,
) -> None:
    set_mock_value(phase.gate, UndulatorGateStatus.CLOSE)
    set_mock_value(phase.status, EnabledDisabledUpper.ENABLED)
    for axis in phase.axes:
        set_mock_value(axis.velocity, 2)
    if not isinstance(phase, UndulatorPhaseAxes):
        for axis in phase.axes:
            set_mock_value(axis.user_readback, 2)
            set_mock_value(axis.user_setpoint_readback, 2)


def set_mock_jaw_phase_values(jaw_phase: UndulatorJawPhase) -> None:
    set_mock_value(jaw_phase.gate, UndulatorGateStatus.CLOSE)
    set_mock_value(jaw_phase.velocity, 2)
    set_mock_value(jaw_phase.user_readback, 0)
    set_mock_value(jaw_phase.user_setpoint_readback, 0)
    set_mock_value(jaw_phase.status, EnabledDisabledUpper.ENABLED)


def set_mock_apple2_values(apple2: Apple2) -> None:
    """Apply default mock values to the motors of an Apple2 device."""
    set_mock_id_gap_values(apple2.gap)
    set_mock_phase_axes_values(apple2.phase)
    jaw_phase = getattr(apple2, "jaw_phase", None)
    if isinstance(jaw_phase, UndulatorJawPhase):
        set_mock_jaw_phase_values(jaw_phase)
