"""note:
I10 has two insertion devices one up(idu) and one down stream(idd).
It is worth noting that the downstream device is slightly longer,
so it can reach Mn edge for linear arbitrary.
idd == id1,    idu == id2.
"""

from daq_config_server.client import ConfigClient

from dodal.common.beamlines.beamline_utils import set_beamline as set_utils_beamline
from dodal.device_manager import DeviceManager
from dodal.devices.beamlines.i10 import (
    I10SharedDiagnostic,
    I10SharedSlits,
    I10SharedSlitsDrainCurrent,
)
from dodal.devices.beamlines.i10.i10_apple2 import I10Apple2Controller

# Imports taken from i10 while we work out how to deal with split end stations
from dodal.devices.beamlines.i10.i10_setting_data import I10Grating
from dodal.devices.common_mirror import XYZPiezoCollimatingMirror
from dodal.devices.insertion_device import (
    BeamEnergy,
)
from dodal.devices.pgm import PlaneGratingMonochromator
from dodal.devices.synchrotron import Synchrotron
from dodal.log import set_beamline as set_log_beamline
from dodal.utils import BeamlinePrefix, get_beamline_name

BL = get_beamline_name("i10")
set_log_beamline(BL)
set_utils_beamline(BL)
PREFIX = BeamlinePrefix(BL)
devices = DeviceManager()


@devices.fixture
def config_client() -> ConfigClient:
    return ConfigClient.from_url()


@devices.factory()
def synchrotron() -> Synchrotron:
    return Synchrotron()


"""Mirrors"""


@devices.factory()
def first_mirror() -> XYZPiezoCollimatingMirror:
    return XYZPiezoCollimatingMirror(prefix=f"{PREFIX.beamline_prefix}-OP-COL-01:")


@devices.factory()
def pgm() -> PlaneGratingMonochromator:
    """I10 Plane Grating Monochromator, it can change energy via
    pgm.energy.set(<energy>).
    """
    return PlaneGratingMonochromator(
        prefix=f"{PREFIX.beamline_prefix}-OP-PGM-01:",
        grating=I10Grating,
        grating_pv="NLINES2",
    )


@devices.factory()
def switching_mirror() -> XYZPiezoCollimatingMirror:
    return XYZPiezoCollimatingMirror(prefix=f"{PREFIX.beamline_prefix}-OP-SWTCH-01:")


"""ID"""

LOOK_UPTABLE_DIR = "/dls_sw/i10/software/gda/workspace_git/gda-diamond.git/configurations/i10-shared/lookupTables/"


@devices.factory()
def idd(config_client: ConfigClient) -> I10Apple2Controller:
    """i10 downstream insertion device."""
    return I10Apple2Controller(
        prefix=f"{PREFIX.insertion_prefix}-MO-SERVC-01:",
        source="idd",
        config_client=config_client,
        look_up_table_dir=LOOK_UPTABLE_DIR,
    )


@devices.factory()
def energy_dd(idd: I10Apple2Controller, pgm: PlaneGratingMonochromator) -> BeamEnergy:
    """Beam energy from down energy devices."""
    return BeamEnergy(id_energy=idd.energy, mono=pgm.energy)


@devices.factory()
def idu(config_client: ConfigClient) -> I10Apple2Controller:
    """i10 upstream insertion device."""
    return I10Apple2Controller(
        prefix=f"{PREFIX.insertion_prefix}-MO-SERVC-21:",
        source="idu",
        config_client=config_client,
        look_up_table_dir=LOOK_UPTABLE_DIR,
    )


@devices.factory()
def energy_ud(idu: I10Apple2Controller, pgm: PlaneGratingMonochromator) -> BeamEnergy:
    """Beam energy from down energy devices."""
    return BeamEnergy(id_energy=idu.energy, mono=pgm.energy)


"""Slits"""


@devices.factory()
def optics_slits() -> I10SharedSlits:
    return I10SharedSlits(prefix=f"{PREFIX.beamline_prefix}-AL-SLITS-")


"""Diagnostics"""


@devices.factory()
def optics_diagnostics() -> I10SharedDiagnostic:
    return I10SharedDiagnostic(
        prefix=f"{PREFIX.beamline_prefix}-DI-",
    )


@devices.factory()
def optics_slits_current() -> I10SharedSlitsDrainCurrent:
    return I10SharedSlitsDrainCurrent(prefix=f"{PREFIX.beamline_prefix}-")
