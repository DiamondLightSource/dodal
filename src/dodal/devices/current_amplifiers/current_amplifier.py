import asyncio
from abc import ABC

from bluesky.protocols import Movable
from ophyd_async.core import (
    AsyncStatus,
    Reference,
    SignalR,
    SignalRW,
    StandardReadable,
    StandardReadableFormat,
    derived_signal_r,
    derived_signal_rw,
    soft_signal_rw,
)


class CurrentAmp(ABC, StandardReadable, Movable[float]):
    """Abstract base class for current amplifier devices.

    Provides a common interface for setting the gain of a current amplifier and
    stepping it up or down through the gains it supports. Subclasses must create
    ``gain`` and ``sorted_gain_values`` before calling ``super().__init__``.

    Attributes:
        gain (SignalRW[float]): Current-to-voltage sensitivity in V/A.
    """

    gain: SignalRW[float]
    sorted_gain_values: list[float]

    def __init__(
        self,
        default_increase_gain: int = 1,
        default_decrease_gain: int = 1,
        name: str = "",
    ) -> None:
        """Configuration for the current amplifier.

        Args:
            default_increase_gain: When calling increase_gain method with no args, what
                default value to use.
            default_decrease_gain: When calling decrease_gain method with no args, what
                default value to use.
            name (str): Name of the device (optional).
        """
        self._default_increase_gain = default_increase_gain
        self._default_decrease_gain = default_decrease_gain
        super().__init__(name)

    @AsyncStatus.wrap
    async def set(self, value: float):
        await self.gain.set(value)

    async def increase_gain(self, value: int | None = None) -> bool:
        """Increase gain, increment by an optional amount. If not provided, then use a
        configured default. If the increment goes past the highest gain, the gain is
        set to the highest gain.

        Returns:
            bool: True if the gain was changed, False if it was already at the
                highest gain.
        """
        if value is None:
            value = self._default_increase_gain
        current_gain = await self.gain.get_value()
        current_index = self.sorted_gain_values.index(current_gain)
        max_index = len(self.sorted_gain_values) - 1
        if current_index == max_index:
            return False

        target_index = min(current_index + value, max_index)
        await self.set(self.sorted_gain_values[target_index])
        return True

    async def decrease_gain(self, value: int | None = None) -> bool:
        """Decrease gain, decrement by an optional amount. If not provided, then use a
        configured default. If the decrement goes past the lowest gain, the gain is
        set to the lowest gain.

        Returns:
            bool: True if the gain was changed, False if it was already at the
                lowest gain.
        """
        if value is None:
            value = self._default_decrease_gain
        current_gain = await self.gain.get_value()
        current_index = self.sorted_gain_values.index(current_gain)
        if current_index == 0:
            return False

        target_index = max(current_index - value, 0)
        await self.set(self.sorted_gain_values[target_index])
        return True


def _current_in(voltage: float, gain: float) -> float:
    """Convert voltage output back into the current input in Amp."""
    return voltage / gain


