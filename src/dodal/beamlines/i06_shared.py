from dodal.common.beamlines.beamline_utils import set_beamline as set_utils_beamline
from dodal.device_manager import DeviceManager
from dodal.devices.beamlines.i06_shared import I06Grating
from dodal.devices.beamlines.i06_shared.i06_apple2_controller import I06Apple2Controller
from dodal.devices.insertion_device import BeamEnergy
from dodal.devices.pgm import PlaneGratingMonochromator
from dodal.devices.synchrotron import Synchrotron
from dodal.log import set_beamline as set_log_beamline
from dodal.utils import BeamlinePrefix, get_beamline_name

BL = get_beamline_name("i06")
PREFIX = BeamlinePrefix(BL)
set_log_beamline(BL)
set_utils_beamline(BL)

devices = DeviceManager()


@devices.factory()
def synchrotron() -> Synchrotron:
    return Synchrotron()


@devices.factory()
def pgm() -> PlaneGratingMonochromator:
    return PlaneGratingMonochromator(
        prefix=f"{PREFIX.beamline_prefix}-OP-PGM-01:",
        grating=I06Grating,
        grating_pv="NLINES2",
    )


@devices.factory()
def idd() -> I06Apple2Controller:
    """i06 downstream insertion device."""
    return I06Apple2Controller(
        prefix=f"{PREFIX.insertion_prefix}-MO-SERVC-01:",
        polynomial_prefix=f"{PREFIX.beamline_prefix}-OP-IDD-01:",
    )


@devices.factory()
def energy_d(idd: I06Apple2Controller, pgm: PlaneGratingMonochromator) -> BeamEnergy:
    """Beam energy from down stream energy devices."""
    return BeamEnergy(id_energy=idd.energy, mono=pgm.energy)


@devices.factory()
def idu() -> I06Apple2Controller:
    """i06 upstream insertion device."""
    return I06Apple2Controller(
        prefix=f"{PREFIX.insertion_prefix}-MO-SERVC-21:",
        polynomial_prefix=f"{PREFIX.beamline_prefix}-OP-IDU-01:",
    )


@devices.factory()
def energy_u(idu: I06Apple2Controller, pgm: PlaneGratingMonochromator) -> BeamEnergy:
    """Beam energy from up steam energy devices."""
    return BeamEnergy(id_energy=idu.energy, mono=pgm.energy)
