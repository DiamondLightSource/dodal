from pathlib import Path

from daq_config_server.client import ConfigClient

from dodal.beamlines.i10_shared import LOOK_UPTABLE_DIR
from dodal.beamlines.i10_shared import devices as i10_shared_devices
from dodal.common.beamlines.beamline_utils import set_beamline as set_utils_beamline
from dodal.device_manager import DeviceManager
from dodal.devices.beamlines.i10 import (
    I10Diagnostic,
    I10Diagnostic5ADet,
    I10Slits,
    I10SlitsDrainCurrent,
)
from dodal.devices.beamlines.i10.diagnostics import I10Diagnostic, I10Diagnostic5ADet
from dodal.devices.beamlines.i10.rasor.halbach import (
    HalbachLookupTable,
    HalbachMagnetArrayController,
)
from dodal.devices.beamlines.i10.rasor.rasor_current_amp import RasorFemto, RasorSR570
from dodal.devices.beamlines.i10.rasor.rasor_motors import (
    DetSlits,
    Diffractometer,
    PaStage,
)
from dodal.devices.beamlines.i10.rasor.rasor_scaler_channels import RasorScalerChannels
from dodal.devices.common_mirror import XYZPiezoCollimatingMirror
from dodal.devices.current_amplifiers import CurrentAmpDet
from dodal.devices.motors import XYStage, XYZStage
from dodal.devices.scaler_card import (
    CountMode,
    ScalerCardChannels,
    Struck32ChannelScalerCardController,
)
from dodal.devices.temperature_controller import (
    Lakeshore340,
)
from dodal.log import set_beamline as set_log_beamline
from dodal.utils import BeamlinePrefix, get_beamline_name

BL = get_beamline_name("i10")
set_log_beamline(BL)
set_utils_beamline(BL)
PREFIX = BeamlinePrefix(BL)
devices = DeviceManager()
devices.include(i10_shared_devices)
"""Mirrors"""


@devices.factory()
def focusing_mirror() -> XYZPiezoCollimatingMirror:
    return XYZPiezoCollimatingMirror(prefix=f"{PREFIX.beamline_prefix}-OP-FOCS-01:")


"""Optic slits"""


@devices.factory()
def slits() -> I10Slits:
    return I10Slits(prefix=f"{PREFIX.beamline_prefix}-AL-SLITS-")


@devices.factory()
def slits_current() -> I10SlitsDrainCurrent:
    return I10SlitsDrainCurrent(prefix=f"{PREFIX.beamline_prefix}-")


"""Diagnostics"""


@devices.factory()
def diagnostics() -> I10Diagnostic:
    return I10Diagnostic(
        prefix=f"{PREFIX.beamline_prefix}-DI-",
    )


@devices.factory()
def d5a_det() -> I10Diagnostic5ADet:
    return I10Diagnostic5ADet(prefix=f"{PREFIX.beamline_prefix}-DI-")


"""Rasor devices"""


@devices.factory()
def pin_hole() -> XYStage:
    return XYStage(prefix="ME01D-EA-PINH-01:")


@devices.factory()
def det_slits() -> DetSlits:
    return DetSlits(prefix="ME01D-MO-APTR-0")


@devices.factory()
def diffractometer() -> Diffractometer:
    return Diffractometer(prefix="ME01D-MO-DIFF-01:")


HALBACH_LUT_PATH: Path | str = Path(LOOK_UPTABLE_DIR, "halbach_lut.csv")


@devices.factory()
def halbach(config_client: ConfigClient) -> HalbachMagnetArrayController:
    return HalbachMagnetArrayController(
        prefix="ME01D-EA-RHMA-01:",
        lut=HalbachLookupTable.from_config_server(
            config_client=config_client,
            lut_path=HALBACH_LUT_PATH,
        ),
    )


@devices.factory()
def pa_stage() -> PaStage:
    return PaStage(prefix="ME01D-MO-POLAN-01:")


@devices.factory()
def sample_stage() -> XYZStage:
    return XYZStage(prefix="ME01D-MO-CRYO-01:")


