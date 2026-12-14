from collections.abc import Awaitable, Mapping
from unittest.mock import AsyncMock

import bluesky.plan_stubs as bps
import pytest
from bluesky.plans import scan
from bluesky.run_engine import RunEngine
from ophyd_async.core import (
    DEFAULT_TIMEOUT,
    FlyMotorInfo,
    SignalR,
    callback_on_mock_put,
    get_mock_put,
    init_devices,
    set_mock_value,
)
from ophyd_async.testing import (
    assert_configuration,
    assert_emitted,
    assert_reading,
    partial_reading,
)

from dodal.common.enums import EnabledDisabledUpper
from dodal.devices.insertion_device import (
    Apple2,
    Apple2PhasesVal,
    Apple2Val,
    UndulatorGap,
    UndulatorGateStatus,
    UndulatorJawPhase,
    UndulatorPhaseAxes,
)

# mock_id_gap, mock_phase and mock_jaw_phase_axes to pytest.
pytest_plugins = ["dodal.testing.fixtures.devices.apple2"]


async def test_in_motion_error(
    mock_id_gap: UndulatorGap,
    mock_phase_axes: UndulatorPhaseAxes,
    mock_jaw_phase: UndulatorJawPhase,
):
    set_mock_value(mock_id_gap.gate, UndulatorGateStatus.OPEN)
    with pytest.raises(RuntimeError):
        await mock_id_gap.set(2)
    set_mock_value(mock_phase_axes.gate, UndulatorGateStatus.OPEN)
    set_value = Apple2PhasesVal(3, 2, 5, 7)
    with pytest.raises(RuntimeError):
        await mock_phase_axes.set(set_value)
    set_mock_value(mock_jaw_phase.gate, UndulatorGateStatus.OPEN)
    with pytest.raises(RuntimeError):
        await mock_jaw_phase.set(2)


@pytest.mark.parametrize(
    "velocity, readback,target, expected_timeout",
    [
        (0.7, 20.1, 5.2, 42.5 + DEFAULT_TIMEOUT),
        (0.2, 2, 8, 60.0 + DEFAULT_TIMEOUT),
        (-0.2, 2, 8, 60.0 + DEFAULT_TIMEOUT),
    ],
)
async def test_gap_cal_timout(
    mock_id_gap: UndulatorGap,
    velocity: float,
    readback: float,
    target: float,
    expected_timeout: float,
):
    set_mock_value(mock_id_gap.velocity, velocity)
    set_mock_value(mock_id_gap.user_readback, readback)
    set_mock_value(mock_id_gap.user_setpoint_str, str(target))
    assert await mock_id_gap.get_timeout() == pytest.approx(expected_timeout, rel=0.1)


async def test_unstoppable_motor_stop_not_implemented(
    mock_id_gap: UndulatorGap, caplog: pytest.LogCaptureFixture
):
    await mock_id_gap.stop()
    assert caplog.records[0].msg == f"Stopping {mock_id_gap.name} is not supported."


async def test_given_gate_never_closes_then_setting_gaps_times_out(
    mock_id_gap: UndulatorGap,
):
    # Replace the default mock gated move with one where the gate never closes.
    callback_on_mock_put(
        mock_id_gap.set_move,
        lambda *_, **__: set_mock_value(mock_id_gap.gate, UndulatorGateStatus.OPEN),
    )
    mock_id_gap.movable_logic.calculate_timeout = AsyncMock(return_value=0.05)

    with pytest.raises(TimeoutError):
        await mock_id_gap.set(2)
    assert await mock_id_gap.gate.get_value() == UndulatorGateStatus.OPEN


async def test_gap_status_error(mock_id_gap: UndulatorGap):
    set_mock_value(mock_id_gap.status, EnabledDisabledUpper.DISABLED)
    with pytest.raises(RuntimeError):
        await mock_id_gap.set(2)


