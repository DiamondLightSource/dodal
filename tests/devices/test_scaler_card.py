import asyncio
from collections.abc import Mapping
from unittest.mock import AsyncMock

import pytest
from bluesky.plans import count
from bluesky.protocols import Reading
from bluesky.run_engine import RunEngine
from ophyd_async.core import (
    DeviceMap,
    DeviceVector,
    StandardReadable,
    get_mock_put,
    init_devices,
    set_mock_attr,
    soft_signal_rw,
)
from ophyd_async.epics.core import epics_signal_r
from ophyd_async.testing import assert_configuration, assert_reading, partial_reading

from dodal.devices.scaler_card import (
    CountMode,
    Hytec8512ScalerCardController,
    ScalerCardChannels,
    ScalerCardController,
    ScanMode,
)


@pytest.fixture
def scaler_controller() -> ScalerCardController:
    with init_devices(mock=True):
        scaler_controller = ScalerCardController(
            "TEST:", "CNT", "VAL", "MODE", CountMode
        )
    return scaler_controller


@pytest.fixture
def scaler1(scaler_controller: ScalerCardController):
    """Single channel example."""
    with init_devices(mock=True):
        scaler1 = ScalerCardChannels(
            channels=soft_signal_rw(float), controller=scaler_controller
        )
    return scaler1


@pytest.fixture
def scaler2(scaler_controller: ScalerCardController):
    """Multi channel example with device vector."""
    with init_devices(mock=True):
        scaler2 = ScalerCardChannels(
            channels=DeviceVector(
                {
                    0: epics_signal_r(float, "TEST1:"),
                    1: epics_signal_r(float, "TEST2:"),
                    2: epics_signal_r(float, "TEST3:"),
                }
            ),
            controller=scaler_controller,
        )
    return scaler2


@pytest.fixture
def scaler3(scaler_controller: ScalerCardController):
    """Multi channel example with device map."""
    with init_devices(mock=True):
        scaler3 = ScalerCardChannels(
            channels=DeviceMap(
                {
                    "dev1": epics_signal_r(float, "TEST1:"),
                    "dev2": epics_signal_r(float, "TEST2:"),
                    "dev3": epics_signal_r(float, "TEST3:"),
                }
            ),
            controller=scaler_controller,
        )
    return scaler3


class MultiChannelExample(StandardReadable):
    def __init__(self, name: str = ""):
        with self.add_children_as_readables():
            self.hm3amp20 = soft_signal_rw(float)
            self.sm5amp8 = soft_signal_rw(float)
        super().__init__(name)


@pytest.fixture
def scaler4(scaler_controller: ScalerCardController):
    """Multi channel example with sub device."""
    with init_devices(mock=True):
        scaler4 = ScalerCardChannels(
            channels=MultiChannelExample(),
            controller=scaler_controller,
        )
    return scaler4


async def test_scaler1_single_channel_read_and_configuration(
    scaler1: ScalerCardChannels,
) -> None:
    await asyncio.gather(
        assert_reading(scaler1, {"scaler1-channel": partial_reading(0)}),
        assert_configuration(
            scaler1, {"scaler_controller-integration_time": partial_reading(0)}
        ),
    )


async def test_scaler2_multi_channel_device_vector_read_and_configuration(
    scaler2: ScalerCardChannels,
) -> None:
    await asyncio.gather(
        assert_reading(
            scaler2,
            {
                "scaler2-channel-0": partial_reading(0),
                "scaler2-channel-1": partial_reading(0),
                "scaler2-channel-2": partial_reading(0),
            },
        ),
        assert_configuration(
            scaler2, {"scaler_controller-integration_time": partial_reading(0)}
        ),
    )


async def test_scaler3_multi_channel_device_map_read_and_configuration(
    scaler3: ScalerCardChannels,
) -> None:
    await asyncio.gather(
        assert_reading(
            scaler3,
            {
                "scaler3-channel-dev1": partial_reading(0),
                "scaler3-channel-dev2": partial_reading(0),
                "scaler3-channel-dev3": partial_reading(0),
            },
        ),
        assert_configuration(
            scaler3, {"scaler_controller-integration_time": partial_reading(0)}
        ),
    )


async def test_scaler4_multi_channel_sub_device_read_and_configuration(
    scaler4: ScalerCardChannels,
) -> None:
    await asyncio.gather(
        assert_reading(
            scaler4,
            {
                "scaler4-channel-hm3amp20": partial_reading(0),
                "scaler4-channel-sm5amp8": partial_reading(0),
            },
        ),
        assert_configuration(
            scaler4, {"scaler_controller-integration_time": partial_reading(0)}
        ),
    )


async def test_scaler_controller_read_configuration(
    scaler_controller: ScalerCardController,
) -> None:
    await assert_configuration(
        scaler_controller,
        {
            "scaler_controller-integration_time": partial_reading(0.0),
            "scaler_controller-mode": partial_reading(CountMode.AUTO),
        },
    )