@devices.factory()
def rasor_temperature_controller() -> Lakeshore340:
    return Lakeshore340(
        prefix="ME01D-EA-TCTRL-01:",
    )


@devices.factory()
def rasor_femto() -> RasorFemto:
    return RasorFemto(
        prefix="ME01D-EA-IAMP",
    )


@devices.factory()
def rasor_scaler_controller() -> Struck32ChannelScalerCardController:
    return Struck32ChannelScalerCardController(
        prefix="ME01D-EA-SCLR-01:SCALER1",
        stage_mode=CountMode.ONE_SHOT,
        unstage_mode=CountMode.AUTO,
    )


@devices.factory()
def rasor_det_scalers(
    rasor_scaler_controller: Struck32ChannelScalerCardController,
) -> ScalerCardChannels[RasorScalerChannels]:
    return ScalerCardChannels(
        channels=RasorScalerChannels(rasor_scaler_controller),
        controller=rasor_scaler_controller,
    )


@devices.factory()
def rasor_sr570() -> RasorSR570:
    return RasorSR570(
        prefix="ME01D-EA-IAMP",
    )


@devices.factory()
def rasor_sr570_pa_scaler_det(
    rasor_sr570: RasorSR570,
    rasor_det_scalers: ScalerCardChannels[RasorScalerChannels],
    rasor_scaler_controller: Struck32ChannelScalerCardController,
) -> CurrentAmpDet:
    return CurrentAmpDet(
        current_amp=rasor_sr570.ca1,
        voltage=rasor_det_scalers.channel.det.voltage,
        controller=rasor_scaler_controller,
    )


@devices.factory()
def rasor_femto_pa_scaler_det(
    rasor_femto: RasorFemto,
    rasor_det_scalers: ScalerCardChannels[RasorScalerChannels],
    rasor_scaler_controller: Struck32ChannelScalerCardController,
) -> CurrentAmpDet:
    return CurrentAmpDet(
        current_amp=rasor_femto.ca1,
        voltage=rasor_det_scalers.channel.det.voltage,
        controller=rasor_scaler_controller,
    )


@devices.factory()
def rasor_sr570_fluo_scaler_det(
    rasor_sr570: RasorSR570,
    rasor_det_scalers: ScalerCardChannels[RasorScalerChannels],
    rasor_scaler_controller: Struck32ChannelScalerCardController,
) -> CurrentAmpDet:
    return CurrentAmpDet(
        current_amp=rasor_sr570.ca2,
        voltage=rasor_det_scalers.channel.fluo.voltage,
        controller=rasor_scaler_controller,
    )


@devices.factory()
def rasor_femto_fluo_scaler_det(
    rasor_femto: RasorFemto,
    rasor_det_scalers: ScalerCardChannels[RasorScalerChannels],
    rasor_scaler_controller: Struck32ChannelScalerCardController,
) -> CurrentAmpDet:
    return CurrentAmpDet(
        current_amp=rasor_femto.ca2,
        voltage=rasor_det_scalers.channel.fluo.voltage,
        controller=rasor_scaler_controller,
    )


@devices.factory()
def rasor_sr570_drain_scaler_det(
    rasor_sr570: RasorSR570,
    rasor_det_scalers: ScalerCardChannels[RasorScalerChannels],
    rasor_scaler_controller: Struck32ChannelScalerCardController,
) -> CurrentAmpDet:
    return CurrentAmpDet(
        current_amp=rasor_sr570.ca3,
        voltage=rasor_det_scalers.channel.drain.voltage,
        controller=rasor_scaler_controller,
    )


@devices.factory()
def rasor_femto_drain_scaler_det(
    rasor_femto: RasorFemto,
    rasor_det_scalers: ScalerCardChannels[RasorScalerChannels],
    rasor_scaler_controller: Struck32ChannelScalerCardController,
) -> CurrentAmpDet:
    return CurrentAmpDet(
        current_amp=rasor_femto.ca3,
        voltage=rasor_det_scalers.channel.drain.voltage,
        controller=rasor_scaler_controller,
    )