async def test_gap_success_scan(
    run_engine: RunEngine,
    run_engine_documents: Mapping[str, list[dict]],
    mock_id_gap: UndulatorGap,
):
    callback_on_mock_put(
        mock_id_gap.user_setpoint,
        lambda *_, **__: set_mock_value(mock_id_gap.gate, UndulatorGateStatus.OPEN),
    )
    output = range(0, 11, 1)

    def new_pos():
        yield from output

    pos = new_pos()

    def set_complete_move():
        set_mock_value(mock_id_gap.user_readback, next(pos))
        set_mock_value(mock_id_gap.gate, UndulatorGateStatus.CLOSE)

    callback_on_mock_put(mock_id_gap.set_move, lambda *_, **__: set_complete_move())

    run_engine(scan([mock_id_gap], mock_id_gap, 0, 10, 11))
    assert_emitted(run_engine_documents, start=1, descriptor=1, event=11, stop=1)
    for i in output:
        assert run_engine_documents["event"][i]["data"][mock_id_gap.name] == i


async def test_given_gate_never_closes_then_setting_phases_times_out(
    mock_phase_axes: UndulatorPhaseAxes,
):
    set_value = Apple2PhasesVal(3, 2, 5, 7)

    # Replace the default mock gated move with one where the gate never closes.
    callback_on_mock_put(
        mock_phase_axes.set_move,
        lambda *_, **__: set_mock_value(mock_phase_axes.gate, UndulatorGateStatus.OPEN),
    )
    mock_phase_axes.get_timeout = AsyncMock(return_value=0.05)
    with pytest.raises(TimeoutError):
        await mock_phase_axes.set(set_value)
    assert await mock_phase_axes.gate.get_value() == UndulatorGateStatus.OPEN


async def test_phase_status_error(mock_phase_axes: UndulatorPhaseAxes):
    set_value = Apple2PhasesVal(3, 2, 5, 7)
    set_mock_value(mock_phase_axes.status, EnabledDisabledUpper.DISABLED)
    with pytest.raises(RuntimeError):
        await mock_phase_axes.set(set_value)


async def test_gap_read_config(mock_id_gap: UndulatorGap):
    set_mock_value(mock_id_gap.velocity, 2)
    set_mock_value(mock_id_gap.motor_egu, "c")
    await assert_configuration(
        mock_id_gap,
        {
            "mock_id_gap-velocity": partial_reading(2.0),
            "mock_id_gap-motor_egu": partial_reading("c"),
            "mock_id_gap-offset": partial_reading(0.0),
        },
        full_match=False,
    )


async def test_gap_prepare_velocity_min_limit_error(mock_id_gap: UndulatorGap):
    set_mock_value(mock_id_gap.max_velocity, 20)
    set_mock_value(mock_id_gap.min_velocity, 11)
    with pytest.raises(ValueError):
        fly_info = FlyMotorInfo(start_position=25, end_position=35, time_for_move=1)
        await mock_id_gap.prepare(fly_info)


async def test_gap_prepare_success(mock_id_gap: UndulatorGap):
    set_mock_value(mock_id_gap.max_velocity, 30)
    set_mock_value(mock_id_gap.min_velocity, 1)
    set_mock_value(mock_id_gap.acceleration_time, 0.5)
    fly_info = FlyMotorInfo(start_position=25, end_position=35, time_for_move=1)
    await mock_id_gap.prepare(fly_info)
    get_mock_put(mock_id_gap.user_setpoint_str).assert_awaited_once_with(
        str(fly_info.ramp_up_start_pos(0.5))
    )
    assert await mock_id_gap.velocity.get_value() == 10