async def test_scaler_controller_does_not_read_channels_of_its_groups(
    scaler_controller: ScalerCardController,
    scaler1: ScalerCardChannels,
    scaler2: ScalerCardChannels,
    scaler3: ScalerCardChannels,
    scaler4: ScalerCardChannels,
) -> None:
    """Each group reads only its own channels, so creating groups doesn't change what
    the controller reads, and the controller can't collide with them in a plan.
    """
    await assert_reading(scaler_controller, {})


def _card_counts(controller: ScalerCardController) -> int:
    return sum(
        call.args[0] is True
        for call in get_mock_put(controller.start_count).call_args_list
    )


async def test_scaler_controller_concurrent_triggers_share_one_count(
    scaler_controller: ScalerCardController,
) -> None:
    first = scaler_controller.trigger()
    second = scaler_controller.trigger()
    await asyncio.gather(first, second)
    assert first.success and second.success
    assert _card_counts(scaler_controller) == 1


def _gated_count(controller: ScalerCardController) -> tuple[AsyncMock, asyncio.Event]:
    """Replace the controller's count with one that runs until the event is set."""
    finish_count = asyncio.Event()
    count_mock = set_mock_attr(
        controller, "_count", AsyncMock(side_effect=finish_count.wait)
    )
    return count_mock, finish_count


async def test_scaler_controller_later_trigger_waits_for_count_in_progress(
    scaler_controller: ScalerCardController,
) -> None:
    count_mock, finish_count = _gated_count(scaler_controller)
    first = scaler_controller.trigger()
    second = scaler_controller.trigger()
    await asyncio.sleep(0.01)

    # The later trigger must not report done before the data is ready.
    assert not first.done and not second.done

    finish_count.set()
    await asyncio.gather(first, second)
    count_mock.assert_awaited_once()


async def test_scaler_controller_cancelling_one_trigger_does_not_cancel_shared_count(
    scaler_controller: ScalerCardController,
) -> None:
    count_mock, finish_count = _gated_count(scaler_controller)
    first = scaler_controller.trigger()
    second = scaler_controller.trigger()
    await asyncio.sleep(0.01)

    first.task.cancel()
    await asyncio.sleep(0.01)
    assert first.done and not first.success
    assert not second.done

    finish_count.set()
    await second
    assert second.success
    count_mock.assert_awaited_once()


async def test_scaler_controller_trigger_after_count_done_starts_new_count(
    scaler_controller: ScalerCardController,
) -> None:
    await scaler_controller.trigger()
    await scaler_controller.trigger()
    assert _card_counts(scaler_controller) == 2


async def test_scaler_controller_trigger_after_failed_count_starts_new_count(
    scaler_controller: ScalerCardController,
) -> None:
    set_mock_attr(
        scaler_controller, "_count", AsyncMock(side_effect=TimeoutError("no count"))
    )
    with pytest.raises(TimeoutError):
        await scaler_controller.trigger()
    set_mock_attr(scaler_controller, "_count", AsyncMock())
    await scaler_controller.trigger()
    scaler_controller._count.assert_awaited_once()  # type: ignore


@pytest.mark.parametrize(
    "groups",
    [["scaler1"], ["scaler1", "scaler3"], ["scaler1", "scaler2", "scaler3", "scaler4"]],
)
def test_plan_with_several_groups_counts_card_once_per_point(
    run_engine: RunEngine,
    run_engine_documents: Mapping[str, list[dict]],
    scaler_controller: ScalerCardController,
    request: pytest.FixtureRequest,
    groups: list[str],
) -> None:
    devices = [request.getfixturevalue(group) for group in groups]
    run_engine(count(devices, num=3))

    assert _card_counts(scaler_controller) == 3
    event_keys = set(run_engine_documents["event"][0]["data"])
    for device in devices:
        assert {f"{device.name}-channel"} & event_keys or any(
            key.startswith(f"{device.name}-channel-") for key in event_keys
        )


def test_plan_with_controller_and_group_does_not_collide(
    run_engine: RunEngine,
    run_engine_documents: Mapping[str, list[dict]],
    scaler_controller: ScalerCardController,
    scaler3: ScalerCardChannels,
) -> None:
    run_engine(count([scaler_controller, scaler3], num=2))

    assert _card_counts(scaler_controller) == 2
    assert set(run_engine_documents["event"][0]["data"]) == {
        "scaler3-channel-dev1",
        "scaler3-channel-dev2",
        "scaler3-channel-dev3",
    }


async def test_scaler_card_stage_and_unstage_stage_the_controller(
    scaler_ctlr_stage_modes: ScalerCardController,
) -> None:
    with init_devices(mock=True):
        card = ScalerCardChannels(
            channels=soft_signal_rw(float), controller=scaler_ctlr_stage_modes
        )
    await card.stage()
    assert await scaler_ctlr_stage_modes.mode.get_value() == CountMode.ONE_SHOT
    await card.unstage()
    assert await scaler_ctlr_stage_modes.mode.get_value() == CountMode.AUTO