class CurrentAmpWithAutoGain(CurrentAmp):
    """Abstract base class for a current amplifier whose output voltage can be read,
    so its gain can be optimised automatically.

    Subclasses must create ``voltage`` as well as ``gain`` and ``sorted_gain_values``
    before calling ``super().__init__``. The voltage is only read here: acquiring a
    fresh measurement (e.g. counting a scaler card) is done by whatever owns the
    amplifier, which calls :meth:`adjust_gain` after each measurement until it returns
    False.

    Attributes:
        voltage (SignalR[float]): Amplifier output voltage in V.
        current (SignalR[float]): Derived current at the amplifier input in Amps,
            calculated from the output voltage and the gain.
        upperlimit (SignalRW[float]): Upper output voltage threshold in V used by
            automatic gain adjustment.
        lowerlimit (SignalRW[float]): Lower output voltage threshold in V used by
            automatic gain adjustment.
        auto_mode (SignalRW[bool]): Whether the gain is automatically optimised on
            acquisition.
    """

    voltage: SignalR[float]

    def __init__(
        self,
        upperlimit: float,
        lowerlimit: float,
        auto_mode: bool = True,
        default_increase_gain: int = 1,
        default_decrease_gain: int = 1,
        name: str = "",
    ) -> None:
        """Configure the automatic gain optimisation.

        Args:
            upperlimit: Upper output voltage threshold in V for automatic gain
                adjustment.
            lowerlimit: Lower output voltage threshold in V for automatic gain
                adjustment.
            auto_mode: Whether to automatically optimise the gain on acquisition.
            default_increase_gain: When calling increase_gain method with no args, what
                default value to use.
            default_decrease_gain: When calling decrease_gain method with no args, what
                default value to use.
            name: Name of the device.
        """
        with self.add_children_as_readables():
            self.current = derived_signal_r(
                _current_in, derived_units="A", voltage=self.voltage, gain=self.gain
            )
        with self.add_children_as_readables(StandardReadableFormat.CONFIG_SIGNAL):
            self.upperlimit = soft_signal_rw(float, initial_value=upperlimit, units="V")
            self.lowerlimit = soft_signal_rw(float, initial_value=lowerlimit, units="V")
            self.auto_mode = soft_signal_rw(bool, initial_value=auto_mode)
        super().__init__(
            default_increase_gain=default_increase_gain,
            default_decrease_gain=default_decrease_gain,
            name=name,
        )

    async def adjust_gain(self) -> bool:
        """Adjust the gain by one step if the last measured voltage is out of the
        configured limits.

        Returns:
            bool: True if the gain was changed, so a new measurement is needed.
        """
        upper_limit, lower_limit, voltage = await asyncio.gather(
            self.upperlimit.get_value(),
            self.lowerlimit.get_value(),
            self.voltage.get_value(),
        )
        voltage = abs(voltage)

        if lower_limit <= voltage <= upper_limit:
            return False

        if voltage > upper_limit:
            direction = "decrease"
            self.log.debug(
                f"Voltage {voltage} is above limit {upper_limit}. Decreasing gain..."
            )
            changed = await self.decrease_gain()
        else:
            direction = "increase"
            self.log.debug(
                f"Voltage {voltage} is below limit {lower_limit}. Increasing gain..."
            )
            changed = await self.increase_gain()

        if not changed:
            self.log.warning(
                f"Couldn't {direction} gain further. "
                "Input current might be out of range."
            )
        return changed


def _passthrough(value: float) -> float:
    return value


class CurrentAmpChannel(CurrentAmpWithAutoGain):
    """Adds automatic gain optimisation to a current amplifier that has no voltage
    readback of its own, by pairing it with the signal that measures its output, e.g.
    the voltage of the scaler card channel it is cabled to.

    The gain is passed through to the wrapped amplifier, so setting it (or stepping it
    during optimisation) changes the amplifier gain, using the amplifier's own default
    step sizes.
    """

    def __init__(
        self,
        current_amp: CurrentAmp,
        voltage: SignalR[float],
        upperlimit: float,
        lowerlimit: float,
        auto_mode: bool = True,
        name: str = "",
    ) -> None:
        """Configure the current amplifier channel.

        Args:
            current_amp: Current amplifier feeding the measured output.
            voltage: Signal giving the current amplifier output in V. The device that
                owns it must be connected separately, e.g. as a sibling in the same
                channel group.
            upperlimit: Upper output voltage threshold in V for automatic gain
                adjustment.
            lowerlimit: Lower output voltage threshold in V for automatic gain
                adjustment.
            auto_mode: Whether to automatically optimise the gain on acquisition.
            name: Name of the device.
        """
        self._current_amp_ref = Reference(current_amp)
        self.sorted_gain_values = current_amp.sorted_gain_values
        self.gain = derived_signal_rw(
            _passthrough, current_amp.set, derived_units="V/A", value=current_amp.gain
        )
        self.voltage = derived_signal_r(_passthrough, derived_units="V", value=voltage)
        super().__init__(
            upperlimit=upperlimit,
            lowerlimit=lowerlimit,
            auto_mode=auto_mode,
            name=name,
        )

    async def increase_gain(self, value: int | None = None) -> bool:
        """Increase the wrapped amplifier's gain, using its default step if not
        given.
        """
        return await self._current_amp_ref().increase_gain(value)

    async def decrease_gain(self, value: int | None = None) -> bool:
        """Decrease the wrapped amplifier's gain, using its default step if not
        given.
        """
        return await self._current_amp_ref().decrease_gain(value)
