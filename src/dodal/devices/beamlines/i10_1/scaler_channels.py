from ophyd_async.core import StandardReadable

from dodal.devices.current_amplifiers import CurrentAmp, CurrentAmpChannel
from dodal.devices.scaler_card import (
    Struck32ChannelScalerCardController,
    StruckScalerChannel,
)


class ElectromagnetScalerChannels(StandardReadable):
    """Channels of the i10-1 electromagnet scaler card.

    The monitor, TEY and FY channels are fed by current amplifiers and read as
    currents; FY2 is read as counts. To be used as the channels of a
    :class:`dodal.devices.current_amplifiers.CurrentAmpScalerCard` with the same controller.
    """

    def __init__(
        self,
        controller: Struck32ChannelScalerCardController,
        mon_amp: CurrentAmp,
        tey_amp: CurrentAmp,
        fy_amp: CurrentAmp,
        upperlimit: float,
        lowerlimit: float,
        name: str = "",
    ) -> None:
        self.mon_counter = StruckScalerChannel(controller, suffix=".S17")
        self.tey_counter = StruckScalerChannel(controller, suffix=".S18")
        self.fy_counter = StruckScalerChannel(controller, suffix=".S19")
        with self.add_children_as_readables():
            self.mon = CurrentAmpChannel(
                mon_amp,
                self.mon_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
            self.tey = CurrentAmpChannel(
                tey_amp,
                self.tey_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
            self.fy = CurrentAmpChannel(
                fy_amp,
                self.fy_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
            self.fy2 = StruckScalerChannel(controller, suffix=".S20")
        super().__init__(name)


class HfmScalerChannels(StandardReadable):
    """Channels of the i10-1 high field magnet scaler card.

    The TEY, FY and FY2 channels are fed by current amplifiers and read as currents;
    the monitor channel is read as counts. To be used as the channels of a
    :class:`dodal.devices.current_amplifiers.CurrentAmpScalerCard` with the same controller.
    """

    def __init__(
        self,
        controller: Struck32ChannelScalerCardController,
        tey_amp: CurrentAmp,
        fy_amp: CurrentAmp,
        fy2_amp: CurrentAmp,
        upperlimit: float,
        lowerlimit: float,
        name: str = "",
    ) -> None:
        self.tey_counter = StruckScalerChannel(controller, suffix=".S18")
        self.fy_counter = StruckScalerChannel(controller, suffix=".S19")
        self.fy2_counter = StruckScalerChannel(controller, suffix=".S20")
        with self.add_children_as_readables():
            self.mon = StruckScalerChannel(controller, suffix=".S17")
            self.tey = CurrentAmpChannel(
                tey_amp,
                self.tey_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
            self.fy = CurrentAmpChannel(
                fy_amp,
                self.fy_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
            self.fy2 = CurrentAmpChannel(
                fy2_amp,
                self.fy2_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
        super().__init__(name)
