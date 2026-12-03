from collections.abc import Mapping
from enum import Enum
from unittest import mock
from unittest.mock import AsyncMock, Mock

import pytest
from bluesky.plan_stubs import abs_set, mv
from bluesky.plans import count
from bluesky.run_engine import RunEngine
from ophyd_async.core import (
    callback_on_mock_put,
    get_mock_put,
    init_devices,
    set_mock_value,
)
from ophyd_async.testing import assert_configuration, assert_reading, partial_reading

from dodal.devices.current_amplifiers import (
    SR570,
    SR570_GAIN_CONFIGURATION,
    CurrentAmpDet,
    SR570FineGainTable,
    SR570GainTable,
    StruckScalerChannel,
)
from dodal.devices.current_amplifiers.current_amplifier_detector import CurrentAmpDet
from dodal.devices.scaler_card import CountMode, Struck32ChannelScalerCardController


class MockSR570RaiseTimeTable(float, Enum):
    """Mock raise time(s) for SR570 current amplifier to speed up test."""

    SEN_1 = 0
    SEN_2 = 0
    SEN_3 = 0
    SEN_4 = 0


def sr570_setting_for_gain(
    gain: float,
) -> tuple[SR570GainTable, SR570FineGainTable]:
    """Find the coarse and fine settings for a sensitivity."""
    return next(
        (coarse, fine)
        for coarse, fine_gains in SR570_GAIN_CONFIGURATION.items()
        for fine, sensitivity in fine_gains.items()
        if sensitivity == gain
    )


@pytest.fixture
async def mock_sr570(prefix: str = "BLXX-EA-DET-007:", suffix: str = "Gain") -> SR570:
    async with init_devices(mock=True):
        mock_sr570 = SR570(
            prefix,
            suffix=suffix,
            raise_timetable=MockSR570RaiseTimeTable,
            upperlimit=4.7,
            lowerlimit=0.4,
        )
    return mock_sr570


@pytest.fixture
async def mock_scaler_controller(
    prefix: str = "BLXX-EA-DET-007:",
) -> Struck32ChannelScalerCardController:
    async with init_devices(mock=True):
        mock_scaler_controller = Struck32ChannelScalerCardController(prefix=prefix)
    return mock_scaler_controller


@pytest.fixture
async def mock_struck_scaler(
    mock_scaler_controller: Struck32ChannelScalerCardController, suffix: str = ".s17"
) -> StruckScalerChannel:
    async with init_devices(mock=True):
        mock_struck_scaler = StruckScalerChannel(mock_scaler_controller, suffix=suffix)
    return mock_struck_scaler


@pytest.fixture
async def mock_sr570_struck_scaler_detector(
    mock_struck_scaler: StruckScalerChannel,
    mock_scaler_controller: Struck32ChannelScalerCardController,
    mock_sr570: SR570,
) -> CurrentAmpDet:
    async with init_devices(mock=True):
        mock_sr570_struck_scaler_detector = CurrentAmpDet(
            current_amp=mock_sr570,
            voltage=mock_struck_scaler.voltage,
            controller=mock_scaler_controller,
        )
    return mock_sr570_struck_scaler_detector


@pytest.mark.parametrize(
    "gain, wait_time",
    [(1e3, 1e-4), (1e6, 1e-4), (2e6, 0.15), (2e7, 0.15), (2e9, 0.2), (1e12, 0.2)],
)
@mock.patch("asyncio.sleep")
async def test_sr570_set(
    sleep: AsyncMock,
    mock_sr570: SR570,
    run_engine: RunEngine,
    gain: float,
    wait_time: float,
):
    run_engine(abs_set(mock_sr570, gain, wait=True))

    assert await mock_sr570.gain.get_value() == pytest.approx(gain)
    assert await mock_sr570.gain.get_value() == pytest.approx(gain)

    # Extra sleeps either side of set are Bluesky's sleep, which are set to 0.
    for actual, expected in zip(
        sleep.call_args[0], [0, 0, wait_time, 0, 0], strict=False
    ):
        assert actual == expected


