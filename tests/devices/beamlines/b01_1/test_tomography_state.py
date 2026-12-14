import math

import pytest
from bluesky import plan_stubs as bps
from bluesky.run_engine import RunEngine
from ophyd_async.core import get_mock_put, init_devices, set_mock_value

from dodal.beamlines import b01_1
from dodal.common.enums import ImageType
from dodal.devices.beamlines.b01_1.flip_mirror import FlipMirror
from dodal.devices.beamlines.b01_1.tomography_state import TomographyState
from dodal.devices.motors import XThetaStage

# Arbitrary test positions, not the rig's
SAMPLE_IN_H = 1.5
SAMPLE_OUT_H = 20.0


@pytest.fixture
def tomography_stage() -> XThetaStage:
    with init_devices(mock=True):
        tomography_stage = XThetaStage("BLXX-MO-TOMO-01:")
    return tomography_stage


@pytest.fixture
def tomography_flip_mirror() -> FlipMirror:
    with init_devices(mock=True):
        tomography_flip_mirror = FlipMirror("BLXX-EA-FLIP-03:")
    return tomography_flip_mirror


@pytest.fixture
def spectroscopy_flip_mirror() -> FlipMirror:
    with init_devices(mock=True):
        spectroscopy_flip_mirror = FlipMirror("BLXX-EA-FLIP-02:")
    return spectroscopy_flip_mirror


@pytest.fixture
def tomography_state(
    tomography_stage: XThetaStage,
    tomography_flip_mirror: FlipMirror,
    spectroscopy_flip_mirror: FlipMirror,
) -> TomographyState:
    with init_devices(mock=True):
        tomography_state = TomographyState(
            tomography_stage, tomography_flip_mirror, spectroscopy_flip_mirror
        )
    return tomography_state


@pytest.mark.parametrize(
    "image_type, expected_h, expected_tomography_mirror",
    [
        (ImageType.DARK, SAMPLE_OUT_H, False),
        (ImageType.FLAT, SAMPLE_OUT_H, True),
        (ImageType.PROJECTION, SAMPLE_IN_H, True),
    ],
)
async def test_tomography_state_moves_rig_for_image_type(
    tomography_state: TomographyState,
    tomography_stage: XThetaStage,
    tomography_flip_mirror: FlipMirror,
    spectroscopy_flip_mirror: FlipMirror,
    run_engine: RunEngine,
    image_type: ImageType,
    expected_h: float,
    expected_tomography_mirror: bool,
):
    await tomography_state.sample_in_h.set(SAMPLE_IN_H)
    await tomography_state.sample_out_h.set(SAMPLE_OUT_H)
    # Start everything away from where it should end up
    set_mock_value(tomography_stage.x.user_setpoint, 100.0)
    set_mock_value(tomography_flip_mirror.position, not expected_tomography_mirror)
    set_mock_value(spectroscopy_flip_mirror.position, True)

    run_engine(bps.mv(tomography_state, image_type))

    assert await tomography_stage.x.user_setpoint.get_value() == expected_h
    assert (
        await tomography_flip_mirror.position.get_value() is expected_tomography_mirror
    )
    assert await spectroscopy_flip_mirror.position.get_value() is False


async def test_tomography_state_rejects_unknown_image_type(
    tomography_state: TomographyState,
):
    await tomography_state.sample_in_h.set(SAMPLE_IN_H)
    await tomography_state.sample_out_h.set(SAMPLE_OUT_H)
    with pytest.raises(ValueError, match="Unknown image type"):
        await tomography_state.set("not_an_image_type")  # type: ignore


async def test_tomography_state_positions_start_unset(
    tomography_state: TomographyState,
):
    assert math.isnan(await tomography_state.sample_in_h.get_value())
    assert math.isnan(await tomography_state.sample_out_h.get_value())


@pytest.mark.parametrize(
    "image_type, unset_position",
    [
        (ImageType.DARK, "sample_out_h"),
        (ImageType.FLAT, "sample_out_h"),
        (ImageType.PROJECTION, "sample_in_h"),
    ],
)
async def test_tomography_state_with_position_unset_raises_and_moves_nothing(
    tomography_state: TomographyState,
    tomography_stage: XThetaStage,
    tomography_flip_mirror: FlipMirror,
    spectroscopy_flip_mirror: FlipMirror,
    image_type: ImageType,
    unset_position: str,
):
    # Set only the position this image type doesn't use
    other_position = (
        "sample_in_h" if unset_position == "sample_out_h" else "sample_out_h"
    )
    await getattr(tomography_state, other_position).set(SAMPLE_IN_H)

    with pytest.raises(
        ValueError,
        match=f"tomography_state-{unset_position} has not been set, "
        f"so cannot move to {image_type}",
    ):
        await tomography_state.set(image_type)

    get_mock_put(tomography_stage.x.user_setpoint).assert_not_called()
    get_mock_put(tomography_flip_mirror.position).assert_not_called()
    get_mock_put(spectroscopy_flip_mirror.position).assert_not_called()


def test_tomography_state_children_are_only_position_signals(
    tomography_state: TomographyState,
):
    assert {name for name, _ in tomography_state.children()} == {
        "sample_in_h",
        "sample_out_h",
    }


async def test_tomography_state_factory_does_not_adopt_referenced_devices():
    tomography_state = b01_1.tomography_state.build(mock=True, connect_immediately=True)
    assert tomography_state.name == "tomography_state"
    assert {name for name, _ in tomography_state.children()} == {
        "sample_in_h",
        "sample_out_h",
    }
    assert tomography_state._stage().name == "tomography_stage"
    assert tomography_state._tomography_flip_mirror().name == "tomography_flip_mirror"
    assert (
        tomography_state._spectroscopy_flip_mirror().name == "spectroscopy_flip_mirror"
    )
    assert tomography_state._stage().x.name == "tomography_stage-x"
    assert math.isnan(await tomography_state.sample_in_h.get_value())
    assert math.isnan(await tomography_state.sample_out_h.get_value())