@pytest.mark.parametrize(
    "velocity, readback,target, expected_timeout",
    [
        (
            [-1, 2, 3, 4],
            [5, 2, 3, 4],
            [-2, 2, 3, 4],
            (14.0 + DEFAULT_TIMEOUT) * 2,
        ),
        (
            [-1, 0.8, 3, 4],
            [5, -8.5, 3, 4],
            [-2, 0, 3, 4],
            (21.2 + DEFAULT_TIMEOUT) * 2.0,
        ),
        (
            [-1, 0.8, 0.6, 4],
            [5, -8.5, 2, 4],
            [-2, 0, -5.5, 4],
            (25.0 + DEFAULT_TIMEOUT) * 2,
        ),
        (
            [-1, 0.8, 0.6, 2.7],
            [5, -8.5, 2, 30],
            [-2, 0, -5.5, -8.8],
            (28.74 + DEFAULT_TIMEOUT) * 2,
        ),
    ],
)
async def test_phase_cal_timout(
    mock_phase_axes: UndulatorPhaseAxes,
    velocity: list,
    readback: list,
    target: list,
    expected_timeout: float,
):
    set_mock_value(mock_phase_axes.top_inner.velocity, velocity[0])
    set_mock_value(mock_phase_axes.top_outer.velocity, velocity[1])
    set_mock_value(mock_phase_axes.btm_inner.velocity, velocity[2])
    set_mock_value(mock_phase_axes.btm_outer.velocity, velocity[3])

    set_mock_value(mock_phase_axes.top_inner.user_readback, readback[0])
    set_mock_value(mock_phase_axes.top_outer.user_readback, readback[1])
    set_mock_value(mock_phase_axes.btm_inner.user_readback, readback[2])
    set_mock_value(mock_phase_axes.btm_outer.user_readback, readback[3])

    set_mock_value(mock_phase_axes.top_inner.user_setpoint_readback, target[0])
    set_mock_value(mock_phase_axes.top_outer.user_setpoint_readback, target[1])
    set_mock_value(mock_phase_axes.btm_inner.user_setpoint_readback, target[2])
    set_mock_value(mock_phase_axes.btm_outer.user_setpoint_readback, target[3])

    assert await mock_phase_axes.get_timeout() == pytest.approx(
        expected_timeout, rel=0.01
    )


async def test_phase_success_set(
    mock_phase_axes: UndulatorPhaseAxes, run_engine: RunEngine
):
    set_value = Apple2PhasesVal(top_inner=3, top_outer=2, btm_inner=5, btm_outer=7)
    callback_on_mock_put(
        mock_phase_axes.top_inner.user_setpoint,
        lambda *_, **__: set_mock_value(mock_phase_axes.gate, UndulatorGateStatus.OPEN),
    )

    def set_complete_move():
        set_mock_value(
            mock_phase_axes.top_inner.user_readback,
            3,
        )
        set_mock_value(
            mock_phase_axes.top_outer.user_readback,
            2,
        )
        set_mock_value(
            mock_phase_axes.btm_inner.user_readback,
            5,
        )
        set_mock_value(
            mock_phase_axes.btm_outer.user_readback,
            7,
        )
        set_mock_value(mock_phase_axes.gate, UndulatorGateStatus.CLOSE)

    callback_on_mock_put(mock_phase_axes.set_move, lambda *_, **__: set_complete_move())
    run_engine(bps.abs_set(mock_phase_axes, set_value, wait=True))
    get_mock_put(mock_phase_axes.set_move).assert_called_once_with(1)
    get_mock_put(mock_phase_axes.top_inner.user_setpoint_str).assert_called_once_with(
        str(set_value.top_inner)
    )
    get_mock_put(mock_phase_axes.top_outer.user_setpoint_str).assert_called_once_with(
        str(set_value.top_outer)
    )
    get_mock_put(mock_phase_axes.btm_inner.user_setpoint_str).assert_called_once_with(
        str(set_value.btm_inner)
    )
    get_mock_put(mock_phase_axes.btm_outer.user_setpoint_str).assert_called_once_with(
        str(set_value.btm_outer)
    )
    await assert_reading(
        mock_phase_axes,
        {
            "mock_phase_axes-top_inner": partial_reading(3),
            "mock_phase_axes-top_outer": partial_reading(2),
            "mock_phase_axes-btm_inner": partial_reading(5),
            "mock_phase_axes-btm_outer": partial_reading(7),
        },
    )