@pytest.mark.parametrize("gain", [1e-2, 1, "ssdfsden_212341"])
@mock.patch("asyncio.sleep")
async def test_sr570_set_fail_out_of_range(
    sleep: AsyncMock,
    mock_sr570: SR570,
    gain,
):
    with pytest.raises(ValueError) as e:
        await mock_sr570.set(gain)

    available = [
        f"{sensitivity:.0e}"
        for fine_gains in SR570_GAIN_CONFIGURATION.values()
        for sensitivity in fine_gains.values()
    ]

    assert str(e.value) == (
        f"Gain value {gain} is not within {mock_sr570.name} range.\n"
        f"Available gains: {available}"
    )

    sleep.assert_not_called()


@pytest.mark.parametrize(
    "starting_gain, gain_change_count, final_gain",
    [
        (1e3, 1, 1e4),
        (5e3, 5, 5e8),
        (2e4, 3, 2e7),
        (1e5, 6, 1e11),
    ],
)
@mock.patch("asyncio.sleep")
async def test_sr570_increase_gain(
    sleep: AsyncMock,
    mock_sr570: SR570,
    starting_gain: float,
    gain_change_count: int,
    final_gain: float,
):
    await mock_sr570.set(starting_gain)

    for _ in range(gain_change_count):
        await mock_sr570.increase_gain()

    assert await mock_sr570.gain.get_value() == pytest.approx(final_gain)
    assert sleep.call_count == gain_change_count + 1


@mock.patch("asyncio.sleep")
async def test_sr570_increase_gain_returns_false_when_already_at_max_gain(
    sleep: AsyncMock,
    mock_sr570: SR570,
):
    await mock_sr570.set(mock_sr570.sorted_gain_values[-1])
    get_mock_put(mock_sr570.coarse_gain).reset_mock()
    get_mock_put(mock_sr570.fine_gain).reset_mock()
    sleep.reset_mock()

    assert not await mock_sr570.increase_gain()

    get_mock_put(mock_sr570.coarse_gain).assert_not_called()
    get_mock_put(mock_sr570.fine_gain).assert_not_called()
    sleep.assert_not_called()


@mock.patch("asyncio.sleep")
async def test_sr570_increase_gain_past_max_gain_sets_max_gain_and_returns_true(
    sleep: AsyncMock,
    mock_sr570: SR570,
):
    # One below max, so the default step of 3 goes past the end of the table.
    await mock_sr570.set(mock_sr570.sorted_gain_values[-2])

    assert await mock_sr570.increase_gain()

    assert await mock_sr570.gain.get_value() == mock_sr570.sorted_gain_values[-1]


@pytest.mark.parametrize(
    "starting_gain, gain_change_count, final_gain",
    [
        (1e8, 5, 1e3),
        (5e9, 3, 5e6),
        (2e11, 3, 2e8),
        (1e12, 8, 1e4),
    ],
)
@mock.patch("asyncio.sleep")
async def test_sr570_decrease_gain(
    sleep: AsyncMock,
    mock_sr570: SR570,
    starting_gain: float,
    gain_change_count: int,
    final_gain: float,
):
    await mock_sr570.set(starting_gain)

    for _ in range(gain_change_count):
        await mock_sr570.decrease_gain()

    assert await mock_sr570.gain.get_value() == pytest.approx(final_gain)
    assert sleep.call_count == gain_change_count + 1


@mock.patch("asyncio.sleep")
async def test_sr570_decrease_gain_returns_false_when_already_at_min_gain(
    sleep: AsyncMock,
    mock_sr570: SR570,
):
    await mock_sr570.set(mock_sr570.sorted_gain_values[0])
    get_mock_put(mock_sr570.coarse_gain).reset_mock()
    get_mock_put(mock_sr570.fine_gain).reset_mock()
    sleep.reset_mock()

    assert not await mock_sr570.decrease_gain()

    get_mock_put(mock_sr570.coarse_gain).assert_not_called()
    get_mock_put(mock_sr570.fine_gain).assert_not_called()
    sleep.assert_not_called()


