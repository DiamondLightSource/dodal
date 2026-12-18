from asyncio import gather

from bluesky.protocols import Movable, Reading
from event_model import DataKey
from ophyd_async.core import (
    AsyncStatus,
    SignalDatatypeT,
    SignalRW,
    StandardReadable,
    StandardReadableFormat,
    StrictEnum,
    derived_signal_rw,
    soft_signal_rw,
)

from .lakeshore_io import (
    LakeshoreBaseIO,
)


class Heater336Settings(StrictEnum):
    OFF = "Off"
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class Lakeshore(LakeshoreBaseIO, StandardReadable, Movable[float]):
    """Device for controlling and reading from a Lakeshore temperature controller.
    It supports multiple channels and PID control.

    Attributes:
        temperature (LakeshoreBaseIO): Temperature IO interface.
        PID (PIDBaseIO): PID IO interface.
        control_channel (derived_signal_rw): Signal for selecting the control channel,
            optional readback as hinted signal (default readback channel is the same
            as control channel).
        temperature_high_limit (soft_signal_rw): Signal to store the soft high
            temperature limit.
        temperature_low_limit (soft_signal_rw): Signal to store the soft low
            temperature limit.

    Args:
        prefix (str): The EPICS prefix for the device.
        no_channels (int): Number of temperature channels.
        heater_setting (type[SignalDatatypeT]): Enum type for heater settings.
        control_channel (int, optional): The initial control channel (default is 1).
        single_control_channel (bool, optional): Whether to use a single control
            channel (default is False).
        name (str, optional): Name of the device.
    """

    def __init__(
        self,
        prefix: str,
        num_readback_channel: int,
        heater_setting: type[SignalDatatypeT],
        control_channel: int = 1,
        single_control_channel: bool = False,
        name: str = "",
    ):
        self._control_channel = soft_signal_rw(int, initial_value=control_channel)
        self.temperature_high_limit = soft_signal_rw(float, initial_value=400)
        self.temperature_low_limit = soft_signal_rw(float, initial_value=0)

        self.control_channel = derived_signal_rw(
            raw_to_derived=self._get_control_channel,
            set_derived=self._set_control_channel,
            current_channel=self._control_channel,
        )
        super().__init__(
            prefix=prefix,
            num_readback_channel=num_readback_channel,
            heater_setting=heater_setting,
            name=name,
            single_control_channel=single_control_channel,
        )

        for signal in [
            setpoint.user_setpoint for setpoint in self.control_channels.values()
        ]:
            self.set_readable_format(signal, StandardReadableFormat.CHILD)

        for signal in self.readback.values():
            self.set_readable_format(
                signal, format=StandardReadableFormat.HINTED_SIGNAL
            )

        self.set_readable_format(
            self._control_channel, StandardReadableFormat.CONFIG_SIGNAL
        )
        self._set_config_channel(control_channel)
        # user_setpoint is already a CHILD for read(), so the active channel's
        # one is added to the configuration through the hooks instead
        # See https://github.com/DiamondLightSource/dodal/issues/2333 for discussion on
        # why the user_setpoint is different
        self._describe_configuration_funcs += (self.__on_describe_configuration,)
        self._read_configuration_funcs += (self.__on_read_configuration,)

    def _set_config_channel(self, control_channel: int) -> None:
        """Make only the given channel's PID and heater signals configuration."""
        for channel, signals in self.control_channels.items():
            format = (
                StandardReadableFormat.CONFIG_SIGNAL
                if channel == control_channel
                else None
            )
            user_sp_format = (
                StandardReadableFormat.CONFIG_SIGNAL
                if channel == control_channel
                else StandardReadableFormat.CHILD
            )
            for signal in [
                signals.p,
                signals.i,
                signals.d,
                signals.heater_output_range,
            ]:
                self.set_readable_format(signal, format)

            self.set_readable_format(signals.user_setpoint, user_sp_format)

    async def _active_user_setpoint(self) -> SignalRW:
        return self.control_channels[
            await self._control_channel.get_value()
        ].user_setpoint

    async def __on_describe_configuration(self) -> dict[str, DataKey]:
        return await (await self._active_user_setpoint()).describe()

    async def __on_read_configuration(self) -> dict[str, Reading]:
        return await (await self._active_user_setpoint()).read()

    @AsyncStatus.wrap
    async def set(self, value: float) -> None:
        """Set the temperature setpoint for the active control channel."""
        high, low = await gather(
            self.temperature_high_limit.get_value(),
            self.temperature_low_limit.get_value(),
        )
        if high >= value >= low:
            await self.control_channels[
                await self.control_channel.get_value()
            ].user_setpoint.set(value)
        else:
            raise ValueError(
                f"{self.name} requested temperature {value} is outside limits: {low}, {high}"
            )

    def _get_control_channel(self, current_channel: int) -> int:
        return current_channel

    async def _set_control_channel(self, value: int) -> None:
        if value < 1 or value > len(self.control_channels):
            raise ValueError(
                f"Control channel must be between 1 and {len(self.control_channels)}."
            )
        await self._control_channel.set(value)
        self._set_config_channel(value)


class Lakeshore336(Lakeshore):
    """Lakeshore 336 temperature controller. With 4 readback and control channels.
    Heater settings are: Off, Low, Medium, High.

    Args:
        prefix (str): The EPICS prefix for the device.
        control_channel (int, optional): The initial control channel (default is 1).
    """

    def __init__(
        self,
        prefix: str,
        control_channel: int = 1,
        name: str = "",
    ):
        super().__init__(
            prefix=prefix,
            num_readback_channel=4,
            heater_setting=Heater336Settings,
            control_channel=control_channel,
            single_control_channel=False,
            name=name,
        )


class Lakeshore340(Lakeshore):
    """Lakeshore 340 temperature controller. With 4 readback channels and a single
    control channel.
    Heater settings are in power from 0 to 5. 0 is 0 watt, 5 is 50 watt.

    Args:
        prefix (str): The EPICS prefix for the device.
        control_channel (int, optional): The initial control channel (default is 1).
    """

    def __init__(
        self,
        prefix: str,
        control_channel: int = 1,
        name: str = "",
    ):
        super().__init__(
            prefix=prefix,
            num_readback_channel=4,
            heater_setting=float,
            control_channel=control_channel,
            single_control_channel=True,
            name=name,
        )
