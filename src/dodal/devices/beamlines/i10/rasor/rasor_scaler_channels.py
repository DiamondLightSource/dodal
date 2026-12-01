from ophyd_async.core import StandardReadable

from dodal.devices.current_amplifiers import CurrentAmp, CurrentAmpChannel
from dodal.devices.scaler_card import (
    Struck32ChannelScalerCardController,
    StruckScalerChannel,
)


class RasorScalerChannels(StandardReadable):
    """Channels of the RASOR scaler card.

    The detector, fluorescence and drain channels are fed by current amplifiers and
    read as currents; the monitor channel is read as counts. To be used as the
    channels of a :class:`dodal.devices.current_amplifiers.CurrentAmpScalerCard` with the
    same controller.
    """

    def __init__(
        self,
        controller: Struck32ChannelScalerCardController,
        det_amp: CurrentAmp,
        fluo_amp: CurrentAmp,
        drain_amp: CurrentAmp,
        upperlimit: float,
        lowerlimit: float,
        name: str = "",
    ) -> None:
        self.det_counter = StruckScalerChannel(controller, suffix=".S18")
        self.fluo_counter = StruckScalerChannel(controller, suffix=".S19")
        self.drain_counter = StruckScalerChannel(controller, suffix=".S20")
        with self.add_children_as_readables():
            self.mon = StruckScalerChannel(controller, suffix=".S17")
            self.det = CurrentAmpChannel(
                det_amp,
                self.det_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
            self.fluo = CurrentAmpChannel(
                fluo_amp,
                self.fluo_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
            self.drain = CurrentAmpChannel(
                drain_amp,
                self.drain_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
        super().__init__(name)
