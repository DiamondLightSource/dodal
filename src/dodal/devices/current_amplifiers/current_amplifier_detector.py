import asyncio

from bluesky.protocols import Movable, Triggerable
from ophyd_async.core import (
    AsyncStatus,
    Reference,
    SignalR,
    StandardReadable,
    StandardReadableFormat,
    derived_signal_r,
    soft_signal_rw,
)

from dodal.devices.current_amplifiers.current_amplifier import CurrentAmp
from dodal.devices.scaler_card import ScalerCardController
from dodal.log import LOGGER


def _current_in(voltage: float, gain: float) -> float:
    """Convert voltage output back into the current input in Amp."""
    return voltage / gain


class CurrentAmpDet(StandardReadable, Triggerable, Movable[float]):
    """Current amplifier detector composed of a current amplifier, the voltage signal
    measuring its output and the controller of the card that acquires it.

    Provides automatic gain optimisation to keep the amplifier output within a configured
    voltage range and converts the measured output voltage into the corresponding
    detector current in. Units are in Amps.

    Automatic gain adjustment can be enabled or disabled via ``auto_mode`` signal.
    When enabled, the amplifier gain is optimised before the final acquisition.

    Attributes:
        current (SignalR[float]): Derived detector current in Amps, calculated from the
            output voltage and amplifier sensitivity.
        auto_mode (SignalRW[bool]): Configuration signal controlling whether automatic
            gain optimisation is performed before acquisition.
    """

    def __init__(
        self,
        current_amp: CurrentAmp,
        voltage: SignalR[float],
        controller: ScalerCardController,
        auto_mode: bool = True,
        name: str = "",
    ) -> None:
        """Configure the current amplifier detector.

        Args:
            current_amp: Current amplifier providing the sensitivity and output voltage
                limits for gain optimisation.
            voltage: Signal giving the current amplifier output in V, updated by a
                count of the controller.
            controller: Controller of the card that acquires the voltage. Setting,
                triggering and staging the detector are delegated to it.
            auto_mode: Whether to automatically optimise the amplifier gain before each
                acquisition.
            name: Name of the device.
        """
        self._current_amp_ref = Reference(current_amp)
        self._voltage_ref = Reference(voltage)
        self.controller_ref = Reference(controller)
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

    @AsyncStatus.wrap
    async def auto_gain(self) -> None:
        """Automatically optimise the current amplifier gain.

        Repeatedly trigger the controller and adjust the amplifier sensitivity
        until its output voltage is within the configured lower and upper
        limits. If the amplifier reaches its gain limit, return without
        further adjustment. On return, the controller holds a measurement taken
        at the final gain.
        """
        current_amp = self._current_amp_ref()
        controller = self.controller_ref()
        upper_limit, lower_limit = await asyncio.gather(
            current_amp.upperlimit.get_value(),
            current_amp.lowerlimit.get_value(),
        )
        max_attempts = len(current_amp.sorted_gain_values)
        for _ in range(max_attempts):
            # Acquire a fresh measurement at the current gain.
            await controller.trigger()

            voltage = abs(await self._voltage_ref().get_value())

            if lower_limit <= voltage <= upper_limit:
                self.log.debug("Don't need to adjust gain")
                break

            if voltage > upper_limit:
                direction = "decrease"
                self.log.debug(
                    f"Voltage {voltage} is above limit {upper_limit}. "
                    "Decreasing gain..."
                )
                changed = await current_amp.decrease_gain()
            else:
                direction = "increase"
                self.log.debug(
                    f"Voltage {voltage} is below limit {lower_limit}. "
                    "Increasing gain..."
                )
                changed = await current_amp.increase_gain()

            if not changed:
                self.log.warning(
                    f"Couldn't {direction} gain further. "
                    "Input current might be out of range."
                )
                break
        else:
            self.log.warning(
                f"Reached maximum gain optimisation attempts of {max_attempts}."
            )
            # The gain was changed on the final attempt, so take a fresh
            # measurement at the final gain.
            await controller.trigger()

        LOGGER.debug("Finished optimising gain.")

    @AsyncStatus.wrap
    async def stage(self) -> None:
        """Stage the controller, then this device."""
        await self.controller_ref().stage()
        await super().stage()

    @AsyncStatus.wrap
    async def set(self, value: float) -> None:
        """Set the integration time on the controller."""
        await self.controller_ref().set(value)

    @AsyncStatus.wrap
    async def trigger(self) -> None:
        """Trigger a detector acquisition.

        If automatic gain adjustment is enabled, optimise the amplifier gain;
        the final measurement taken during optimisation is used as the
        acquisition. Otherwise, trigger the controller directly using the current
        amplifier gain.
        """
        if await self.auto_mode.get_value():
            LOGGER.info(f"{self.name}-Attempting auto-gain")
            await self.auto_gain()
            LOGGER.info(
                f"{self.name} new gain = {await self._current_amp_ref().gain.get_value()}."
            )
        else:
            await self.controller_ref().trigger()

    @AsyncStatus.wrap
    async def unstage(self) -> None:
        """Unstage this device, then the controller."""
        await super().unstage()
        await self.controller_ref().unstage()
