import asyncio
import math

from bluesky.protocols import Movable
from ophyd_async.core import AsyncStatus, Device, Reference, soft_signal_rw

from dodal.common.enums import ImageType
from dodal.devices.beamlines.b01_1.flip_mirror import FlipMirror
from dodal.devices.motors import XThetaStage


class TomographyState(Device, Movable[ImageType]):
    """Moves the rig into the configuration for taking each type of image.

    Darks: sample out, tomography flip mirror out.
    Flats: sample out, tomography flip mirror in.
    Projections: sample in, tomography flip mirror in.
    The spectroscopy flip mirror is always out.

    The sample's "in" and "out" positions are stage x positions in mm, set on
    the sample_in_h and sample_out_h signals. They start as NaN (0 is a real
    position), and moving to an image type whose position is unset raises.

    Attributes:
        sample_in_h (SignalRW[float]): Stage x position with the sample in the beam.
        sample_out_h (SignalRW[float]): Stage x position with the sample out of
            the beam.
    """

    def __init__(
        self,
        stage: XThetaStage,
        tomography_flip_mirror: FlipMirror,
        spectroscopy_flip_mirror: FlipMirror,
        name: str = "",
    ):
        self.sample_in_h = soft_signal_rw(float, initial_value=math.nan, units="mm")
        self.sample_out_h = soft_signal_rw(float, initial_value=math.nan, units="mm")

        # Held as References so they are not adopted as children of this device,
        # which would rename them and change the data keys they record under
        self._stage = Reference(stage)
        self._tomography_flip_mirror = Reference(tomography_flip_mirror)
        self._spectroscopy_flip_mirror = Reference(spectroscopy_flip_mirror)
        super().__init__(name=name)

    @AsyncStatus.wrap
    async def set(self, image_type: ImageType) -> None:

        match image_type:
            case ImageType.DARK:
                position = self.sample_out_h
                light_on = False

            case ImageType.FLAT:
                position = self.sample_out_h
                light_on = True

            case ImageType.PROJECTION:
                position = self.sample_in_h
                light_on = True

            case _:
                raise ValueError(f"Unknown image type: {image_type!r}")

        sample_h = await position.get_value()
        if math.isnan(sample_h):
            raise ValueError(
                f"{position.name} has not been set, so cannot move to {image_type}"
            )

        await asyncio.gather(
            self._stage().x.set(sample_h),
            self._tomography_flip_mirror().set(light_on),
            self._spectroscopy_flip_mirror().set(False),
        )
