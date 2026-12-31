from functools import cache
from pathlib import Path

from ophyd_async.core import PathProvider
from ophyd_async.epics.adaravis import AravisDetector
from ophyd_async.epics.adcore import ADWriterFactory
from ophyd_async.epics.admerlin import MerlinDetector

from dodal.common.beamlines.beamline_utils import set_beamline as set_utils_beamline
from dodal.common.visit import LocalDirectoryServiceClient, StaticVisitPathProvider
from dodal.device_manager import DeviceManager
from dodal.devices.motors import XYZStage
from dodal.log import set_beamline as set_log_beamline
from dodal.utils import BeamlinePrefix, get_beamline_name

BL = get_beamline_name("i13-1")
PREFIX = BeamlinePrefix(BL)
set_log_beamline(BL)
set_utils_beamline(BL)

devices = DeviceManager()


@devices.fixture
@cache
def path_provider() -> PathProvider:
    return StaticVisitPathProvider(
        BL,
        Path("/dls/i13-1/data/2024/cm37257-5/tmp/"),  # latest commissioning visit
        client=LocalDirectoryServiceClient(),
    )


@devices.factory()
def sample_xyz_stage() -> XYZStage:
    return XYZStage(prefix=f"{PREFIX.beamline_prefix}-MO-PI-02:")


@devices.factory()
def sample_xyz_lab_fa_stage() -> XYZStage:
    return XYZStage(prefix=f"{PREFIX.beamline_prefix}-MO-PI-02:FIXANG:")


@devices.factory()
def side_camera(path_provider: PathProvider) -> AravisDetector:
    return AravisDetector(
        f"{PREFIX.beamline_prefix}-OP-FLOAT-03:",
        ADWriterFactory.hdf(path_provider=path_provider, writer_suffix="HDF5:"),
        driver_suffix="CAM:",
    )


@devices.factory()
def merlin(path_provider: PathProvider) -> MerlinDetector:
    return MerlinDetector(
        f"{PREFIX.beamline_prefix}-EA-DET-04:",
        ADWriterFactory.hdf(path_provider=path_provider, writer_suffix="HDF5:"),
        driver_suffix="CAM:",
    )
