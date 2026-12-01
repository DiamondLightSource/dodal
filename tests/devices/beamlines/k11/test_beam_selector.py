import pytest
from ophyd_async.core import get_mock_put, init_devices, set_mock_value

from dodal.devices.beamlines.k11 import (
    Beam,
    BeamSelector,
    BeamSelectorPosition,
    ImagingBeam,
)


@pytest.fixture
async def beam_selector() -> BeamSelector:
    async with init_devices(mock=True):
        beam_selector = BeamSelector(
            "BL11K-MO-BSEL-01:", imaging_beam_pv="BL11K-BL-SET-01:IMG:SET:SELECT"
        )
    return beam_selector


@pytest.mark.parametrize(
    "imaging_beam, expected_position",
    [
        (ImagingBeam.MONO, BeamSelectorPosition.MONO_IMAGING),
        (ImagingBeam.PINK, BeamSelectorPosition.PINK_IMAGING),
    ],
)
async def test_selecting_imaging_uses_configured_imaging_beam(
    beam_selector: BeamSelector,
    imaging_beam: ImagingBeam,
    expected_position: BeamSelectorPosition,
):
    set_mock_value(beam_selector.imaging_beam, imaging_beam)
    await beam_selector.set(Beam.IMAGING)
    get_mock_put(beam_selector.position).assert_awaited_once_with(expected_position)


@pytest.mark.parametrize(
    "beam, expected_position",
    [
        (Beam.DIFFRACTION, BeamSelectorPosition.DIFFRACTION),
        (Beam.NO_BEAM, BeamSelectorPosition.NO_BEAM),
    ],
)
async def test_selecting_other_beams(
    beam_selector: BeamSelector, beam: Beam, expected_position: BeamSelectorPosition
):
    await beam_selector.set(beam)
    get_mock_put(beam_selector.position).assert_awaited_once_with(expected_position)


@pytest.mark.parametrize(
    "position, expected_beam",
    [
        (BeamSelectorPosition.DIFFRACTION, Beam.DIFFRACTION),
        (BeamSelectorPosition.MONO_IMAGING, Beam.IMAGING),
        (BeamSelectorPosition.PINK_IMAGING, Beam.IMAGING),
        (BeamSelectorPosition.NO_BEAM, Beam.NO_BEAM),
    ],
)
async def test_beam_reflects_selector_position(
    beam_selector: BeamSelector, position: BeamSelectorPosition, expected_beam: Beam
):
    set_mock_value(beam_selector.position, position)
    assert await beam_selector.beam.get_value() == expected_beam
