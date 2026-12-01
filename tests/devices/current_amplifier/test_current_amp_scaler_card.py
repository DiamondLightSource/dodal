from collections.abc import Mapping
from enum import Enum

import pytest
from bluesky.plan_stubs import mv
from bluesky.plans import count
from bluesky.run_engine import RunEngine
from ophyd_async.core import (
    StandardReadable,
    callback_on_mock_put,
    get_mock_put,
    init_devices,
    set_mock_value,
)
from ophyd_async.testing import assert_reading, partial_reading

from dodal.devices.current_amplifiers import (
    CurrentAmpChannel,
    CurrentAmpScalerCard,
    FemtoDDPCA,
)
from dodal.devices.scaler_card import (
    CountMode,
    Struck32ChannelScalerCardController,
    StruckScalerChannel,
)


class MockFemto3xxRaiseTime(float, Enum):
    """Mock zero raise time(s) for Femto 3xx current amplifier."""

    SEN_1 = 0.0
    SEN_2 = 0.0
    SEN_3 = 0.0
    SEN_4 = 0.0
    SEN_5 = 0.0
    SEN_6 = 0.0
    SEN_7 = 0.0
    SEN_8 = 0.0
    SEN_9 = 0.0
    SEN_10 = 0.0


class TwoAmpChannels(StandardReadable):
    def __init__(
        self,
        controller: Struck32ChannelScalerCardController,
        amp_a: FemtoDDPCA,
        amp_b: FemtoDDPCA,
        name: str = "",
    ):
        self.a_counter = StruckScalerChannel(controller, ".S2")
        self.b_counter = StruckScalerChannel(controller, ".S3")
        with self.add_children_as_readables():
            self.mon = StruckScalerChannel(controller, suffix=".S1")
            self.a = CurrentAmpChannel(
                amp_a, self.a_counter.voltage, upperlimit=8.8, lowerlimit=0.68
            )
            self.b = CurrentAmpChannel(
                amp_b, self.b_counter.voltage, upperlimit=8.8, lowerlimit=0.68
            )
        super().__init__(name)


@pytest.fixture
async def controller() -> Struck32ChannelScalerCardController:
    async with init_devices(mock=True):
        controller = Struck32ChannelScalerCardController(
            "BLXX-EA-SCLR-01",
            stage_mode=CountMode.ONE_SHOT,
            unstage_mode=CountMode.AUTO,
        )
    set_mock_value(controller.integration_time, 1)
    return controller


@pytest.fixture
async def amp_a() -> FemtoDDPCA:
    async with init_devices(mock=True):
        amp_a = FemtoDDPCA(
            "BLXX-EA-IAMP-01:", "GAIN", raise_timetable=MockFemto3xxRaiseTime
        )
    return amp_a


@pytest.fixture
async def amp_b() -> FemtoDDPCA:
    async with init_devices(mock=True):
        amp_b = FemtoDDPCA(
            "BLXX-EA-IAMP-02:", "GAIN", raise_timetable=MockFemto3xxRaiseTime
        )
    return amp_b


@pytest.fixture
async def det(
    controller: Struck32ChannelScalerCardController,
    amp_a: FemtoDDPCA,
    amp_b: FemtoDDPCA,
) -> CurrentAmpScalerCard[TwoAmpChannels]:
    async with init_devices(mock=True):
        channels = TwoAmpChannels(controller, amp_a, amp_b)
        det = CurrentAmpScalerCard(
            channels=channels,
            controller=controller,
            auto_gain_channels=[channels.a, channels.b],
        )
    return det


def _simulate_counts(
    controller: Struck32ChannelScalerCardController,
    det: CurrentAmpScalerCard[TwoAmpChannels],
    counts: Mapping[str, list[float]],
) -> list[int]:
    """Each card count sets every channel's next count. Returns a one element list
    holding the number of card counts taken.
    """
    channels = {
        "mon": det.channel.mon,
        "a": det.channel.a_counter,
        "b": det.channel.b_counter,
    }
    iterators = {name: iter(values) for name, values in counts.items()}
    n_counts = [0]

    def on_count(*_, **__):
        n_counts[0] += 1
        for name, values in iterators.items():
            set_mock_value(channels[name].count, next(values))  # type: ignore

    callback_on_mock_put(controller.start_count, on_count)
    return n_counts