@mock.patch("asyncio.sleep")
async def test_sr570_decrease_gain_past_min_gain_sets_min_gain_and_returns_true(
    sleep: AsyncMock,
    mock_sr570: SR570,
):
    # One above min, so the default step of 3 goes past the start of the table.
    await mock_sr570.set(mock_sr570.sorted_gain_values[1])

    assert await mock_sr570.decrease_gain()

    assert await mock_sr570.gain.get_value() == mock_sr570.sorted_gain_values[0]


@pytest.mark.parametrize(
    "starting_gain, gain, expected_order",
    [
        # Into mA/V, which only has a fine gain of 1: set the fine gain first.
        (5e5, 1e3, ["fine_gain", "coarse_gain"]),
        # Out of mA/V to a fine gain it doesn't have: set the coarse gain first.
        (1e3, 5e5, ["coarse_gain", "fine_gain"]),
        (2e6, 5e9, ["coarse_gain", "fine_gain"]),
    ],
)
async def test_sr570_set_orders_coarse_and_fine_gain_so_each_is_valid(
    mock_sr570: SR570,
    starting_gain: float,
    gain: float,
    expected_order: list[str],
):
    await mock_sr570.set(starting_gain)
    puts = Mock()
    puts.attach_mock(get_mock_put(mock_sr570.coarse_gain), "coarse_gain")
    puts.attach_mock(get_mock_put(mock_sr570.fine_gain), "fine_gain")
    puts.reset_mock()

    await mock_sr570.set(gain)

    assert [name for name, *_ in puts.mock_calls] == expected_order
    assert await mock_sr570.gain.get_value() == gain


async def test_sr570_read(mock_sr570: SR570):
    # First value from SR570_GAIN_CONFIGURATION is default.
    await assert_reading(mock_sr570, {"mock_sr570-gain": partial_reading(1000)})


async def test_sr570_configutation(mock_sr570: SR570):
    await assert_configuration(
        mock_sr570,
        {
            "mock_sr570-lowerlimit": partial_reading(0.4),
            "mock_sr570-upperlimit": partial_reading(4.7),
        },
    )


@pytest.mark.parametrize(
    "gain, raw_count, expected_current",
    [
        (1e3, 0.51e5, 0.51e-3),
        (5e3, -10e5, -2e-3),
        (2e6, 5.2e5, 2.6e-6),
        (2e8, 2.2e5, 1.1e-8),
        (2e10, 8.7e5, 4.35e-10),
        (2e4, 0.0, 0.0),
    ],
)
async def test_sr570_struck_scaler_read(
    run_engine: RunEngine,
    run_engine_documents: Mapping[str, list[dict]],
    mock_sr570_struck_scaler_detector: CurrentAmpDet,
    mock_struck_scaler: StruckScalerChannel,
    mock_scaler_controller: Struck32ChannelScalerCardController,
    mock_sr570: SR570,
    gain: float,
    raw_count: float,
    expected_current: float,
):
    coarse_gain, fine_gain = sr570_setting_for_gain(gain)

    set_mock_value(mock_sr570.coarse_gain, coarse_gain)
    set_mock_value(mock_sr570.fine_gain, fine_gain)

    set_mock_value(mock_struck_scaler.count, raw_count)
    set_mock_value(mock_scaler_controller.integration_time, 1)
    set_mock_value(mock_sr570_struck_scaler_detector.auto_mode, False)

    run_engine(count([mock_sr570_struck_scaler_detector]))

    assert run_engine_documents["event"][0]["data"][
        "mock_sr570_struck_scaler_detector-current"
    ] == pytest.approx(expected_current)


