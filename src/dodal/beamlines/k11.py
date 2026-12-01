from functools import cache
from pathlib import Path

from ophyd_async.core import (
    PathProvider,
    SignalR,
    SignalRW,
    StaticPathProvider,
    UUIDFilenameProvider,
)
from ophyd_async.epics.adaravis import AravisDetector
from ophyd_async.epics.adcore import ADWriterFactory, NDStatsIO
from ophyd_async.epics.adpilatus import PilatusDetector
from ophyd_async.epics.core import epics_signal_r, epics_signal_rw
from ophyd_async.epics.motor import Motor

from dodal.common.beamlines.beamline_utils import set_beamline as set_utils_beamline
from dodal.common.beamlines.device_helpers import CAM_SUFFIX, HDF5_SUFFIX
from dodal.device_manager import DeviceManager
from dodal.devices.beamlines.k11 import (
    K11DCM,
    BeamSelector,
    CryoCooler,
    DetectorRobotPosition,
    DiffractionConfiguration,
    FrontEndShutter,
    FrontEndStatus,
    GenericADDetector,
    GTSStage,
    ImagingConfiguration,
    ImagingRail,
    K11KBMirrors,
    K11Mirror,
    MotorWithPositions,
    SmaractStage,
    YPitchRollStage,
)
from dodal.devices.cryostream import OxfordCryoStream
from dodal.devices.hutch_shutter import HutchShutter
from dodal.devices.slits import Slits, SlitsWithIndividualBlades
from dodal.devices.synchrotron import Synchrotron
from dodal.log import set_beamline as set_log_beamline
from dodal.utils import BeamlinePrefix, get_beamline_name

beamline = get_beamline_name("k11")
PREFIX = BeamlinePrefix(beamline)
set_log_beamline(beamline)
set_utils_beamline(beamline)

devices = DeviceManager()


@devices.fixture
@cache
def path_provider() -> PathProvider:
    # TODO: write to the current visit directory under /dls/k11/data once visit
    # handling is available for K11.
    return StaticPathProvider(UUIDFilenameProvider(), Path("/tmp"))


@devices.factory()
def synchrotron() -> Synchrotron:
    return Synchrotron()


# Front end and shutters


@devices.factory()
def fe_shutter() -> FrontEndShutter:
    return FrontEndShutter(f"{PREFIX.frontend_prefix}-CS-BEAM-01:")


@devices.factory()
def fe_status() -> FrontEndStatus:
    return FrontEndStatus(PREFIX.frontend_prefix)


@devices.factory()
def eh_shutter() -> HutchShutter:
    return HutchShutter(bl_prefix=PREFIX.beamline_prefix)


# Optics


@devices.factory()
def s1() -> SlitsWithIndividualBlades:
    return SlitsWithIndividualBlades(
        f"{PREFIX.beamline_prefix}-AL-SLITS-01:",
        x_centre="X:CENTER",
        y_centre="Y:CENTER",
    )


@devices.factory()
def s2() -> SlitsWithIndividualBlades:
    return SlitsWithIndividualBlades(
        f"{PREFIX.beamline_prefix}-MO-SLITS-02:",
        x_gap="XSIZE",
        y_gap="YSIZE",
        x_centre="XCENTRE",
        y_centre="YCENTRE",
        x_minus="DIFX:MINUS",
        x_plus="DIFX:PLUS",
        y_minus="DIFY:MINUS",
        y_plus="DIFY:PLUS",
    )


@devices.factory()
def s3() -> SlitsWithIndividualBlades:
    return SlitsWithIndividualBlades(
        f"{PREFIX.beamline_prefix}-MO-SLITS-03:",
        x_gap="XSIZE",
        y_gap="YSIZE",
        x_centre="XCENTRE",
        y_centre="YCENTRE",
        x_minus="IMGX:MINUS",
        x_plus="IMGX:PLUS",
        y_minus="IMGY:MINUS",
        y_plus="IMGY:PLUS",
    )


@devices.factory()
def s4() -> Slits:
    return Slits(
        f"{PREFIX.beamline_prefix}-AL-SLITS-04:",
        x_gap="XSIZE",
        y_gap="YSIZE",
        x_centre="XCENTRE",
        y_centre="YCENTRE",
    )


@devices.factory()
def m1() -> K11Mirror:
    return K11Mirror(f"{PREFIX.beamline_prefix}-OP-MR-01:", gutter_fins=True)


