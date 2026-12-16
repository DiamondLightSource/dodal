import pytest
from ophyd_async.core import init_devices
from ophyd_async.testing import assert_reading, partial_reading

from dodal.devices.beamlines.i10_1 import I10JScalerChannels
from dodal.devices.scaler_card import (
    CountMode,
    ScalerCardChannels,
    Struck32ChannelScalerCardController,
)


@pytest.fixture
async def scaler_controller() -> Struck32ChannelScalerCardController:
    async with init_devices(mock=True):
        scaler_controller = Struck32ChannelScalerCardController(
            prefix="BLXX-EA-DET-007:",
            stage_mode=CountMode.ONE_SHOT,
            unstage_mode=CountMode.AUTO,
        )
    return scaler_controller


@pytest.fixture
async def scaler_card(
    scaler_controller: Struck32ChannelScalerCardController,
) -> ScalerCardChannels[I10JScalerChannels]:
    async with init_devices(mock=True):
        scaler_card = ScalerCardChannels(
            channels=I10JScalerChannels(scaler_controller),
            controller=scaler_controller,
        )
    return scaler_card


async def test_i10j_scaler_card_channels_read(
    scaler_card: ScalerCardChannels[I10JScalerChannels],
):
    await assert_reading(
        scaler_card,
        {
            "scaler_card-channel-mon-count": partial_reading(0.0),
            "scaler_card-channel-tey-count": partial_reading(0.0),
            "scaler_card-channel-fy-count": partial_reading(0.0),
            "scaler_card-channel-fy2-count": partial_reading(0.0),
        },
    )
