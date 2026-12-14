from dodal.device_manager import DeviceManager
from dodal.devices.beamlines.i05_shared import (
    APPLE_KNOT_EXCLUSION_ZONES,
    Grating,
    M3MJ6Mirror,
    energy_to_gap_converter,
    energy_to_phase_converter,
)
from dodal.devices.common_mirror import XYZPiezoSwitchingMirror
from dodal.devices.insertion_device import (
    UndulatorGap,
    UndulatorLockedPhaseAxes,
)
from dodal.devices.insertion_device.apple_knot_controller import (
    AppleKnotController,
    AppleKnotPathFinder,
)
from dodal.devices.insertion_device.energy import BeamEnergy
from dodal.devices.motors import XYZPitchYawRollStage
from dodal.devices.pgm import PlaneGratingMonochromator
from dodal.devices.slits import SlitsWithIndividualBlades
from dodal.devices.synchrotron import Synchrotron
from dodal.devices.waittime import WaitTime
from dodal.utils import BeamlinePrefix, get_beamline_name

BL = get_beamline_name("i05-shared")
PREFIX = BeamlinePrefix("i05-shared", "I")

devices = DeviceManager()


@devices.factory()
def synchrotron() -> Synchrotron:
    return Synchrotron()


@devices.factory()
def waittime() -> WaitTime:
    return WaitTime()


@devices.factory()
def m1() -> XYZPitchYawRollStage:
    """Collimating mirror."""
    return XYZPitchYawRollStage(prefix=f"{PREFIX.beamline_prefix}-OP-COL-01:")


@devices.factory()
def m3mj6() -> XYZPiezoSwitchingMirror:
    """Switching mirror."""
    return XYZPiezoSwitchingMirror(
        prefix=f"{PREFIX.beamline_prefix}-OP-SWTCH-01:",
        mirrors=M3MJ6Mirror,
    )


@devices.factory()
def pgm() -> PlaneGratingMonochromator:
    return PlaneGratingMonochromator(
        prefix=f"{PREFIX.beamline_prefix}-OP-PGM-01:",
        grating=Grating,
    )


@devices.factory()
def id() -> AppleKnotController[UndulatorLockedPhaseAxes]:
    """i05 insertion device."""
    return AppleKnotController[UndulatorLockedPhaseAxes](
        gap=UndulatorGap(prefix=f"{PREFIX.insertion_prefix}-MO-SERVC-01:"),
        phase=UndulatorLockedPhaseAxes(
            prefix=f"{PREFIX.insertion_prefix}-MO-SERVC-01:",
            top_outer="PL",
            btm_inner="PU",
        ),
        gap_energy_motor_converter=energy_to_gap_converter,
        phase_energy_motor_converter=energy_to_phase_converter,
        path_finder=AppleKnotPathFinder(APPLE_KNOT_EXCLUSION_ZONES),
    )


@devices.factory()
def energy(
    id: AppleKnotController[UndulatorLockedPhaseAxes], pgm: PlaneGratingMonochromator
) -> BeamEnergy:
    return BeamEnergy(id_energy=id.energy, mono=pgm.energy)


@devices.factory()
def s1() -> SlitsWithIndividualBlades:
    return SlitsWithIndividualBlades(
        prefix=f"{PREFIX.beamline_prefix}-AL-SLITS-01:",
        x_gap="XSIZE",
        y_gap="YSIZE",
        x_centre="XCENTRE",
        y_centre="YCENTRE",
        x_minus="XRING",
        x_plus="XHALL",
        y_minus="YMINUS",
        y_plus="YPLUS",
    )


@devices.factory()
def s2() -> SlitsWithIndividualBlades:
    return SlitsWithIndividualBlades(
        prefix=f"{PREFIX.beamline_prefix}-AL-SLITS-02:",
        x_gap="XSIZE",
        y_gap="YSIZE",
        x_centre="XCENTRE",
        y_centre="YCENTRE",
        x_minus="XRING",
        x_plus="XHALL",
        y_minus="YMINUS",
        y_plus="YPLUS",
    )


@devices.factory()
def s3() -> SlitsWithIndividualBlades:
    return SlitsWithIndividualBlades(
        prefix=f"{PREFIX.beamline_prefix}-AL-SLITS-03:",
        x_gap="XSIZE",
        y_gap="YSIZE",
        x_centre="XCENTRE",
        y_centre="YCENTRE",
        x_minus="XRING",
        x_plus="XHALL",
        y_minus="YMINUS",
        y_plus="YPLUS",
    )