@devices.factory()
def m2() -> K11Mirror:
    return K11Mirror(f"{PREFIX.beamline_prefix}-OP-MR-02:", bendable=True)


@devices.factory()
def m3() -> K11Mirror:
    return K11Mirror(f"{PREFIX.beamline_prefix}-OP-MR-03:", gutter_fins=True)


@devices.factory()
def m4() -> K11Mirror:
    return K11Mirror(f"{PREFIX.beamline_prefix}-OP-MR-04:", bendable=True)


@devices.factory()
def dcm1() -> K11DCM:
    return K11DCM(f"{PREFIX.beamline_prefix}-OP-DCM-01:")


@devices.factory()
def dcm2() -> K11DCM:
    return K11DCM(f"{PREFIX.beamline_prefix}-OP-DCM-02:")


@devices.factory()
def a2() -> MotorWithPositions:
    return MotorWithPositions(f"{PREFIX.beamline_prefix}-AL-ATTN-02:")


@devices.factory()
def a3() -> MotorWithPositions:
    return MotorWithPositions(f"{PREFIX.beamline_prefix}-AL-ATTN-03:")


@devices.factory()
def kb() -> K11KBMirrors:
    return K11KBMirrors(f"{PREFIX.beamline_prefix}-OP-KBM-01:")


@devices.factory()
def kb_x() -> Motor:
    return Motor(f"{PREFIX.beamline_prefix}-OP-KBM-01:CS:X")


@devices.factory()
def kb_y() -> Motor:
    return Motor(f"{PREFIX.beamline_prefix}-OP-KBM-01:CS:Y")


@devices.factory()
def beam_selector() -> BeamSelector:
    return BeamSelector(
        f"{PREFIX.beamline_prefix}-MO-BSEL-01:",
        imaging_beam_pv=f"{PREFIX.beamline_prefix}-BL-SET-01:IMG:SET:SELECT",
    )


@devices.factory()
def front_stop() -> SignalRW[str]:
    return epics_signal_rw(str, f"{PREFIX.beamline_prefix}-AL-STOP-01:STRIG:CON")


@devices.factory()
def beam_stop() -> SignalRW[str]:
    return epics_signal_rw(str, f"{PREFIX.beamline_prefix}-AL-STOP-02:STRIG:CON")


@devices.factory()
def imaging_configuration() -> ImagingConfiguration:
    return ImagingConfiguration(f"{PREFIX.beamline_prefix}-BL-SET-01:")


@devices.factory()
def diffraction_configuration() -> DiffractionConfiguration:
    return DiffractionConfiguration(f"{PREFIX.beamline_prefix}-BL-SET-02:")


# Sample environment and stages


@devices.factory()
def gts() -> GTSStage:
    return GTSStage(f"{PREFIX.beamline_prefix}-MO-STAGE-02:")


@devices.factory()
def stage3() -> YPitchRollStage:
    return YPitchRollStage(f"{PREFIX.beamline_prefix}-MO-STAGE-03:")


@devices.factory()
def smaract() -> SmaractStage:
    return SmaractStage(f"{PREFIX.beamline_prefix}-MO-STAGE-04:")


@devices.factory()
def base_x() -> Motor:
    return Motor(f"{PREFIX.beamline_prefix}-MO-TABLE-01:X")


@devices.factory()
def test_rig_y() -> Motor:
    return Motor(f"{PREFIX.beamline_prefix}-MO-RIG-01:Y")


@devices.factory()
def tr7000_y() -> Motor:
    return Motor(f"{PREFIX.beamline_prefix}-MO-RIG-02:Y")


@devices.factory()
def tr7000_loadcell() -> SignalR[float]:
    return epics_signal_r(float, f"{PREFIX.beamline_prefix}-EA-ADC-01:M4:CH4:VAL")


@devices.factory()
def cryostream() -> OxfordCryoStream:
    return OxfordCryoStream(f"{PREFIX.beamline_prefix}-EA-CSTRM-01:")


@devices.factory()
def cryo_cooler() -> CryoCooler:
    return CryoCooler(f"{PREFIX.beamline_prefix}-CG-CRYO-01:CC:")


# Detectors


