import asyncio
from typing import Generic, TypeVar

from bluesky.protocols import Movable, Triggerable
from ophyd_async.core import (
    DEFAULT_TIMEOUT,
    AsyncStatus,
    Device,
    Reference,
    StandardReadable,
    StandardReadableFormat,
    StrictEnum,
    default_mock_class,
    derived_signal_r,
    soft_signal_r_and_setter,
    wait_for_value,
)
from ophyd_async.epics.core import epics_signal_r, epics_signal_rw

from dodal.devices.util.mock_behaviour import reset_signal_on_update_mock_factory

ModeT = TypeVar("ModeT", bound=StrictEnum)


@default_mock_class(reset_signal_on_update_mock_factory("start_count", True, False))
class ScalerCardController(
    StandardReadable, Triggerable, Movable[float], Generic[ModeT]
):
    """Control a scaler card: its integration time, count mode and starting counts.

    There should be one controller per physical card, shared by all of the card's
    :class:`ScalerCardChannels` groups (see the module docstring). It reads only its
    configuration, never channel data, so plans should use the channels groups instead.

    Because it is shared:

    - A trigger while a count is in progress waits for that count rather than
      starting another, so channels groups triggered in the same step share one count.
      A count is complete when the start-count signal returns to ``False``.
    - Staging is counted: the stage mode is set by the first stage and the unstage
      mode by the last unstage, e.g. to only acquire triggered counts while staged.

    The count mode options depend on the card model, so the mode enum is given by the
    subclass.
    """

    def __init__(
        self,
        prefix: str,
        start_count_suffix: str,
        count_suffix: str,
        mode_suffix: str,
        mode_type: type[ModeT],
        stage_mode: ModeT | None = None,
        unstage_mode: ModeT | None = None,
        name: str = "",
    ):
        """Configure the scaler card controller.

        Args:
            prefix: PV prefix of the scaler card.
            start_count_suffix: PV suffix to start a count.
            count_suffix: PV suffix of the integration time.
            mode_suffix: PV suffix of the count mode.
            mode_type: Enum of the count mode options for this card model.
            stage_mode: Count mode to set on stage. If None, the mode is not changed.
            unstage_mode: Count mode to set on unstage. If None, the mode is not
                changed.
            name: Name of the device.
        """
        # Keep hold of prefix so that it can reused easily when setting up channels.
        self.prefix = prefix
        self._stage_mode = stage_mode
        self._unstage_mode = unstage_mode
        self._stage_count = 0
        self._count_task: asyncio.Task[None] | None = None
        with self.add_children_as_readables(StandardReadableFormat.CONFIG_SIGNAL):
            self.integration_time = epics_signal_rw(float, prefix + count_suffix)
            self.mode = epics_signal_rw(mode_type, prefix + mode_suffix)

        self.start_count = epics_signal_rw(bool, prefix + start_count_suffix)
        super().__init__(name)

    @AsyncStatus.wrap
    async def stage(self) -> None:
        """On the first stage, set the configured stage mode, if any, and stage the
        readables. Later stages (e.g. by other groups sharing this controller) only
        increase the stage count.
        """
        self._stage_count += 1
        if self._stage_count > 1:
            return
        if self._stage_mode is not None:
            await self.mode.set(self._stage_mode)
        await super().stage()

    @AsyncStatus.wrap
    async def unstage(self) -> None:
        """On the last unstage, unstage the readables and set the configured unstage
        mode, if any. Earlier unstages only decrease the stage count.
        """
        self._stage_count = max(self._stage_count - 1, 0)
        if self._stage_count > 0:
            return
        await super().unstage()
        if self._unstage_mode is not None:
            await self.mode.set(self._unstage_mode)

    @AsyncStatus.wrap
    async def set(self, value: float):
        """Set the scaler integration time."""
        await self.integration_time.set(value)

    @AsyncStatus.wrap
    async def trigger(self):
        """Start a scaler count and wait for it to complete.

        If a count is already in progress, wait for it instead of starting another, so
        every group triggered in the same step reads the same count.
        """
        # Groups of this card triggered in the same step share one count. Later
        # callers still wait, so their status only completes once the data is ready.
        if self._count_task is None or self._count_task.done():
            self._count_task = asyncio.ensure_future(self._count())
        # Shield so cancelling one caller doesn't cancel the count others wait on.
        await asyncio.shield(self._count_task)

    async def _count(self) -> None:
        await self.start_count.set(True)
        timeout = await self.integration_time.get_value() + DEFAULT_TIMEOUT
        await wait_for_value(self.start_count, False, timeout)


class CountMode(StrictEnum):
    """Count mode options of a Struck scaler card ("Count Mode" on the screen)."""

    AUTO = "AutoCount"
    ONE_SHOT = "OneShot"


class Struck32ChannelScalerCardController(ScalerCardController[CountMode]):
    """Controller for a Struck 32 channel scaler card (SIS3820), using the EPICS scaler
    record.

    There should be one instance per physical card. It owns the card level controls
    (integration time, delay time, starting a count and count mode). Its channels are
    read through :class:`ScalerCardChannels` groups (see the module docstring), e.g.
    of :class:`StruckScalerChannel` for channels fed by current amplifiers.

    Attributes:
        prefix (str): PV prefix of the card, used to build channel PVs.
        mode (SignalRW[CountMode]): Counting card setting.
        integration_time (SignalRW[float]): Count time.
        delay_time (SignalRW[float]): Delay before counting starts.
        start_count (SignalRW[bool]): Start a count, returns to False when done.
    """

    def __init__(
        self,
        prefix: str,
        stage_mode: CountMode | None = None,
        unstage_mode: CountMode | None = None,
        name: str = "",
    ):
        """Configure the Struck scaler card controller.

        Args:
            prefix: PV prefix of the scaler card.
            stage_mode: Count mode to set on stage. If None, the mode is not changed.
            unstage_mode: Count mode to set on unstage. If None, the mode is not
                changed.
            name: Name of the device.
        """
        with self.add_children_as_readables(StandardReadableFormat.CONFIG_SIGNAL):
            self.delay_time = epics_signal_rw(float, prefix + ".DLY")

        super().__init__(
            prefix=prefix,
            start_count_suffix=".CNT",
            count_suffix=".TP",
            mode_suffix=":AutoCount",
            mode_type=CountMode,
            stage_mode=stage_mode,
            unstage_mode=unstage_mode,
            name=name,
        )


