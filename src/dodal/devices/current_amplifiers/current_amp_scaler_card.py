import asyncio
from typing import TypeVar

from ophyd_async.core import (
    AsyncStatus,
    Device,
    Reference,
    SignalR,
    StandardReadable,
    StandardReadableFormat,
    derived_signal_r,
    soft_signal_rw,
)

from dodal.devices.current_amplifiers.current_amplifier import CurrentAmp
from dodal.devices.scaler_card import ScalerCard, ScalerCardController
from dodal.log import LOGGER


def _current_in(voltage: float, gain: float) -> float:
    """Convert voltage output back into the current input in Amp."""
    return voltage / gain


class CurrentAmpChannel(StandardReadable):
    """A card channel fed by a current amplifier.

    Converts the measured amplifier output voltage into the current at its input, in
    Amps, and provides a single automatic gain adjustment step. Triggering is done by
    the :class:`CurrentAmpScalerCard` the channel belongs to, so that one count of the
    card serves all of its channels.

    Attributes:
        current (SignalR[float]): Derived current in Amps, calculated from the
            output voltage and the amplifier gain.
        auto_mode (SignalRW[bool]): Configuration signal controlling whether the
            amplifier gain is automatically optimised on trigger.
    """

    def __init__(
        self,
        current_amp: CurrentAmp,
        voltage: SignalR[float],
        auto_mode: bool = True,
        name: str = "",
    ) -> None:
        """Configure the current amplifier channel.

        Args:
            current_amp: Current amplifier providing the gain and output voltage
                limits for gain optimisation.
            voltage: Signal giving the current amplifier output in V, updated by a
                count of the card. The device that owns it must be connected
                separately, e.g. as a sibling in the same channel group.
            auto_mode: Whether to automatically optimise the amplifier gain on
                trigger.
            name: Name of the device.
        """
        self._current_amp_ref = Reference(current_amp)
        self._voltage_ref = Reference(voltage)
        with self.add_children_as_readables():
            self.current = derived_signal_r(
                _current_in,
                derived_units="A",
                voltage=voltage,
                gain=current_amp.gain,
            )
        with self.add_children_as_readables(StandardReadableFormat.CONFIG_SIGNAL):
            self.auto_mode = soft_signal_rw(bool, initial_value=auto_mode)
        super().__init__(name)

    @property
    def current_amp(self) -> CurrentAmp:
        return self._current_amp_ref()

    async def adjust_gain(self) -> bool:
        """Adjust the amplifier gain by one step if the last measured voltage is out
        of the amplifier's configured limits.

        Returns:
            bool: True if the gain was changed, so a new measurement is needed.
        """
        upper_limit, lower_limit, voltage = await asyncio.gather(
            self.current_amp.upperlimit.get_value(),
            self.current_amp.lowerlimit.get_value(),
            self._voltage_ref().get_value(),
        )
        voltage = abs(voltage)

        if lower_limit <= voltage <= upper_limit:
            return False

        if voltage > upper_limit:
            direction = "decrease"
            self.log.debug(
                f"Voltage {voltage} is above limit {upper_limit}. Decreasing gain..."
            )
            changed = await self.current_amp.decrease_gain()
        else:
            direction = "increase"
            self.log.debug(
                f"Voltage {voltage} is below limit {lower_limit}. Increasing gain..."
            )
            changed = await self.current_amp.increase_gain()

        if not changed:
            self.log.warning(
                f"Couldn't {direction} gain further. "
                "Input current might be out of range."
            )
        return changed


def _find_current_amp_channels(device: Device) -> list[CurrentAmpChannel]:
    if isinstance(device, CurrentAmpChannel):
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
    of its channels are acquired together. Channels may be :class:`CurrentAmpChannel`
    (read as a current in Amps) or plain counter channels (read as counts), grouped
    in a custom device or a DeviceMap.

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

    async def auto_gain(self, channels: list[CurrentAmpChannel]) -> None:
        """Count the card and optimise the given channels' gains until none change.

        On return, the card holds a count taken at the final gains of all channels.
        """
        controller = self.controller_ref()
        max_attempts = max(len(c.current_amp.sorted_gain_values) for c in channels)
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
