from dodal.beamlines.i10_shared import devices as i10_shared_devices
from dodal.common.beamlines.beamline_utils import set_beamline as set_utils_beamline
from dodal.device_manager import DeviceManager
from dodal.devices.beamlines.i10 import I10JDiagnostic, I10JSlits
from dodal.devices.beamlines.i10_1 import (
    ElectromagnetMagnetField,
    ElectromagnetScalerChannels,
    ElectromagnetStage,
    HfmScalerChannels,
    HighFieldMagnet,
    HighFieldMagnetTemperatureController,
)
from dodal.devices.common_mirror import XYZPiezoCollimatingMirror
from dodal.devices.current_amplifiers import SR570, CurrentAmpScalerCard, FemtoDDPCA
from dodal.devices.motors import XYPitchStage
from dodal.devices.scaler_card import CountMode, Struck32ChannelScalerCardController
from dodal.devices.temperature_controller.lakeshore.lakeshore import Lakeshore336
from dodal.log import set_beamline as set_log_beamline
from dodal.utils import BeamlinePrefix, get_beamline_name

BL = get_beamline_name("i10-1")
set_log_beamline(BL)
set_utils_beamline(BL)
PREFIX = BeamlinePrefix("i10", "J")
devices = DeviceManager()
devices.include(i10_shared_devices)

"""I10J Beamline Devices"""


@devices.factory()
def mirror6_sr570() -> SR570:
    return SR570(prefix=f"{PREFIX.beamline_prefix}-DI-IAMP-07:")


@devices.factory()
def slits() -> I10JSlits:
    return I10JSlits(prefix=f"{PREFIX.beamline_prefix}-AL-SLITS-")


@devices.factory()
def diagnostic() -> I10JDiagnostic:
    return I10JDiagnostic(
        prefix=f"{PREFIX.beamline_prefix}-DI-",
    )


@devices.factory()
def focusing_mirror() -> XYZPiezoCollimatingMirror:
    return XYZPiezoCollimatingMirror(prefix=f"{PREFIX.beamline_prefix}-OP-FOCA-01:")


"""I10J Electromagnet Devices"""


@devices.factory()
def em_field() -> ElectromagnetMagnetField:
    return ElectromagnetMagnetField(
        prefix=f"{PREFIX.beamline_prefix}-EA-MAGC-01:",
    )


@devices.factory()
def em_stage() -> ElectromagnetStage:
    return ElectromagnetStage(
        prefix=f"{PREFIX.beamline_prefix}-MO-CRYO-01:",
    )


"""I10J Electromagnet Measurement Devices"""


@devices.factory()
def em_scaler_ctrl() -> Struck32ChannelScalerCardController:
    return Struck32ChannelScalerCardController(
        prefix=f"{PREFIX.beamline_prefix}-EA-SCLR-02:SCALERJ3",
        stage_mode=CountMode.ONE_SHOT,
        unstage_mode=CountMode.AUTO,
    )


@devices.factory()
def em_scaler_channels(
    em_scaler_ctrl: Struck32ChannelScalerCardController,
    mirror6_sr570: SR570,
    em_sr570_tey: SR570,
    em_sr570_fy: SR570,
) -> ElectromagnetScalerChannels:
    return ElectromagnetScalerChannels(
        em_scaler_ctrl,
        mon_amp=mirror6_sr570,
        tey_amp=em_sr570_tey,
        fy_amp=em_sr570_fy,
        upperlimit=4.8,
        lowerlimit=0.4,
    )


@devices.factory()
def em_sr570_scaler(
    em_scaler_ctrl: Struck32ChannelScalerCardController,
    em_scaler_channels: ElectromagnetScalerChannels,
) -> CurrentAmpScalerCard[ElectromagnetScalerChannels]:
    return CurrentAmpScalerCard(
        channels=em_scaler_channels,
        controller=em_scaler_ctrl,
        auto_gain_channels=[
            em_scaler_channels.mon,
            em_scaler_channels.tey,
            em_scaler_channels.fy,
        ],
    )


@devices.factory()
def em_sr570_tey() -> SR570:
    return SR570(
        prefix=f"{PREFIX.beamline_prefix}-DI-IAMP-08:",
    )


@devices.factory()
def em_sr570_fy() -> SR570:
    return SR570(
        prefix=f"{PREFIX.beamline_prefix}-DI-IAMP-09:",
    )