def _generic_camera(prefix: str, path_provider: PathProvider) -> GenericADDetector:
    return GenericADDetector(
        prefix,
        ADWriterFactory.hdf(path_provider=path_provider, writer_suffix=HDF5_SUFFIX),
        driver_suffix=CAM_SUFFIX,
        plugins={"stats": NDStatsIO(f"{prefix}STAT:")},
    )


def _aravis_camera(prefix: str, path_provider: PathProvider) -> AravisDetector:
    return AravisDetector(
        prefix,
        ADWriterFactory.hdf(path_provider=path_provider, writer_suffix=HDF5_SUFFIX),
        driver_suffix=CAM_SUFFIX,
        plugins={"stats": NDStatsIO(f"{prefix}STAT:")},
    )


@devices.factory()
def imaging_rail() -> ImagingRail:
    return ImagingRail(f"{PREFIX.beamline_prefix}-MO-TABLE-02:")


@devices.factory()
def pco(path_provider: PathProvider) -> GenericADDetector:
    return _generic_camera(f"{PREFIX.beamline_prefix}-EA-PCO-01:", path_provider)


@devices.factory()
def pilatus(path_provider: PathProvider) -> PilatusDetector:
    prefix = f"{PREFIX.beamline_prefix}-EA-PILAT-01:"
    return PilatusDetector(
        prefix,
        ADWriterFactory.hdf(path_provider=path_provider, writer_suffix=HDF5_SUFFIX),
        driver_suffix=CAM_SUFFIX,
        plugins={"stats": NDStatsIO(f"{prefix}STAT:")},
    )


@devices.factory()
def robot() -> DetectorRobotPosition:
    return DetectorRobotPosition(f"{PREFIX.beamline_prefix}-MO-ROBOT-01:")


@devices.factory()
def d1(path_provider: PathProvider) -> AravisDetector:
    return _aravis_camera(f"{PREFIX.beamline_prefix}-DI-PHDGN-01:", path_provider)


@devices.factory()
def d1_position() -> SignalRW[str]:
    return epics_signal_rw(str, f"{PREFIX.beamline_prefix}-DI-PHDGN-01:MP1:SELECT")


@devices.factory()
def d2(path_provider: PathProvider) -> AravisDetector:
    return _aravis_camera(f"{PREFIX.beamline_prefix}-DI-PHDGN-02:", path_provider)


@devices.factory()
def d2_position() -> SignalRW[str]:
    return epics_signal_rw(str, f"{PREFIX.beamline_prefix}-DI-PHDGN-02:CON")


@devices.factory()
def d2_gain() -> SignalR[float]:
    return epics_signal_r(float, f"{PREFIX.beamline_prefix}-DI-PHDGN-02:Gain")


@devices.factory()
def d3(path_provider: PathProvider) -> AravisDetector:
    return _aravis_camera(f"{PREFIX.beamline_prefix}-DI-PHDGN-03:", path_provider)


@devices.factory()
def d4(path_provider: PathProvider) -> GenericADDetector:
    # Not an ADAravis camera: its trigger PVs differ from AravisDriverIO
    return _generic_camera(f"{PREFIX.beamline_prefix}-DI-PHDGN-04:", path_provider)


@devices.factory()
def d11(path_provider: PathProvider) -> AravisDetector:
    return _aravis_camera(f"{PREFIX.beamline_prefix}-DI-PHDGN-11:", path_provider)


@devices.factory()
def d13(path_provider: PathProvider) -> GenericADDetector:
    # Not an ADAravis camera: its trigger PVs differ from AravisDriverIO
    return _generic_camera(f"{PREFIX.beamline_prefix}-DI-PHDGN-13:", path_provider)


@devices.factory()
def d14(path_provider: PathProvider) -> GenericADDetector:
    # Not an ADAravis camera: its trigger PVs differ from AravisDriverIO
    return _generic_camera(f"{PREFIX.beamline_prefix}-DI-PHDGN-14:", path_provider)


@devices.factory()
def d15(path_provider: PathProvider) -> GenericADDetector:
    # Not an ADAravis camera: its trigger PVs differ from AravisDriverIO
    return _generic_camera(f"{PREFIX.beamline_prefix}-DI-PHDGN-15:", path_provider)


@devices.factory()
def dbsel(path_provider: PathProvider) -> AravisDetector:
    return _aravis_camera(f"{PREFIX.beamline_prefix}-DI-DBSEL-01:", path_provider)
