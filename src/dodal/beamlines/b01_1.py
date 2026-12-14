from functools import cache
from pathlib import Path

from ophyd_async.core import PathProvider, StaticPathProvider, UUIDFilenameProvider
from ophyd_async.epics.adaravis import AravisDetector
from ophyd_async.epics.adcore import ADWriterFactory, NDROIStatIO
from ophyd_async.epics.pmac import PmacIO
from ophyd_async.fastcs.panda import HDFPanda

from dodal.common.beamlines.beamline_utils import set_beamline as set_utils_beamline
from dodal.common.beamlines.device_helpers import DRV_SUFFIX, HDF5_SUFFIX
from dodal.device_manager import DeviceManager
from dodal.devices.beamlines.b01_1.diodes import RGBDiodes
from dodal.devices.beamlines.b01_1.flip_mirror import FlipMirror
from dodal.devices.beamlines.b01_1.tomography_state import TomographyState
from dodal.devices.motors import XThetaStage, XYZStage
from dodal.devices.synchrotron import Synchrotron
from dodal.log import set_beamline as set_log_beamline
from dodal.utils import BeamlinePrefix

BL = "b01-1"
# TODO: Remove need for `suffix`
# https://github.com/DiamondLightSource/dodal/issues/1916
PREFIX = BeamlinePrefix(BL, suffix="C")
set_log_beamline(BL)
set_utils_beamline(BL)
devices = DeviceManager()


@devices.fixture
@cache
def path_provider() -> PathProvider:
    return StaticPathProvider(UUIDFilenameProvider(), Path("/tmp"))


@devices.factory()
def pandabrick(path_provider: PathProvider) -> HDFPanda:
    """Provides encoder information for triggering.

    Returns:
        HDFPanda: The HDF5-based device for syncing pmac
        encoder information with detector triggering.
    """
    return HDFPanda(
        f"{PREFIX.beamline_prefix}-MO-PPANDA-01:",
        path_provider=path_provider,
    )


@devices.factory()
def pandabox(path_provider: PathProvider) -> HDFPanda:
    """Provides triggering of the detectors.

    Returns:
        HDFPanda: The HDF5-based detector trigger device.
    """
    return HDFPanda(
        f"{PREFIX.beamline_prefix}-EA-PANDA-01:",
        path_provider=path_provider,
    )


@devices.factory()
def synchrotron() -> Synchrotron:
    return Synchrotron()


@devices.factory()
def spectroscopy_detector(path_provider: PathProvider) -> AravisDetector:
    """The Manta camera for the spectroscopy experiment.

    Looks at the spectroscopy screen and visualises light
    transmitted through the sample after it has gone through
    the diffraction grating.

    Returns:
        AravisDetector: The spectroscopy camera device.
    """
    pv_prefix = f"{PREFIX.beamline_prefix}-DI-DCAM-02:"
    return AravisDetector(
        pv_prefix,
        ADWriterFactory.hdf(path_provider=path_provider, writer_suffix=HDF5_SUFFIX),
        driver_suffix=DRV_SUFFIX,
        plugins={
            "roistat": NDROIStatIO(f"{pv_prefix}ROISTAT:", num_channels=3),
        },
    )


@devices.factory()
def spectroscopy_diodes() -> RGBDiodes:
    """The diodes for the spectroscopy experiment.

    An alternative to the spectroscopy detector, using 3 RGB diodes running
    through the Enz Locum4 low current amplifier into the pandabox. This gives
    the live values and amplifier settings, the triggered values are captured by
    the pandabox.

    Returns:
        RGBDiodes: The diodes device.
    """
    return RGBDiodes(
        # The pandabox serves its PVs over PVA rather than CA
        panda_prefix=f"pva://{PREFIX.beamline_prefix}-EA-PANDA-01:FmcIn:Val",
        amplifier_prefix=f"{PREFIX.beamline_prefix}-DI-LOCUM-01:",
    )


@devices.factory()
def tomography_detector(path_provider: PathProvider) -> AravisDetector:
    """The Mako camera for the tomography experiment.

    Looks at the sample position of the tomography theta stage.

    Returns:
        AravisDetector: The tomography camera device.
    """
    return AravisDetector(
        f"{PREFIX.beamline_prefix}-DI-DCAM-05:",
        ADWriterFactory.hdf(path_provider=path_provider, writer_suffix=HDF5_SUFFIX),
        driver_suffix=DRV_SUFFIX,
    )


@devices.factory()
def spectroscopy_stage() -> XYZStage:
    """An XYZ stage holding the spectroscopy sample.

    Returns:
        XYZStage: The XYZ spectroscopy stage device.
    """
    return XYZStage(
        f"{PREFIX.beamline_prefix}-MO-SPEC-01:",
    )


@devices.factory()
def tomography_stage() -> XThetaStage:
    """An XTheta stage holding the tomography sample.

    Returns:
        XThetaStage: The XTheta tomography stage device.
    """
    return XThetaStage(
        prefix=f"{PREFIX.beamline_prefix}-MO-TOMO-01:", x_infix="H", theta_infix="THETA"
    )


@devices.factory()
def light_source_flip_mirror() -> FlipMirror:
    """The light source flip mirror.

    Returns:
        FlipMirror: The light source flip mirror device.
    """
    return FlipMirror(f"{PREFIX.beamline_prefix}-EA-FLIP-01:")


@devices.factory()
def spectroscopy_flip_mirror() -> FlipMirror:
    """The spectroscopy branch flip mirror.

    Returns:
        FlipMirror: The spectroscopy flip mirror device.
    """
    return FlipMirror(f"{PREFIX.beamline_prefix}-EA-FLIP-02:")


@devices.factory()
def tomography_flip_mirror() -> FlipMirror:
    """The tomography branch flip mirror.

    Returns:
        FlipMirror: The tomography flip mirror device.
    """
    return FlipMirror(f"{PREFIX.beamline_prefix}-EA-FLIP-03:")


@devices.factory()
def tomography_state(
    tomography_stage: XThetaStage,
    tomography_flip_mirror: FlipMirror,
    spectroscopy_flip_mirror: FlipMirror,
) -> TomographyState:
    """Moves the tomography rig into place for darks, flats or projections.

    Returns:
        TomographyState: The tomography state device.
    """
    return TomographyState(
        tomography_stage, tomography_flip_mirror, spectroscopy_flip_mirror
    )


@devices.factory()
def pmac(spectroscopy_stage: XYZStage, tomography_stage: XThetaStage) -> PmacIO:
    """A Power PMAC.

    Returns:
        PmacIO: IO interface for the Power PMAC.
    """
    return PmacIO(
        prefix=f"{PREFIX.beamline_prefix}-MO-PPMAC-01:",
        raw_motors=[
            spectroscopy_stage.y,
            spectroscopy_stage.x,
            tomography_stage.x,
            tomography_stage.theta,
        ],
        coord_nums=[1],
    )
