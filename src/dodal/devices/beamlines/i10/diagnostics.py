from ophyd_async.core import AsyncStatus, Device, StandardReadable, StrictEnum
from ophyd_async.core import StandardReadableFormat as Format
from ophyd_async.epics.adaravis import AravisDriverIO
from ophyd_async.epics.core import epics_signal_r, epics_signal_rw

from dodal.devices.current_amplifiers import (
    CurrentAmp,
    CurrentAmpChannel,
    CurrentAmpScalerCard,
    FemtoDDPCA,
)
from dodal.devices.positioner import create_positioner
from dodal.devices.scaler_card import (
    CountMode,
    Struck32ChannelScalerCardController,
    StruckScalerChannel,
)
from dodal.devices.single_trigger_detector import SingleTriggerDetector


class D3Position(StrictEnum):
    NOTHING = "Nothing"
    GRID = "Grid"


class CellPosition(StrictEnum):
    CELL_IN = "Cell In"
    CELL_OUT = "Cell Out"


class D5APosition(StrictEnum):
    OUT_OF_THE_BEAM = "Out of the beam"
    DIODE = "Diode"
    BLADE = "Blade"
    LA = "La ref"
    GD = "Gd ref"
    YB = "Yb ref"
    GRID = "Grid"


class D6Position(StrictEnum):
    DIODE_OUT = "Diode Out"
    DIODE_IN = "Diode In"
    AU_MESH = "Au Mesh"


class D7Position(StrictEnum):
    OUT = "Out"
    SHUTTER = "Shutter"


class InStateTable(StrictEnum):
    MOVE_IN = "Move In"
    MOVE_OUT = "Move Out"
    RESET = "Reset"


class InStateReadBackTable(StrictEnum):
    MOVE_IN = "Moving In"
    MOVE_OUT = "Moving Out"
    IN_BEAM = "In Beam"
    FAULT = "Fault"
    OUT_OF_BEAM = "Out of Beam"


class D2jPosition(StrictEnum):
    OUT_OF_THE_BEAM = "Out of the beam"
    DIODE = "Diode"
    BLADE = "Blade"
    LA = "La ref"
    GD = "Gd ref"
    YB = "Yb ref"


class D3jPosition(StrictEnum):
    OUT_OF_THE_BEAM = "Out of the beam"
    DIODE_IN = "Diode In"
    DIAMOND_WINDOW = "Diamond window"


class I10PneumaticStage(StandardReadable):
    """Pneumatic stage only has two real positions in or out.
    Use for fluorescent screen which can be insert into the x-ray beam.
    Most often use in conjunction with a webcam to locate the x-ray beam.
    """

    def __init__(
        self,
        prefix: str,
        name: str = "",
    ) -> None:
        with self.add_children_as_readables(Format.HINTED_SIGNAL):
            self.stage_position_set = epics_signal_rw(
                InStateTable,
                read_pv=prefix + "CON",
            )
            self.stage_position_readback = epics_signal_r(
                InStateReadBackTable,
                read_pv=prefix + "STA",
            )
        super().__init__(name=name)


class ScreenCam(Device):
    """Compound device of pneumatic stage(fluorescent screen) and webcam."""

    def __init__(
        self,
        prefix: str,
        cam_infix="DCAM:",
        name: str = "",
    ) -> None:
        self.screen_stage = I10PneumaticStage(
            prefix=prefix,
        )
        cam_pv = prefix + cam_infix
        self.centroid_x = epics_signal_r(float, read_pv=f"{cam_pv}STAT:CentroidX_RBV")
        self.centroid_y = epics_signal_r(float, read_pv=f"{cam_pv}STAT:CentroidY_RBV")
        self.single_trigger_centroid = SingleTriggerDetector(
            drv=AravisDriverIO(prefix=cam_pv + "CAM:"),
            read_uncached=[
                self.centroid_x,
                self.centroid_y,
            ],
        )
        super().__init__(name=name)


class FullDiagnostic(Device):
    """Compound device of a diagnostic with screen, webcam and Positioner stage."""

    def __init__(
        self,
        prefix: str,
        positioner_enum: type[StrictEnum],
        positioner_suffix: str,
        cam_infix: str = "DCAM:",
        name: str = "",
    ) -> None:
        self.positioner = create_positioner(positioner_enum, prefix + positioner_suffix)
        self.screen = ScreenCam(prefix, cam_infix, name)
        super().__init__(name)


