import asyncio
from typing import TypeVar

from ophyd_async.core import AsyncStatus, Device

from dodal.devices.current_amplifiers.current_amplifier import CurrentAmpWithAutoGain
from dodal.devices.scaler_card import ScalerCard, ScalerCardController
from dodal.log import LOGGER


def _find_current_amp_channels(device: Device) -> list[CurrentAmpWithAutoGain]:
    if isinstance(device, CurrentAmpWithAutoGain):
        return [device]
    return [
        channel
        for _, child in device.children()
        for channel in _find_current_amp_channels(child)
    ]


ChannelsT = TypeVar("ChannelsT", bound=Device)


class CurrentAmpScalerCard(ScalerCard[ChannelsT]):
    """Scaler card whose channels are fed by current amplifiers.

    A single detector for a physical card: every trigger counts the card once, so all
    of its channels are acquired together. Channels may be
    :class:`CurrentAmpWithAutoGain` devices such as :class:`CurrentAmpChannel` (read
    as a current in Amps) or plain counter channels (read as counts), grouped in a
    custom device or a DeviceMap.

    Automatic gain optimisation is configured per channel via its ``auto_mode``. On
    trigger, the card is counted and every auto channel whose voltage is out of range
    has its gain adjusted at the same time. The card is counted again until no gain
    changes, so the final count is valid for all channels.
    """

    def __init__(
        self, channels: ChannelsT, controller: ScalerCardController, name: str = ""
    ):
        """Configure the current amplifier scaler card.

        Args:
            channels: Device holding the card channels, e.g. a custom device of
                :class:`CurrentAmpChannel` and plain counter channels.
            controller: Controller of the scaler card the channels belong to.
            name: Name of the device.
        """
        self._current_amp_channels = _find_current_amp_channels(channels)
        super().__init__(channels=channels, controller=controller, name=name)

    async def auto_gain(self, channels: list[CurrentAmpWithAutoGain]) -> None:
        """Count the card and optimise the given channels' gains until none change.

        On return, the card holds a count taken at the final gains of all channels.
        """
        controller = self.controller_ref()
        max_attempts = max(len(c.sorted_gain_values) for c in channels)
        for _ in range(max_attempts):
            await controller.trigger()
            changed = await asyncio.gather(*(c.adjust_gain() for c in channels))
            if not any(changed):
                break
        else:
            self.log.warning(
                f"Reached maximum gain optimisation attempts of {max_attempts}."
            )
            # A gain was changed on the final attempt, so take a fresh count at the
            # final gains.
            await controller.trigger()
        LOGGER.debug(f"{self.name} finished optimising gain.")

    @AsyncStatus.wrap
    async def trigger(self) -> None:
        """Count the card, optimising the gain of channels in auto mode first.

        The final count taken during optimisation is used as the acquisition.
        """
        auto_modes = await asyncio.gather(
            *(c.auto_mode.get_value() for c in self._current_amp_channels)
        )
        auto_channels = [
            c
            for c, auto in zip(self._current_amp_channels, auto_modes, strict=True)
            if auto
        ]
        if auto_channels:
            LOGGER.info(f"{self.name}-Attempting auto-gain")
            await self.auto_gain(auto_channels)
        else:
            await self.controller_ref().trigger()