COUNT_PER_VOLTAGE = 100000


def _count_per_sec(count: float, integration_time: float) -> float:
    return count / integration_time


def _voltage_per_sec(count_per_sec: float, count_per_volt: float) -> float:
    return count_per_sec / count_per_volt


class StruckScalerChannel(StandardReadable):
    """A single channel of a :class:`Struck32ChannelScalerCardController` card.

    Counting is controlled by the card, so every channel on a card shares the same
    integration time and count. Channels are normally grouped in a custom device and
    given to a :class:`ScalerCardChannels` with the controller. A channel fed by a
    current amplifier can be read as a current by giving its ``voltage`` to a
    :class:`CurrentAmpChannel`, used as a channel of a :class:`CurrentAmpScalerCard`
    with the same controller.

    Attributes:
        count (SignalR[float]): Scaler channel output.
        count_per_sec (SignalR[float]): Derived signal from the count and the
            controller integration_time.
        count_per_volt (SignalR[float]): Conversion factor between counter output and
            voltage.
        voltage (SignalR[float]): The calculated voltage output from the count and
            count_per_volt.
    """

    def __init__(
        self,
        controller: Struck32ChannelScalerCardController,
        suffix: str,
        count_per_volt: float = COUNT_PER_VOLTAGE,
        name: str = "",
    ):
        with self.add_children_as_readables(StandardReadableFormat.HINTED_SIGNAL):
            self.count = epics_signal_r(float, controller.prefix + suffix)

        self.count_per_volt, _ = soft_signal_r_and_setter(
            float, initial_value=count_per_volt
        )
        self.count_per_sec = derived_signal_r(
            _count_per_sec,
            count=self.count,
            integration_time=controller.integration_time,
        )
        self.voltage = derived_signal_r(
            _voltage_per_sec,
            count_per_sec=self.count_per_sec,
            count_per_volt=self.count_per_volt,
        )
        super().__init__(name=name)


class ScanMode(StrictEnum):
    """Scan mode options of a Hytec 8512 scaler card ("SCAN MODE" on the screen)."""

    FAST = "Fast"
    NORMAL = "Normal"


class Hytec8512ScalerCardController(ScalerCardController[ScanMode]):
    """Controller for a Hytec 8512 scaler card.

    Unlike the Struck card, it does not use the EPICS scaler record field names and
    has no delay time.

    Attributes:
        mode (SignalRW[ScanMode]): Scan mode of the card.
        integration_time (SignalRW[float]): Count time.
        start_count (SignalRW[bool]): Start a count, returns to False when done.
    """

    def __init__(
        self,
        prefix: str,
        stage_mode: ScanMode | None = None,
        unstage_mode: ScanMode | None = None,
        name: str = "",
    ):
        """Configure the Hytec 8512 scaler card controller.

        Args:
            prefix: PV prefix of the scaler card.
            stage_mode: Scan mode to set on stage. If None, the mode is not changed.
            unstage_mode: Scan mode to set on unstage. If None, the mode is not
                changed.
            name: Name of the device.
        """
        super().__init__(
            prefix=prefix,
            start_count_suffix="STARTCOUNT",
            count_suffix="PRESET",
            mode_suffix="MODE",
            mode_type=ScanMode,
            stage_mode=stage_mode,
            unstage_mode=unstage_mode,
            name=name,
        )


DeviceT = TypeVar("DeviceT", bound=Device)


class ScalerCardChannels(
    StandardReadable, Triggerable, Movable[float], Generic[DeviceT]
):
    """A group of a scaler card's channels, used as a detector in plans.

    A card can have several groups sharing its :class:`ScalerCardController`, so
    plans include only the channels they need (see the module docstring). Groups of
    the same card can be combined in a plan, and each channel should be in only one
    group.

    The group reads its channels, with the card's integration time as configuration.
    :meth:`set` sets the card's integration time, so it applies to all of the card's
    groups. :meth:`trigger`, :meth:`stage` and :meth:`unstage` are passed to the
    controller.

    The channels can be a DeviceMap/DeviceVector of signals, or a custom device (e.g.
    one exposing named channels as attributes).
    """

    def __init__(
        self, channels: DeviceT, controller: ScalerCardController, name: str = ""
    ):
        with self.add_children_as_readables():
            self.channel = channels

        self.add_readables(
            [controller.integration_time], StandardReadableFormat.CONFIG_SIGNAL
        )
        self.controller_ref = Reference(controller)
        super().__init__(name)

    @AsyncStatus.wrap
    async def set(self, value: float):
        """Set the scaler integration time on the controller."""
        await self.controller_ref().set(value)

    @AsyncStatus.wrap
    async def trigger(self):
        """Start a scaler count on the controller and wait for it to complete."""
        await self.controller_ref().trigger()

    @AsyncStatus.wrap
    async def stage(self) -> None:
        """Stage the controller, then this device."""
        await self.controller_ref().stage()
        await super().stage()

    @AsyncStatus.wrap
    async def unstage(self) -> None:
        """Unstage this device, then the controller."""
        await super().unstage()
        await self.controller_ref().unstage()