class I10SharedDiagnostic(Device):
    def __init__(self, prefix, name: str = "") -> None:
        self.d1 = ScreenCam(prefix=prefix + "PHDGN-01:")
        self.d2 = ScreenCam(prefix=prefix + "PHDGN-02:")
        self.d3 = FullDiagnostic(
            prefix=prefix + "PHDGN-03:",
            positioner_enum=D3Position,
            positioner_suffix="DET:X",
        )
        super().__init__(name)


class I10Diagnostic(Device):
    """Collection of all the diagnostic stage on i10."""

    def __init__(self, prefix, name: str = "") -> None:
        self.d4 = ScreenCam(prefix=prefix + "PHDGN-04:")
        self.d5 = create_positioner(CellPosition, f"{prefix}IONC-01:Y")
        self.d5A = create_positioner(D5APosition, f"{prefix}PHDGN-06:DET:X")
        self.d6 = FullDiagnostic(f"{prefix}PHDGN-05:", D6Position, "DET:X")
        self.d7 = create_positioner(D7Position, f"{prefix}PHDGN-07:Y")

        super().__init__(name)


class I10JDiagnostic(Device):
    """Collection of all the diagnostic stage on i10-1."""

    def __init__(self, prefix, name: str = "") -> None:
        self.dj1 = ScreenCam(prefix=prefix + "PHDGN-01:")
        self.dj2 = create_positioner(CellPosition, f"{prefix}IONC-01:Y")
        self.dj2A = create_positioner(D2jPosition, f"{prefix}PHDGN-03:DET:X")
        self.dj3 = FullDiagnostic(f"{prefix}PHDGN-02:", D3jPosition, "DET:X")

        super().__init__(name)


class I10Diagnostic5AChannels(StandardReadable):
    """Drain current and photo diode channels of the diagnostic 5a scaler card."""

    def __init__(
        self,
        controller: Struck32ChannelScalerCardController,
        drain_amp: CurrentAmp,
        diode_amp: CurrentAmp,
        upperlimit: float,
        lowerlimit: float,
        name: str = "",
    ) -> None:
        self.drain_counter = StruckScalerChannel(controller, suffix=".S17")
        self.diode_counter = StruckScalerChannel(controller, suffix=".S18")
        with self.add_children_as_readables():
            self.drain = CurrentAmpChannel(
                drain_amp,
                self.drain_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
            self.diode = CurrentAmpChannel(
                diode_amp,
                self.diode_counter.voltage,
                upperlimit=upperlimit,
                lowerlimit=lowerlimit,
            )
        super().__init__(name)


class I10Diagnostic5ADet(Device):
    """Diagnostic 5a detection with drain current and photo diode, acquired together
    by a single scaler card detector.
    """

    def __init__(self, prefix: str, name: str = "") -> None:
        self.scaler = Struck32ChannelScalerCardController(
            prefix=prefix + "SCLR-02:SCALER2",
            stage_mode=CountMode.ONE_SHOT,
            unstage_mode=CountMode.AUTO,
        )
        self.drain_current_amp = FemtoDDPCA(prefix=prefix + "IAMP-06:", suffix="GAIN")
        self.diode_current_amp = FemtoDDPCA(prefix=prefix + "IAMP-05:", suffix="GAIN")
        channels = I10Diagnostic5AChannels(
            self.scaler,
            self.drain_current_amp,
            self.diode_current_amp,
            upperlimit=8.8,
            lowerlimit=0.68,
        )
        self.det = CurrentAmpScalerCard(
            channels=channels,
            controller=self.scaler,
            auto_gain_channels=[channels.drain, channels.diode],
        )
        super().__init__(name=name)

    @AsyncStatus.wrap
    async def stage(self) -> None:
        """Stage the detector. Plans stage the root device of a detector, so this is
        needed for the scaler card mode to be set when counting ``det``.
        """
        await self.det.stage()

    @AsyncStatus.wrap
    async def unstage(self) -> None:
        """Unstage the detector."""
        await self.det.unstage()