async def test_given_gate_never_closes_then_setting_jaw_phases_times_out(
    mock_jaw_phase: UndulatorJawPhase,
):
    # Replace the default mock gated move with one where the gate never closes.
    callback_on_mock_put(
        mock_jaw_phase.set_move,
        lambda *_, **__: set_mock_value(mock_jaw_phase.gate, UndulatorGateStatus.OPEN),
    )
    mock_jaw_phase.movable_logic.calculate_timeout = AsyncMock(return_value=0.05)
    with pytest.raises(TimeoutError):
        await mock_jaw_phase.set(2)
    assert await mock_jaw_phase.gate.get_value() == UndulatorGateStatus.OPEN


async def test_jaw_phase_status_error(mock_jaw_phase: UndulatorJawPhase):
    set_value = 5
    set_mock_value(mock_jaw_phase.status, EnabledDisabledUpper.DISABLED)
    with pytest.raises(RuntimeError):
        await mock_jaw_phase.set(set_value)


@pytest.mark.parametrize(
    "velocity, readback,target, expected_timeout",
    [
        (0.7, 20.1, 5.2, 42.5 + DEFAULT_TIMEOUT),
        (0.2, 2, 8, 60.0 + DEFAULT_TIMEOUT),
        (-0.2, 2, 8, 60.0 + DEFAULT_TIMEOUT),
    ],
)
async def test_jaw_phase_cal_timout(
    mock_jaw_phase: UndulatorJawPhase,
    velocity: float,
    readback: float,
    target: float,
    expected_timeout: float,
):
    set_mock_value(mock_jaw_phase.velocity, velocity)

    assert await mock_jaw_phase.movable_logic.calculate_timeout(
        readback, target
    ) == pytest.approx(expected_timeout, rel=0.01)


async def test_jaw_phase_success_scan(
    run_engine: RunEngine,
    run_engine_documents: Mapping[str, list[dict]],
    mock_jaw_phase: UndulatorJawPhase,
):
    callback_on_mock_put(
        mock_jaw_phase.user_setpoint,
        lambda *_, **__: set_mock_value(mock_jaw_phase.gate, UndulatorGateStatus.OPEN),
    )
    output = range(0, 11, 1)

    def new_pos():
        yield from output

    pos = new_pos()

    def set_complete_move():
        set_mock_value(mock_jaw_phase.user_readback, next(pos))
        set_mock_value(mock_jaw_phase.gate, UndulatorGateStatus.CLOSE)

    callback_on_mock_put(mock_jaw_phase.set_move, lambda *_, **__: set_complete_move())

    run_engine(scan([mock_jaw_phase], mock_jaw_phase, 0, 10, 11))
    assert_emitted(run_engine_documents, start=1, descriptor=1, event=11, stop=1)
    for i in output:
        assert run_engine_documents["event"][i]["data"][mock_jaw_phase.name] == i


async def test_jaw_phase_set_writes_setpoint_then_triggers_move(
    mock_jaw_phase: UndulatorJawPhase,
):
    await mock_jaw_phase.set(3.5)
    get_mock_put(mock_jaw_phase.user_setpoint_str).assert_awaited_once_with("3.5")
    get_mock_put(mock_jaw_phase.set_move).assert_awaited_once_with(1)


async def test_unstoppable_motors_have_no_stop_signal(
    mock_id_gap: UndulatorGap,
    mock_jaw_phase: UndulatorJawPhase,
    mock_phase_axes: UndulatorPhaseAxes,
):
    for motor in (mock_id_gap, mock_jaw_phase, *mock_phase_axes.axes):
        assert "motor_stop" not in dict(motor.children())


