from bluesky.protocols import Movable
from ophyd_async.core import (
    AsyncStatus,
    StandardReadable,
    StrictEnum,
    SubsetEnum,
    derived_signal_r,
)
from ophyd_async.epics.core import epics_signal_r, epics_signal_rw
from ophyd_async.epics.motor import Motor


class BeamSelectorPosition(SubsetEnum):
    """Positions of the beam selector in EPICS."""

    DIFFRACTION = "Diffraction beam"
    MONO_IMAGING = "Mono imaging beam"
    PINK_IMAGING = "Pink imaging beam"
    NO_BEAM = "No beam"


class ImagingBeam(SubsetEnum):
    """The imaging beam the beamline is currently configured for."""

    MONO = "Mono imaging beam"
    PINK = "Pink imaging beam"


class Beam(StrictEnum):
    DIFFRACTION = "Diffraction"
    IMAGING = "Imaging"
    NO_BEAM = "No beam"


class BeamSelector(StandardReadable, Movable[Beam]):
    """Selects which beam reaches the sample.

    The beam selector has separate positions for the mono and pink imaging beams.
    Selecting Beam.IMAGING moves it to whichever of these the beamline is currently
    configured for, as given by the imaging configuration PV.

    Args:
        prefix: PV prefix of the beam selector, e.g. "BL11K-MO-BSEL-01:".
        imaging_beam_pv: PV holding the currently configured imaging beam.
        name: Name of the device.
    """

    def __init__(self, prefix: str, imaging_beam_pv: str, name: str = "") -> None:
        self.motor = Motor(prefix + "R")
        with self.add_children_as_readables():
            self.position = epics_signal_rw(BeamSelectorPosition, prefix + "MP:SELECT")
            self.imaging_beam = epics_signal_r(ImagingBeam, imaging_beam_pv)
            self.beam = derived_signal_r(self._position_to_beam, position=self.position)
        super().__init__(name=name)

    def _position_to_beam(self, position: BeamSelectorPosition) -> Beam:
        match position:
            case BeamSelectorPosition.DIFFRACTION:
                return Beam.DIFFRACTION
            case BeamSelectorPosition.MONO_IMAGING | BeamSelectorPosition.PINK_IMAGING:
                return Beam.IMAGING
            case _:
                return Beam.NO_BEAM

    @AsyncStatus.wrap
    async def set(self, value: Beam) -> None:
        match value:
            case Beam.DIFFRACTION:
                position = BeamSelectorPosition.DIFFRACTION
            case Beam.IMAGING:
                imaging_beam = await self.imaging_beam.get_value()
                position = BeamSelectorPosition(imaging_beam.value)
            case Beam.NO_BEAM:
                position = BeamSelectorPosition.NO_BEAM
        await self.position.set(position)