@devices.factory()
def em_temp_ctrl() -> Lakeshore336:
    return Lakeshore336(
        prefix=f"{PREFIX.beamline_prefix}-EA-TCTRL-41:",
    )


"""I10J HighField Magnet Measurement Devices"""


"""Current Amplifiers."""


@devices.factory()
def hfm_femto1() -> FemtoDDPCA:
    return FemtoDDPCA(prefix=f"{PREFIX.beamline_prefix}-EA-IAMP-01:", suffix="GAIN")


@devices.factory()
def hfm_femto2() -> FemtoDDPCA:
    return FemtoDDPCA(prefix=f"{PREFIX.beamline_prefix}-EA-IAMP-02:", suffix="GAIN")


@devices.factory()
def hfm_femto3() -> FemtoDDPCA:
    return FemtoDDPCA(prefix=f"{PREFIX.beamline_prefix}-EA-IAMP-03:", suffix="GAIN")


@devices.factory()
def hfm_sr570_tey() -> SR570:
    return SR570(
        prefix=f"{PREFIX.beamline_prefix}-EA-IAMP-04:",
    )


@devices.factory()
def hfm_sr570_diode1() -> SR570:
    return SR570(
        prefix=f"{PREFIX.beamline_prefix}-EA-IAMP-05:",
    )


@devices.factory()
def hfm_sr570_diode2() -> SR570:
    return SR570(
        prefix=f"{PREFIX.beamline_prefix}-EA-IAMP-06:",
    )


# Scaler Cards
@devices.factory()
def hfm_scaler_ctrl() -> Struck32ChannelScalerCardController:
    return Struck32ChannelScalerCardController(
        prefix=f"{PREFIX.beamline_prefix}-EA-SCLR-01:SCALERJ2",
        stage_mode=CountMode.ONE_SHOT,
        unstage_mode=CountMode.AUTO,
    )


@devices.factory()
def hfm_scaler_channels(
    hfm_scaler_ctrl: Struck32ChannelScalerCardController,
    hfm_sr570_tey: SR570,
    hfm_sr570_diode_1: SR570,
    hfm_sr570_diode_2: SR570,
) -> HfmScalerChannels:
    return HfmScalerChannels(
        hfm_scaler_ctrl,
        tey_amp=hfm_sr570_tey,
        fy_amp=hfm_sr570_diode_1,
        fy2_amp=hfm_sr570_diode_2,
        upperlimit=4.8,
        lowerlimit=0.4,
    )


@devices.factory()
def hfm_sr570_scaler(
    hfm_scaler_ctrl: Struck32ChannelScalerCardController,
    hfm_scaler_channels: HfmScalerChannels,
) -> CurrentAmpScalerCard[HfmScalerChannels]:
    return CurrentAmpScalerCard(
        channels=hfm_scaler_channels,
        controller=hfm_scaler_ctrl,
        auto_gain_channels=[
            hfm_scaler_channels.tey,
            hfm_scaler_channels.fy,
            hfm_scaler_channels.fy2,
        ],
    )


"""I10J Hight Field Magnet Devices"""


@devices.factory()
def high_field_magnet_stage() -> XYPitchStage:
    return XYPitchStage(
        prefix=f"{PREFIX.beamline_prefix}-EA-MAG-01:",
        x_infix="X",
        y_infix="INSERT:Y",
        pitch_infix="INSERT:ROTY",
    )


@devices.factory()
def high_field_magnet() -> HighFieldMagnet:
    return HighFieldMagnet(
        prefix=f"{PREFIX.beamline_prefix}-EA-SMC-01:",
    )


@devices.factory()
def hfm_temp() -> HighFieldMagnetTemperatureController:
    return HighFieldMagnetTemperatureController(
        prefix=f"{PREFIX.beamline_prefix}-EA-TCTRL-01:",
        sensor_map={"magnet_top": "", "magnet_bottom": "2", "bath_pressure": "3"},
    )


@devices.factory()
def hfm_vti() -> HighFieldMagnetTemperatureController:
    return HighFieldMagnetTemperatureController(
        prefix=f"{PREFIX.beamline_prefix}-EA-TCTRL-02:",
        sensor_map={"vti": "", "pot_1k": "3"},
    )


@devices.factory()
def hfm_he3() -> HighFieldMagnetTemperatureController:
    return HighFieldMagnetTemperatureController(
        prefix=f"{PREFIX.beamline_prefix}-EA-TCTRL-03:",
        sensor_map={"sorb": "", "he3_low": "2", "he3_high": "3"},
    )