async def test_default_mocks_leave_undulator_ready_to_move(
    mock_id_gap: UndulatorGap,
    mock_phase_axes: UndulatorPhaseAxes,
    mock_jaw_phase: UndulatorJawPhase,
):
    for device in (mock_id_gap, mock_phase_axes, mock_jaw_phase):
        assert await device.gate.get_value() == UndulatorGateStatus.CLOSE
        assert await device.status.get_value() == EnabledDisabledUpper.ENABLED
    for motor in (mock_id_gap, mock_jaw_phase, *mock_phase_axes.axes):
        # Float setpoint is derived from a string PV, so must have a valid value.
        assert await motor.user_setpoint.get_value() == 0.0


async def test_default_mocks_are_reapplied_when_connected_as_child(
    mock_id_gap: UndulatorGap,
    mock_phase_axes: UndulatorPhaseAxes,
):
    set_mock_value(mock_id_gap.gate, UndulatorGateStatus.OPEN)
    async with init_devices(mock=True):
        apple2 = Apple2(gap=mock_id_gap, phase=mock_phase_axes)
    assert await apple2.gap.gate.get_value() == UndulatorGateStatus.CLOSE
    phase = Apple2PhasesVal(top_outer=1, top_inner=2, btm_inner=3, btm_outer=4)
    await apple2.move_motors(Apple2Val(gap=20, phase=phase))
    assert await apple2.gap.user_readback.get_value() == 20
    assert await apple2.phase.top_inner.user_readback.get_value() == 2


async def test_mock_gap_only_moves_when_set_move_is_written(mock_id_gap: UndulatorGap):
    await mock_id_gap.user_setpoint.set(12.0)
    assert await mock_id_gap.user_readback.get_value() == 0.0
    await mock_id_gap.set_move.set(1)
    assert await mock_id_gap.user_readback.get_value() == 12.0


async def _gate_values_during(gate: SignalR[UndulatorGateStatus], move: Awaitable):
    gate_values = []

    def record(reading):
        gate_values.extend(r["value"] for r in reading.values())

    gate.subscribe_reading(record)
    await move
    gate.clear_sub(record)
    return gate_values


async def test_mock_gated_move_opens_then_closes_gate(
    mock_id_gap: UndulatorGap,
    mock_phase_axes: UndulatorPhaseAxes,
    mock_jaw_phase: UndulatorJawPhase,
):
    expected = [
        UndulatorGateStatus.CLOSE,  # initial value on subscribe
        UndulatorGateStatus.OPEN,
        UndulatorGateStatus.CLOSE,
    ]
    assert await _gate_values_during(mock_id_gap.gate, mock_id_gap.set(15)) == expected
    assert (
        await _gate_values_during(mock_jaw_phase.gate, mock_jaw_phase.set(2))
        == expected
    )
    assert (
        await _gate_values_during(
            mock_phase_axes.gate, mock_phase_axes.set(Apple2PhasesVal(1, 2, 3, 4))
        )
        == expected
    )


async def test_mock_gated_move_does_nothing_when_set_move_is_zero(
    mock_id_gap: UndulatorGap,
):
    readback = await mock_id_gap.user_readback.get_value()
    await mock_id_gap.user_setpoint.set(readback + 10)
    gate_values = await _gate_values_during(
        mock_id_gap.gate, mock_id_gap.set_move.set(0)
    )
    assert gate_values == [UndulatorGateStatus.CLOSE]
    assert await mock_id_gap.user_readback.get_value() == readback


async def test_mock_phase_axes_moves_all_axes(mock_phase_axes: UndulatorPhaseAxes):
    value = Apple2PhasesVal(top_outer=1, top_inner=2, btm_inner=3, btm_outer=4)
    await mock_phase_axes.set(value)
    assert [
        await axis.user_readback.get_value()
        for axis in (
            mock_phase_axes.top_outer,
            mock_phase_axes.top_inner,
            mock_phase_axes.btm_inner,
            mock_phase_axes.btm_outer,
        )
    ] == [1, 2, 3, 4]
