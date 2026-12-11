from enum import Enum

import pytest
from ophyd_async.core import (
    init_devices,
    set_mock_value,
    soft_signal_r_and_setter,
    soft_signal_rw,
)
from ophyd_async.testing import assert_configuration, assert_reading, partial_reading

from dodal.devices.current_amplifiers import (
    SR570,
    CurrentAmpChannel,
    CurrentAmpWithAutoGain,
)
from dodal.devices.scaler_card import (
    Struck32ChannelScalerCardController,
    StruckScalerChannel,
)


class AmpWithVoltage(CurrentAmpWithAutoGain):
    """A current amplifier that reads back its own output voltage."""

    def __init__(self, name: str = "") -> None:
        self.sorted_gain_values = [1e3, 1e4, 1e5]
        self.gain = soft_signal_rw(float, initial_value=1e4)
        self.voltage, self.set_voltage = soft_signal_r_and_setter(float)
        super().__init__(upperlimit=5.0, lowerlimit=0.5, name=name)


@pytest.fixture
async def amp() -> AmpWithVoltage:
    async with init_devices(mock=True):
        amp = AmpWithVoltage()
    return amp


async def test_current_amp_with_auto_gain_reads_current_and_configuration(
    amp: AmpWithVoltage,
):
    amp.set_voltage(2.0)
    await assert_reading(amp, {"amp-current": partial_reading(2e-4)})
    await assert_configuration(
        amp,
        {
            "amp-upperlimit": partial_reading(5.0),
            "amp-lowerlimit": partial_reading(0.5),
            "amp-auto_mode": partial_reading(True),
        },
    )


@pytest.mark.parametrize(
    "voltage, expected_changed, expected_gain",
    [
        (2.0, False, 1e4),
        (-2.0, False, 1e4),
        (6.0, True, 1e3),
        (-6.0, True, 1e3),
        (0.1, True, 1e5),
    ],
)
async def test_current_amp_with_auto_gain_adjust_gain(
    amp: AmpWithVoltage,
    voltage: float,
    expected_changed: bool,
    expected_gain: float,
):
    amp.set_voltage(voltage)
    assert await amp.adjust_gain() is expected_changed
    assert await amp.gain.get_value() == expected_gain


async def test_current_amp_with_auto_gain_adjust_gain_at_gain_limit(
    amp: AmpWithVoltage,
):
    await amp.set(1e5)
    amp.set_voltage(0.1)
    assert await amp.adjust_gain() is False
    assert await amp.gain.get_value() == 1e5


class MockSR570RaiseTimeTable(float, Enum):
    SEN_1 = 0
    SEN_2 = 0
    SEN_3 = 0
    SEN_4 = 0


@pytest.fixture
async def sr570() -> SR570:
    async with init_devices(mock=True):
        sr570 = SR570("BLXX-EA-IAMP-01:", raise_timetable=MockSR570RaiseTimeTable)
    return sr570


@pytest.fixture
async def counter() -> StruckScalerChannel:
    async with init_devices(mock=True):
        controller = Struck32ChannelScalerCardController("BLXX-EA-SCLR-01")
        counter = StruckScalerChannel(controller, suffix=".S17")
    set_mock_value(controller.integration_time, 1)
    return counter


@pytest.fixture
async def channel(sr570: SR570, counter: StruckScalerChannel) -> CurrentAmpChannel:
    async with init_devices(mock=True):
        channel = CurrentAmpChannel(
            sr570, counter.voltage, upperlimit=4.8, lowerlimit=0.4
        )
    return channel


async def test_current_amp_channel_reads_current_from_voltage_and_amp_gain(
    channel: CurrentAmpChannel, sr570: SR570, counter: StruckScalerChannel
):
    await sr570.set(1e6)
    set_mock_value(counter.count, 2e5)
    await assert_reading(channel, {"channel-current": partial_reading(2e-6)})


async def test_current_amp_channel_set_sets_amp_gain(
    channel: CurrentAmpChannel, sr570: SR570
):
    await channel.set(1e6)
    assert await sr570.gain.get_value() == 1e6
    assert await channel.gain.get_value() == 1e6


async def test_current_amp_channel_steps_gain_with_amp_default_step(
    channel: CurrentAmpChannel, sr570: SR570, counter: StruckScalerChannel
):
    # SR570 steps by 3 gains by default.
    await sr570.set(1e6)
    set_mock_value(counter.count, 0.1e5)
    assert await channel.adjust_gain() is True
    assert await sr570.gain.get_value() == 1e7
