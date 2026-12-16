from ophyd_async.epics.adcore import ADAcquireLogic
from ophyd_async.epics.motor import Motor

from dodal.beamlines.i05_shared import devices as i05_shared_devices
from dodal.common.beamlines.beamline_utils import set_beamline as set_utils_beamline
from dodal.device_manager import DeviceManager
from dodal.devices.beamlines.i05 import I05Goniometer
from dodal.devices.beamlines.i05_shared import (
    LensMode,
    M4M5Mirror,
    PassEnergy,
    PolynomialCompoundMovable,
)
from dodal.devices.common_mirror import XYZPiezoSwitchingMirror, XYZSwitchingMirror
from dodal.devices.electron_analyser.base import (
    ElectronAnalyserTriggerLogic,
    RegionLogic,
)
from dodal.devices.electron_analyser.mbs import (
    EntranceSlitInformationDevice,
    MbsAnalyserDriverIO,
    MbsDetector,
)
from dodal.devices.hutch_shutter import HutchShutter
from dodal.devices.motors import XYZPitchYawRollStage
from dodal.devices.pgm import PlaneGratingMonochromator
from dodal.devices.slits import SlitsWithZ
from dodal.devices.temperature_controller import Lakeshore336
from dodal.log import set_beamline as set_log_beamline
from dodal.utils import BeamlinePrefix, get_beamline_name

"""AKA HR (High-Resolution) branch line."""

BL = get_beamline_name("i05")
PREFIX = BeamlinePrefix(BL)
set_log_beamline(BL)
set_utils_beamline(BL)

devices = DeviceManager()
devices.include(i05_shared_devices)


@devices.factory()
def m4m5() -> XYZSwitchingMirror:
    return XYZSwitchingMirror(
        prefix=f"{PREFIX.beamline_prefix}-OP-RFM-01:",
        mirrors=M4M5Mirror,
    )


# Same as i05-1, but with different configured values
@devices.factory
def m1m3_pitch(
    m1: XYZPitchYawRollStage, m3mj6: XYZPiezoSwitchingMirror
) -> PolynomialCompoundMovable:
    """Virtual mirror - moves m1 rotations and mj6 displacements in linear dependence
    to maintain the beam on mj6 centre.
    """
    return PolynomialCompoundMovable(
        master=m1.pitch, slave=m3mj6.x, offset=5.75, step=-0.0104762
    )


# Same as i05-1, but with different configured values
@devices.factory
def m1es_pitch(
    m1m3_pitch: PolynomialCompoundMovable, m3mj6: XYZPiezoSwitchingMirror
) -> PolynomialCompoundMovable:
    """Virtual mirror - moves m1 rotations, m3 displacements and rotations in linear
    dependence on m1 to maintain the beam on the exit slit.
    """
    return PolynomialCompoundMovable(
        master=m1m3_pitch, slave=m3mj6.pitch, offset=4490, step=0.47
    )


@devices.factory()
def hr_shutter() -> HutchShutter:
    return HutchShutter(PREFIX.beamline_prefix)


@devices.factory()
def sample_temperature_controller() -> Lakeshore336:
    return Lakeshore336(prefix=f"{PREFIX.beamline_prefix}-EA-TCTRL-02:")


@devices.factory()
def sa() -> I05Goniometer:
    """Sample Manipulator."""
    return I05Goniometer(
        f"{PREFIX.beamline_prefix}-EA-SM-01:",
        x_infix="SAX",
        y_infix="SAY",
        z_infix="SAZ",
    )


@devices.factory
def analyser_slits() -> EntranceSlitInformationDevice:
    return EntranceSlitInformationDevice(f"{PREFIX.beamline_prefix}-EA-SLITS-01:POS")


@devices.factory
def analyser(
    pgm: PlaneGratingMonochromator, analyser_slits: EntranceSlitInformationDevice
) -> MbsDetector[LensMode, PassEnergy]:
    prefix = f"{PREFIX.beamline_prefix}-EA-DET-02:CAM:"
    driver = MbsAnalyserDriverIO(prefix, LensMode, PassEnergy)
    return MbsDetector[LensMode, PassEnergy](
        prefix,
        driver,
        acquire_logic=ADAcquireLogic(driver),
        trigger_logic=ElectronAnalyserTriggerLogic(driver),
        region_logic=RegionLogic(driver, pgm.energy.user_readback),
        config_sigs=(
            analyser_slits.direction,
            analyser_slits.size,
            analyser_slits.shape,
            analyser_slits.aperture,
        ),
    )


@devices.factory()
def s6() -> SlitsWithZ:
    return SlitsWithZ(prefix=f"{PREFIX.beamline_prefix}-AL-SLITS-06:")


@devices.factory()
def exit_slit() -> Motor:
    """ARPES instruments across facilities have a device called `exit_slit`. This
    corresponds to motor `s6.ygap` for i05. If we try to reuse s6.ygap directly, it will
    cause name conflicts with blueapi as it use the device name. We don't want to rename
    the s6.ygap motor either via the factory, so have opted for duplication.
    """
    return Motor(f"{PREFIX.beamline_prefix}-AL-SLITS-06:YSIZE")