async def test_reading_has_currents_and_plain_counts(
    det: CurrentAmpScalerCard[TwoAmpChannels],
):
    set_mock_value(det.channel.mon.count, 5.0)
    await assert_reading(
        det,
        {
            "det-channel-mon-count": partial_reading(5.0),
            "det-channel-a-current": partial_reading(0.0),
            "det-channel-b-current": partial_reading(0.0),
        },
    )


async def test_trigger_counts_card_once_when_no_auto_gain(
    controller: Struck32ChannelScalerCardController,
    det: CurrentAmpScalerCard[TwoAmpChannels],
):
    set_mock_value(det.channel.a.auto_mode, False)
    set_mock_value(det.channel.b.auto_mode, False)
    n_counts = _simulate_counts(controller, det, {"a": [1e5], "b": [1e5]})
    await det.trigger()
    assert n_counts[0] == 1


async def test_auto_gain_adjusts_all_channels_together(
    run_engine: RunEngine,
    run_engine_documents: Mapping[str, list[dict]],
    controller: Struck32ChannelScalerCardController,
    det: CurrentAmpScalerCard[TwoAmpChannels],
    amp_a: FemtoDDPCA,
    amp_b: FemtoDDPCA,
):
    await amp_a.set(1e4)
    await amp_b.set(1e13)
    # a needs 3 gain increases, b needs 4 gain decreases, done in parallel: 5 counts.
    n_counts = _simulate_counts(
        controller,
        det,
        {
            "mon": [1.0, 2.0, 3.0, 4.0, 5.0],
            "a": [1e2, 1e3, 1e4, 1e5, 1e5],
            "b": [1e9, 1e8, 1e7, 1e6, 1e5],
        },
    )

    run_engine(count([det]))

    assert n_counts[0] == 5
    assert await amp_a.gain.get_value() == 1e7
    assert await amp_b.gain.get_value() == 1e9
    data = run_engine_documents["event"][0]["data"]
    assert data["det-channel-a-current"] == pytest.approx(1e-7)
    assert data["det-channel-b-current"] == pytest.approx(1e-9)
    assert data["det-channel-mon-count"] == 5.0


async def test_auto_gain_only_adjusts_channels_in_auto_mode(
    controller: Struck32ChannelScalerCardController,
    det: CurrentAmpScalerCard[TwoAmpChannels],
    amp_a: FemtoDDPCA,
    amp_b: FemtoDDPCA,
):
    await amp_a.set(1e4)
    await amp_b.set(1e13)
    set_mock_value(det.channel.b.auto_mode, False)
    n_counts = _simulate_counts(
        controller,
        det,
        {"a": [1e2, 1e3, 1e4, 1e5], "b": [1e9, 1e9, 1e9, 1e9]},
    )

    await det.trigger()

    assert n_counts[0] == 4
    assert await amp_a.gain.get_value() == 1e7
    assert await amp_b.gain.get_value() == 1e13


async def test_auto_gain_stops_when_gain_limit_reached(
    controller: Struck32ChannelScalerCardController,
    det: CurrentAmpScalerCard[TwoAmpChannels],
    amp_a: FemtoDDPCA,
    amp_b: FemtoDDPCA,
):
    await amp_a.set(1e13)
    await amp_b.set(1e9)
    set_mock_value(det.channel.b.auto_mode, False)
    # Signal too small even at the highest gain: one count, no change possible.
    n_counts = _simulate_counts(controller, det, {"a": [0.0], "b": [1e5]})

    await det.trigger()

    assert n_counts[0] == 1
    assert await amp_a.gain.get_value() == 1e13


async def test_set_sets_card_integration_time(
    run_engine: RunEngine,
    controller: Struck32ChannelScalerCardController,
    det: CurrentAmpScalerCard[TwoAmpChannels],
):
    run_engine(mv(det, 0.5))
    get_mock_put(controller.integration_time).assert_called_with(0.5)


async def test_stage_and_unstage_set_card_mode(
    controller: Struck32ChannelScalerCardController,
    det: CurrentAmpScalerCard[TwoAmpChannels],
):
    await det.stage()
    assert await controller.mode.get_value() == CountMode.ONE_SHOT
    await det.unstage()
    assert await controller.mode.get_value() == CountMode.AUTO