async def test_scaler_controller_set(scaler_controller: ScalerCardController) -> None:
    value = 1
    await scaler_controller.set(value)
    get_mock_put(scaler_controller.integration_time).assert_awaited_once_with(value)


async def test_scaler_card_channels_set_calls_controller_set(
    scaler1: ScalerCardChannels,
):
    set_mock = set_mock_attr(scaler1.controller_ref(), "set", AsyncMock())
    await scaler1.set(2)
    set_mock.assert_called_once_with(2)


async def test_scaler_card_channels_trigger_calls_controller_trigger(
    scaler1: ScalerCardChannels,
):
    trigger_mock = set_mock_attr(scaler1.controller_ref(), "trigger", AsyncMock())
    await scaler1.trigger()
    trigger_mock.assert_called_once()


async def test_scaler_controller_trigger_sets_counting_true_then_false(
    scaler_controller: ScalerCardController,
) -> None:
    states = []
    expected_states = [False, True, False]

    def sub(readings: dict[str, Reading[bool]]):
        val = readings[scaler_controller.start_count.name]["value"]
        states.append(val)

    scaler_controller.start_count.subscribe(sub)
    await scaler_controller.trigger()
    scaler_controller.start_count.clear_sub(sub)

    assert states == expected_states


async def test_scaler_controller_stage_modes_set_once_for_several_groups(
    scaler_ctlr_stage_modes: ScalerCardController,
) -> None:
    with init_devices(mock=True):
        mag = ScalerCardChannels(soft_signal_rw(float), scaler_ctlr_stage_modes)
        ppj = ScalerCardChannels(soft_signal_rw(float), scaler_ctlr_stage_modes)
    mode_put = get_mock_put(scaler_ctlr_stage_modes.mode)

    await mag.stage()
    await ppj.stage()
    mode_put.assert_called_once_with(CountMode.ONE_SHOT)

    # The card stays in its stage mode until the last group is unstaged.
    await mag.unstage()
    assert await scaler_ctlr_stage_modes.mode.get_value() == CountMode.ONE_SHOT
    await ppj.unstage()
    assert await scaler_ctlr_stage_modes.mode.get_value() == CountMode.AUTO
    assert mode_put.call_count == 2


async def test_scaler_controller_extra_unstage_still_sets_unstage_mode(
    scaler_ctlr_stage_modes: ScalerCardController,
) -> None:
    await scaler_ctlr_stage_modes.unstage()
    await scaler_ctlr_stage_modes.unstage()
    assert await scaler_ctlr_stage_modes.mode.get_value() == CountMode.AUTO
    await scaler_ctlr_stage_modes.stage()
    assert await scaler_ctlr_stage_modes.mode.get_value() == CountMode.ONE_SHOT


@pytest.fixture
def scaler_ctlr_stage_modes() -> ScalerCardController:
    with init_devices(mock=True):
        scaler_ctlr_stage_modes = ScalerCardController(
            "TEST:",
            "CNT",
            "VAL",
            "MODE",
            CountMode,
            stage_mode=CountMode.ONE_SHOT,
            unstage_mode=CountMode.AUTO,
        )
    return scaler_ctlr_stage_modes


async def test_scaler_controller_without_stage_modes_does_not_change_mode(
    scaler_controller: ScalerCardController,
) -> None:
    await scaler_controller.stage()
    await scaler_controller.unstage()
    get_mock_put(scaler_controller.mode).assert_not_called()


async def test_scaler_controller_sets_stage_and_unstage_modes(
    scaler_ctlr_stage_modes: ScalerCardController,
) -> None:
    controller = scaler_ctlr_stage_modes
    await controller.stage()
    assert await controller.mode.get_value() == CountMode.ONE_SHOT
    await controller.unstage()
    assert await controller.mode.get_value() == CountMode.AUTO


@pytest.fixture
async def hytec_scaler() -> Hytec8512ScalerCardController:
    async with init_devices(mock=True):
        hytec_scaler = Hytec8512ScalerCardController("TEST:")
    return hytec_scaler


async def test_hytec_scaler_configuration(hytec_scaler: Hytec8512ScalerCardController):
    await assert_configuration(
        hytec_scaler,
        {
            "hytec_scaler-integration_time": partial_reading(0.0),
            "hytec_scaler-mode": partial_reading(ScanMode.FAST),
        },
    )


async def test_hytec_scaler_does_not_change_mode_on_stage_by_default(
    hytec_scaler: Hytec8512ScalerCardController,
):
    await hytec_scaler.stage()
    await hytec_scaler.unstage()
    get_mock_put(hytec_scaler.mode).assert_not_called()


async def test_hytec_scaler_sets_configured_stage_modes():
    async with init_devices(mock=True):
        hytec_scaler = Hytec8512ScalerCardController(
            "TEST:", stage_mode=ScanMode.NORMAL, unstage_mode=ScanMode.FAST
        )
    await hytec_scaler.stage()
    assert await hytec_scaler.mode.get_value() == ScanMode.NORMAL
    await hytec_scaler.unstage()
    assert await hytec_scaler.mode.get_value() == ScanMode.FAST
