import pytest
from ophyd_async.core import get_mock_put, init_devices, set_mock_value
from ophyd_async.testing import assert_configuration, assert_reading, partial_reading

from dodal.devices.beamlines.i10_1 import (
    ElectromagnetScalerChannels,
    HfmScalerChannels,
)
from dodal.devices.current_amplifiers import SR570, CurrentAmpScalerCard
from dodal.devices.scaler_card import CountMode, Struck32ChannelScalerCardController


@pytest.fixture
async def scaler_controller() -> Struck32ChannelScalerCardController:
    async with init_devices(mock=True):
        scaler_controller = Struck32ChannelScalerCardController(
            prefix="BLXX-EA-DET-007:",
            stage_mode=CountMode.ONE_SHOT,
            unstage_mode=CountMode.AUTO,
        )
    set_mock_value(scaler_controller.integration_time, 1)
    return scaler_controller


@pytest.fixture
async def amps() -> tuple[SR570, SR570, SR570]:
    async with init_devices(mock=True):
        amp1 = SR570("BLXX-DI-IAMP-01:")
        amp2 = SR570("BLXX-DI-IAMP-02:")
        amp3 = SR570("BLXX-DI-IAMP-03:")
    return amp1, amp2, amp3


@pytest.fixture
async def electromagnet_card(
    scaler_controller: Struck32ChannelScalerCardController,
    amps: tuple[SR570, SR570, SR570],
) -> CurrentAmpScalerCard[ElectromagnetScalerChannels]:
    async with init_devices(mock=True):
        channels = ElectromagnetScalerChannels(
            scaler_controller, *amps, upperlimit=4.8, lowerlimit=0.4
        )
        electromagnet_card = CurrentAmpScalerCard(
            channels=channels,
            controller=scaler_controller,
            auto_gain_channels=[channels.mon, channels.tey, channels.fy],
        )
    return electromagnet_card


@pytest.fixture
async def hfm_card(
    scaler_controller: Struck32ChannelScalerCardController,
    amps: tuple[SR570, SR570, SR570],
) -> CurrentAmpScalerCard[HfmScalerChannels]:
    async with init_devices(mock=True):
        channels = HfmScalerChannels(
            scaler_controller, *amps, upperlimit=4.8, lowerlimit=0.4
        )
        hfm_card = CurrentAmpScalerCard(
            channels=channels,
            controller=scaler_controller,
            auto_gain_channels=[channels.tey, channels.fy, channels.fy2],
        )
    return hfm_card


async def test_electromagnet_card_reads_currents_and_plain_counts(
    electromagnet_card: CurrentAmpScalerCard[ElectromagnetScalerChannels],
):
    set_mock_value(electromagnet_card.channel.fy2.count, 7.0)
    await assert_reading(
        electromagnet_card,
        {
            "electromagnet_card-channel-mon-current": partial_reading(0.0),
            "electromagnet_card-channel-tey-current": partial_reading(0.0),
            "electromagnet_card-channel-fy-current": partial_reading(0.0),
            "electromagnet_card-channel-fy2-count": partial_reading(7.0),
        },
    )


async def test_hfm_card_reads_currents_and_plain_counts(
    hfm_card: CurrentAmpScalerCard[HfmScalerChannels],
):
    await assert_reading(
        hfm_card,
        {
            "hfm_card-channel-mon-count": partial_reading(0.0),
            "hfm_card-channel-tey-current": partial_reading(0.0),
            "hfm_card-channel-fy-current": partial_reading(0.0),
            "hfm_card-channel-fy2-current": partial_reading(0.0),
        },
    )


async def test_card_configuration_has_integration_time_and_auto_gain_settings(
    hfm_card: CurrentAmpScalerCard[HfmScalerChannels],
):
    channel_config = {
        f"hfm_card-channel-{channel}-{setting}": partial_reading(value)
        for channel in ("tey", "fy", "fy2")
        for setting, value in (
            ("auto_mode", True),
            ("upperlimit", 4.8),
            ("lowerlimit", 0.4),
        )
    }
    await assert_configuration(
        hfm_card,
        {
            "scaler_controller-integration_time": partial_reading(1.0),
            **channel_config,
        },
    )


async def test_card_trigger_counts_once_without_auto_gain(
    scaler_controller: Struck32ChannelScalerCardController,
    hfm_card: CurrentAmpScalerCard[HfmScalerChannels],
):
    for channel in [hfm_card.channel.tey, hfm_card.channel.fy, hfm_card.channel.fy2]:
        set_mock_value(channel.auto_mode, False)
    await hfm_card.trigger()
    get_mock_put(scaler_controller.start_count).assert_called_once_with(True)


async def test_card_stage_sets_controller_mode(
    scaler_controller: Struck32ChannelScalerCardController,
    hfm_card: CurrentAmpScalerCard[HfmScalerChannels],
):
    await hfm_card.stage()
    assert await scaler_controller.mode.get_value() == CountMode.ONE_SHOT
    await hfm_card.unstage()
    assert await scaler_controller.mode.get_value() == CountMode.AUTO
