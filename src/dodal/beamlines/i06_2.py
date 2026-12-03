"""This is a laser PEEM offline laboratory beamline. It doesn't use any components from
synchrotron or beamline optics.
"""

from dodal.common.beamlines.beamline_utils import set_beamline as set_utils_beamline
from dodal.device_manager import DeviceManager
from dodal.devices.beamlines.i06_2 import PEEMManipulator
from dodal.log import set_beamline as set_log_beamline
from dodal.utils import BeamlinePrefix, get_beamline_name

BL = get_beamline_name("i06_2")
PREFIX = BeamlinePrefix(BL, suffix="K")
set_log_beamline(BL)
set_utils_beamline(BL)

# We don't add i06_shared here as this is a lab beamline, it does not use the shared devices
# or synchrotron.
devices = DeviceManager()


@devices.factory
def peem() -> PEEMManipulator:
    return PEEMManipulator(f"{PREFIX.beamline_prefix}-MO-PEEM-01:")