@pytest.mark.parametrize(
    "gain, raw_count, expected_current",
    [
        (1e6, [1e2, 1e3, 1e4, 1e5, 1e5], 1e-9),
        (1e3, [1e5, 1e5], 1e-3),
        (1e6, [520e5, 52e5, 5.2e5, 5.2e4, 5.2e4], 5.2e-4),
        (1e9, [22.2e5, 2.22e5, 2.22e5], 2.22e-8),
        (2e4, [0.0] * (30 - 5), 0.0),
        (2e4, [-200.0e5, -10.0e5, -10.0e5], -0.01),
        (1e11, [0.002e5, 0.004e5, 0.01e5, 0.02e5, 0.02e5], 2e-14),
    ],
)
async def test_sr570_struck_scaler_read_with_autogain(
    run_engine: RunEngine,
    run_engine_documents: Mapping[str, list[dict]],
    mock_sr570_struck_scaler_detector: CurrentAmpDet,
    mock_struck_scaler: StruckScalerChannel,
    mock_scaler_controller: Struck32ChannelScalerCardController,
    gain: float,
    raw_count: list[float],
    expected_current: float,
):
    current_amp = mock_sr570_struck_scaler_detector._current_amp_ref()
    await current_amp.set(gain)

    set_mock_value(mock_sr570_struck_scaler_detector.auto_mode, True)

    rbv_mocks = Mock()
    rbv_mocks.get.side_effect = raw_count

    def set_mock_counter():
        set_mock_value(mock_struck_scaler.count, rbv_mocks.get())

    callback_on_mock_put(
        mock_scaler_controller.start_count,
        lambda *_, **__: set_mock_counter(),
    )

    run_engine(mv(mock_sr570_struck_scaler_detector, 1))
    run_engine(count([mock_sr570_struck_scaler_detector]))

    assert run_engine_documents["event"][0]["data"][
        "mock_sr570_struck_scaler_detector-current"
    ] == pytest.approx(expected_current, rel=1e-14)


@pytest.mark.parametrize(
    "auto_mode, raw_count, expected_triggers",
    [
        (False, [1e5], 1),
        (True, [1e5], 1),
        (True, [1e2, 1e3, 1e4, 1e5], 4),
    ],
)
async def test_sr570_struck_scaler_trigger_does_not_double_count(
    run_engine: RunEngine,
    mock_sr570_struck_scaler_detector: CurrentAmpDet,
    mock_struck_scaler: StruckScalerChannel,
    mock_scaler_controller: Struck32ChannelScalerCardController,
    auto_mode: bool,
    raw_count: list[float],
    expected_triggers: int,
):
    current_amp = mock_sr570_struck_scaler_detector._current_amp_ref()
    await current_amp.set(1e6)
    set_mock_value(mock_sr570_struck_scaler_detector.auto_mode, auto_mode)

    rbv_mocks = Mock()
    rbv_mocks.get.side_effect = raw_count

    def set_mock_counter():
        set_mock_value(mock_struck_scaler.count, rbv_mocks.get())

    callback_on_mock_put(
        mock_scaler_controller.start_count,
        lambda *_, **__: set_mock_counter(),
    )

    run_engine(mv(mock_sr570_struck_scaler_detector, 1))
    run_engine(count([mock_sr570_struck_scaler_detector]))

    assert rbv_mocks.get.call_count == expected_triggers


def test_sr570_struck_scaler_detector_set_sets_counter_integration_time(
    run_engine: RunEngine,
    mock_sr570_struck_scaler_detector: CurrentAmpDet,
    mock_struck_scaler: StruckScalerChannel,
    mock_scaler_controller: Struck32ChannelScalerCardController,
):
    run_engine(mv(mock_sr570_struck_scaler_detector, 0.5))
    get_mock_put(mock_scaler_controller.integration_time).assert_awaited_once_with(0.5)


