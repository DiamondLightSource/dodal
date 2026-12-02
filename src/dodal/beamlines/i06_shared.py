from dodal.common.beamlines.beamline_utils import set_beamline as set_utils_beamline
from dodal.device_manager import DeviceManager
from dodal.devices.beamlines.i06_shared import I06EpicsPolynomialDevice, I06Grating
from dodal.devices.beamlines.i06_shared.i06_apple2_controller import I06Apple2Controller
from dodal.devices.insertion_device import UndulatorGap, UndulatorLockedPhaseAxes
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


def _i06_id(servc: str, polynomial_prefix: str) -> I06Apple2Controller:
    prefix = f"{PREFIX.insertion_prefix}-MO-SERVC-{servc}:"
    return I06Apple2Controller[UndulatorLockedPhaseAxes](
        gap=UndulatorGap(prefix=prefix),
        phase=UndulatorLockedPhaseAxes(prefix=prefix, top_outer="PL", btm_inner="PU"),
        polynomial=I06EpicsPolynomialDevice(prefix=polynomial_prefix),
    )


@devices.factory()
def idd() -> I06Apple2Controller:
    """i06 downstream insertion device."""
    return _i06_id(servc="01", polynomial_prefix=f"{PREFIX.beamline_prefix}-OP-IDD-01:")


@devices.factory()
def idu() -> I06Apple2Controller:
    """i06 upstream insertion device."""
    return _i06_id(servc="21", polynomial_prefix=f"{PREFIX.beamline_prefix}-OP-IDU-01:")