async def test_sr570_struck_scaler_auto_gain_takes_final_count_when_attempts_exhausted(
    run_engine: RunEngine,
    run_engine_documents: Mapping[str, list[dict]],
    mock_sr570_struck_scaler_detector: CurrentAmpDet,
    mock_struck_scaler: StruckScalerChannel,
    mock_scaler_controller: Struck32ChannelScalerCardController,
    caplog: pytest.LogCaptureFixture,
):
    current_amp = mock_sr570_struck_scaler_detector._current_amp_ref()
    await current_amp.set(1e6)
    set_mock_value(mock_sr570_struck_scaler_detector.auto_mode, True)

    # Alternate between above the upper limit and below the lower limit, so the gain
    # changes on every attempt and the attempts run out. The extra final count is
    # taken at the final gain and is the one that gets read.
    max_attempts = len(current_amp.sorted_gain_values)
    final_count = 1e5
    raw_count = [1e7 if i % 2 == 0 else 0.0 for i in range(max_attempts)]
    raw_count.append(final_count)

    rbv_mocks = Mock()
    rbv_mocks.get.side_effect = raw_count

    def set_mock_counter():
        set_mock_value(mock_struck_scaler.count, rbv_mocks.get())

    callback_on_mock_put(
        mock_scaler_controller.start_count,
        lambda *_, **__: set_mock_counter(),
    )

    run_engine(mv(mock_sr570_struck_scaler_detector, 1))
    run_engine(count([mock_sr570_struck_scaler_detector]))

    assert rbv_mocks.get.call_count == max_attempts + 1
    assert (
        f"Reached maximum gain optimisation attempts of {max_attempts}." in caplog.text
    )
    final_gain = await current_amp.gain.get_value()
    assert run_engine_documents["event"][0]["data"][
        "mock_sr570_struck_scaler_detector-current"
    ] == pytest.approx(final_count / 1e5 / final_gain)


async def test_sr570_struck_scaler_detector_stage_and_unstage_set_controller_mode(
    mock_sr570: SR570,
):
    async with init_devices(mock=True):
        controller = Struck32ChannelScalerCardController(
            prefix="BLXX-EA-DET-007:",
            stage_mode=CountMode.ONE_SHOT,
            unstage_mode=CountMode.AUTO,
        )
        channel = StruckScalerChannel(controller, suffix=".s17")
        detector = CurrentAmpDet(
            current_amp=mock_sr570, voltage=channel.voltage, controller=controller
        )
    await mock_sr570.set(1e6)
    set_mock_value(controller.integration_time, 1)
    await detector.stage()
    assert await controller.mode.get_value() == CountMode.ONE_SHOT
    await detector.unstage()
    assert await controller.mode.get_value() == CountMode.AUTO


async def test_sr570_struck_scaler_auto_gain_counts_again_after_gain_clamped_to_limit(
    run_engine: RunEngine,
    run_engine_documents: Mapping[str, list[dict]],
    mock_sr570_struck_scaler_detector: CurrentAmpDet,
    mock_struck_scaler: StruckScalerChannel,
    mock_scaler_controller: Struck32ChannelScalerCardController,
    mock_sr570: SR570,
    caplog: pytest.LogCaptureFixture,
):
    # One above min gain, and the voltage is too high. The default step of 3 goes
    # past the start of the table, so the gain is clamped to the min gain. That is
    # still a gain change, so the card must count again at the new gain before it
    # finds it can't decrease further.
    await mock_sr570.set(mock_sr570.sorted_gain_values[1])
    set_mock_value(mock_sr570_struck_scaler_detector.auto_mode, True)

    rbv_mocks = Mock()
    rbv_mocks.get.side_effect = [1e6, 9e5]

    def set_mock_counter():
        set_mock_value(mock_struck_scaler.count, rbv_mocks.get())

    callback_on_mock_put(
        mock_scaler_controller.start_count, lambda *_, **__: set_mock_counter()
    )

    run_engine(mv(mock_sr570_struck_scaler_detector, 1))
    run_engine(count([mock_sr570_struck_scaler_detector]))

    min_gain = mock_sr570.sorted_gain_values[0]
    assert rbv_mocks.get.call_count == 2
    assert await mock_sr570.gain.get_value() == min_gain
    assert "Couldn't decrease gain further" in caplog.text
    # Current from the second count, taken at the min gain.
    assert run_engine_documents["event"][0]["data"][
        "mock_sr570_struck_scaler_detector-current"
    ] == pytest.approx(9e5 / 1e5 / min_gain)
