import abc
import asyncio
from dataclasses import dataclass
from math import isclose
from typing import Generic, Protocol

from ophyd_async.core import StandardReadable, wait_for_value

from dodal.devices.insertion_device.apple2_undulator_gap import UndulatorGap
from dodal.devices.insertion_device.apple2_undulator_phase_axes import (
    Apple2LockedPhasesVal,
    Apple2PhasesVal,
    PhaseAxesType,
)
from dodal.devices.insertion_device.energy import InsertionDeviceEnergy
from dodal.devices.insertion_device.energy_motor_lookup import EnergyMotorLookup
from dodal.devices.insertion_device.enum import Pol, UndulatorGateStatus
from dodal.devices.insertion_device.polarisation import InsertionDevicePolarisation
from dodal.log import LOGGER

ROW_PHASE_MOTOR_TOLERANCE = 0.004
MAXIMUM_ROW_PHASE_MOTOR_POSITION = 24.0
MAXIMUM_GAP_MOTOR_POSITION = 100


@dataclass
class Apple2Val:
    gap: float
    phase: Apple2LockedPhasesVal | Apple2PhasesVal

    def extract_phase_val(self):
        return self.phase


class Apple2(StandardReadable, Generic[PhaseAxesType]):
    """Device representing the combined motor controls for an Apple2 undulator.

    Attributes:
        gap (UndulatorGap): The undulator gap motor.
        phase (PhaseAxesType): The undulator phase axes.

    Args:
        gap (UndulatorGap): An UndulatorGap device.
        phase (PhaseAxesType): An UndulatorPhaseAxes or UndulatorLockedPhaseAxes
            device.
        name (str, optional): Name of the device.
    """

    def __init__(self, gap: UndulatorGap, phase: PhaseAxesType, name: str = ""):
        with self.add_children_as_readables():
            self.gap = gap
            self.phase = phase
        super().__init__(name=name)

    async def move_motors(self, id_motor_values: Apple2Val) -> None:
        """Check ID is in a movable state and set all the demand values before moving
        them all at the same time.
        """
        gap, phase = self.gap, self.phase
        await asyncio.gather(
            phase.check_value(id_motor_values.phase),
            gap.check_value(id_motor_values.gap),
        )
        await asyncio.gather(
            phase.set_demand_positions(value=id_motor_values.extract_phase_val()),
            gap.set_demand_positions(value=float(id_motor_values.gap)),
        )
        timeout = max(await asyncio.gather(gap.get_timeout(), phase.get_timeout()))
        LOGGER.info(
            f"Moving {self.name} apple2 motors to {id_motor_values}, timeout = {timeout}"
        )
        await asyncio.gather(
            gap.set_move.set(value=1, timeout=timeout),
            phase.set_move.set(value=1, timeout=timeout),
        )
        await wait_for_value(gap.gate, UndulatorGateStatus.CLOSE, timeout=timeout)


class EnergyMotorConvertor(Protocol):
    def __call__(self, value: float, pol: Pol) -> float:
        """Protocol to provide energy, motor position conversion."""
        ...


@dataclass
class Apple2PhaseZeroStatus:
    top_outer: bool  # top outer
    top_inner: bool  # top inner
    btm_inner: bool  # btm inner
    btm_outer: bool  # btm outer

    def all_zero(self) -> bool:
        return all(self.__dict__.values())


class Apple2Controller(Apple2[PhaseAxesType], abc.ABC):
    """Abstract base class for an Apple2 undulator with energy and polarisation
    control.

    This is the top level device for an Apple2 insertion device. It owns the gap and
    phase motors, and exposes energy and polarisation as standard movables. Conversion
    between energy/polarisation and motor positions is done via user-supplied
    conversion callables.

    Attributes:
        gap (UndulatorGap): The undulator gap motor.
        phase (PhaseAxesType): The undulator phase axes.
        energy (InsertionDeviceEnergy): Standard movable for the ID energy.
        polarisation (InsertionDevicePolarisation): Standard movable for the ID
            polarisation, with readback determined from the motor positions.
        gap_energy_motor_converter (EnergyMotorConvertor): Callable that converts
            energy and polarisation to gap motor positions.
        phase_energy_motor_converter (EnergyMotorConvertor): Callable that converts
            energy and polarisation to phase motor positions.
        maximum_gap_motor_position (float): Maximum gap position at which the ID is
            considered in use.
        maximum_phase_motor_position (float): Maximum allowed position for the raw phase
            motors.

    Args:
        gap (UndulatorGap): An UndulatorGap device.
        phase (PhaseAxesType): The phase axes device.
        gap_energy_motor_converter (EnergyMotorConvertor): The callable that handles
            the gap look up table logic for the insertion device.
        phase_energy_motor_converter (EnergyMotorConvertor): The callable that
            handles the phase look up table logic for the insertion device.
        inverse_gap_energy_motor_converter (EnergyMotorConvertor, optional): The
            callable that converts gap back to energy. If not given, the energy
            readback is the last requested energy.
        maximum_gap_motor_position (float): Maximum gap position at which the ID is
            considered in use.
        maximum_phase_motor_position (float): Maximum allowed position for the raw phase
            motors.
        units (str): the units of this device. Defaults to eV.
        name (str): Name of the device.

    Abstract Methods:
        _get_apple2_value(gap: float, phase: float, pol: Pol) -> Apple2Val
            Abstract method to return the Apple2Val used to set the apple2 with.

    Notes:
        - Subclasses must implement `_get_apple2_value` for beamline-specific logic.
        - LH3 polarisation is indistinguishable from LH in hardware; special handling is
          provided.
        - Supports multiple polarisation modes, including linear horizontal (LH), linear
          vertical (LV), positive circular (PC), negative circular (NC), and linear
          arbitrary (LA).
        - If the gap is open beyond `maximum_gap_motor_position` the ID is not in use
          and the polarisation readback is NONE.
    """

    def __init__(
        self,
        gap: UndulatorGap,
        phase: PhaseAxesType,
        gap_energy_motor_converter: EnergyMotorConvertor,
        phase_energy_motor_converter: EnergyMotorConvertor,
        inverse_gap_energy_motor_converter: EnergyMotorConvertor | None = None,
        maximum_gap_motor_position: float = MAXIMUM_GAP_MOTOR_POSITION,
        maximum_phase_motor_position: float = MAXIMUM_ROW_PHASE_MOTOR_POSITION,
        units: str = "eV",
        name: str = "",
    ) -> None:
        self.gap_energy_motor_converter = gap_energy_motor_converter
        self.phase_energy_motor_converter = phase_energy_motor_converter
        self.inverse_gap_energy_motor_converter = inverse_gap_energy_motor_converter
        self.maximum_gap_motor_position = maximum_gap_motor_position
        self.maximum_phase_motor_position = maximum_phase_motor_position
        super().__init__(gap=gap, phase=phase, name=name)

        with self.add_children_as_readables():
            self.polarisation = InsertionDevicePolarisation(
                read_polarisation=self._read_pol,
                move_callback=self._set_pol,
                gap=gap,
                phase=phase,
            )
            self.energy = InsertionDeviceEnergy(
                read_energy=self._read_energy,
                move_callback=self._set_energy,
                gap=gap,
                polarisation=self.polarisation.user_readback,
                energy_to_gap=self._energy_to_gap,
                units=units,
            )

    @abc.abstractmethod
    def _get_apple2_value(self, gap: float, phase: float, pol: Pol) -> Apple2Val:
        """This method should be implemented by the beamline specific ID class as the
        motor positions will be different for each beamline depending on the
        undulator design.
        """

    async def _set_motors_from_energy_and_polarisation(
        self, energy: float, pol: Pol
    ) -> None:
        """Set the undulator motors for a given energy and polarisation."""
        gap = self.gap_energy_motor_converter(value=energy, pol=pol)
        phase = self.phase_energy_motor_converter(value=energy, pol=pol)
        apple2_val = self._get_apple2_value(gap, phase, pol)
        LOGGER.info(f"Setting polarisation to {pol}, with values: {apple2_val}")
        await self.move_motors(id_motor_values=apple2_val)

    async def _set_energy(self, energy: float) -> None:
        pol = await self._check_and_get_pol_setpoint()
        await self._set_motors_from_energy_and_polarisation(energy, pol)
        await self.energy.user_setpoint.set(energy)

    def _read_energy(self, energy: float, pol: Pol, gap: float) -> float:
        """Readback for energy is the last set value if there is no inverse converter
        or the polarisation is unknown.
        """
        if self.inverse_gap_energy_motor_converter is not None and pol != Pol.NONE:
            energy = self.inverse_gap_energy_motor_converter(value=gap, pol=pol)
        return energy

    async def _energy_to_gap(self, energy: float) -> float:
        """Convert energy to gap position for the current polarisation setpoint."""
        pol = await self.polarisation.user_setpoint.get_value()
        return self.gap_energy_motor_converter(value=energy, pol=pol)

    async def _check_and_get_pol_setpoint(self) -> Pol:
        """Check the polarisation setpoint and if it is NONE try to read it from
        hardware.
        """
        pol = await self.polarisation.user_setpoint.get_value()

        if pol == Pol.NONE:
            LOGGER.warning(
                "Found no setpoint for polarisation. Attempting to"
                " determine polarisation from hardware..."
            )
            pol = await self.polarisation.user_readback.get_value()
            if pol == Pol.NONE:
                raise ValueError(
                    f"Polarisation cannot be determined from hardware for {self.name}"
                )
            await self.polarisation.user_setpoint.set(pol)
        return pol

    async def _set_pol(
        self,
        value: Pol,
    ) -> None:
        # This changes the pol setpoint and then changes polarisation via set energy.
        await self.polarisation.user_setpoint.set(value)
        await self.energy.set(await self.energy.user_setpoint.get_value())

    def _read_pol(
        self,
        pol: Pol,
        top_outer: float,
        top_inner: float,
        btm_inner: float,
        btm_outer: float,
        gap: float,
    ) -> Pol:
        LOGGER.info(
            f"Reading polarisation setpoint from hardware: "
            f"top_outer={top_outer}, top_inner={top_inner}, "
            f"btm_inner={btm_inner}, btm_outer={btm_outer}, gap={gap}."
        )

        read_pol, _ = self.determine_phase_from_hardware(
            top_outer, top_inner, btm_inner, btm_outer, gap
        )
        # LH3 is indistinguishable from LH see determine_phase_from_hardware's docString
        # so we return LH3 if the setpoint is LH3 and the readback is LH.
        if pol == Pol.LH3 and read_pol == Pol.LH:
            LOGGER.info(
                "The hardware cannot distinguish between LH and LH3."
                " Returning the last commanded polarisation value"
            )
            return Pol.LH3

        return read_pol

    def determine_phase_from_hardware(
        self,
        top_outer: float,
        top_inner: float,
        btm_inner: float,
        btm_outer: float,
        gap: float,
    ) -> tuple[Pol, float]:
        """Determine polarisation and phase value using motor position patterns.
        However there is no way to return lh3 polarisation or higher harmonic setting.
        (May be for future one can use the inverse poly to work out the energy and try
        to match it with the current energy to workout the polarisation but during my
        test the inverse poly is too unstable for general use).

        If the gap is open beyond the maximum gap position the ID is not in use and
        the polarisation is NONE.
        """
        if gap > self.maximum_gap_motor_position:
            LOGGER.info(
                f"{self.name} is not in use, close gap or set polarisation to use this ID"
            )
            return Pol.NONE, 0.0

        tol = ROW_PHASE_MOTOR_TOLERANCE
        max_p = self.maximum_phase_motor_position

        zero = Apple2PhaseZeroStatus(
            top_outer=isclose(top_outer, 0.0, abs_tol=tol),
            top_inner=isclose(top_inner, 0.0, abs_tol=tol),
            btm_inner=isclose(btm_inner, 0.0, abs_tol=tol),
            btm_outer=isclose(btm_outer, 0.0, abs_tol=tol),
        )
        if zero.all_zero():
            LOGGER.info("Determined polarisation: LH (Linear Horizontal).")
            return Pol.LH, 0.0
        if (
            isclose(top_outer, btm_inner, abs_tol=tol)
            and isclose(abs(top_outer), max_p, abs_tol=tol)
            and zero.top_inner
            and zero.btm_outer
        ):
            LOGGER.info("Determined polarisation: LV (Linear Vertical).")
            return Pol.LV, max_p
        if (
            isclose(top_outer, btm_inner, abs_tol=tol)
            and zero.top_inner
            and zero.btm_outer
        ):
            pol = Pol.PC if top_outer > 0 else Pol.NC
            LOGGER.info(f"Determined polarisation: {pol}.")
            return pol, top_outer

        if (
            isclose(top_outer, -btm_inner, abs_tol=tol)
            and zero.top_inner
            and zero.btm_outer
        ):
            LOGGER.info("Determined polarisation: LA.")
            return Pol.LA, top_outer

        if (
            isclose(top_inner, -btm_outer, abs_tol=tol)
            and zero.top_outer
            and zero.btm_inner
        ):
            LOGGER.info("Determined polarisation: LA.")
            return Pol.LA, top_inner

        LOGGER.warning("Unable to determine polarisation. Defaulting to NONE.")
        return Pol.NONE, 0.0


class Apple2EnforceLHMoveController(
    Apple2Controller[PhaseAxesType], Generic[PhaseAxesType]
):
    """The latest Apple2 version allows unrestricted motor movement.
    However, because of the high forces involved in polarization changes,
    all movements must be performed using the Linear Horizontal (LH) mode.
    A look-up table must also be used to determine the highest energy that can
    be reached in LH mode.
    """

    def __init__(
        self,
        gap: UndulatorGap,
        phase: PhaseAxesType,
        gap_energy_motor_lut: EnergyMotorLookup,
        phase_energy_motor_lut: EnergyMotorLookup,
        inverse_gap_energy_motor_converter: EnergyMotorConvertor | None = None,
        maximum_gap_motor_position: float = MAXIMUM_GAP_MOTOR_POSITION,
        maximum_phase_motor_position: float = MAXIMUM_ROW_PHASE_MOTOR_POSITION,
        units: str = "eV",
        name: str = "",
    ) -> None:
        self.gap_energy_motor_lut = gap_energy_motor_lut
        self.phase_energy_motor_lut = phase_energy_motor_lut
        super().__init__(
            gap=gap,
            phase=phase,
            gap_energy_motor_converter=gap_energy_motor_lut.find_value_in_lookup_table,
            phase_energy_motor_converter=phase_energy_motor_lut.find_value_in_lookup_table,
            inverse_gap_energy_motor_converter=inverse_gap_energy_motor_converter,
            maximum_gap_motor_position=maximum_gap_motor_position,
            maximum_phase_motor_position=maximum_phase_motor_position,
            units=units,
            name=name,
        )

    def _get_apple2_value(self, gap: float, phase: float, pol: Pol) -> Apple2Val:
        apple2_val = Apple2Val(
            gap=gap,
            phase=Apple2PhasesVal(
                top_outer=phase,
                top_inner=0.0,
                btm_inner=phase,
                btm_outer=0.0,
            ),
        )
        LOGGER.info(f"Getting apple2 value for pol={pol}, gap={gap}, phase={phase}.")
        LOGGER.info(f"Apple2 motor values: {apple2_val}.")

        return apple2_val

    async def _set_pol(
        self,
        value: Pol,
    ) -> None:
        # I09/I21 require all polarisation change to go via LH.
        current_pol = await self.polarisation.user_readback.get_value()
        if current_pol == value:
            LOGGER.info(f"Polarisation already at {value}")
        else:
            target_energy = await self.energy.user_readback.get_value()
            if (value is not Pol.LH) and (current_pol is not Pol.LH):
                await self.polarisation.user_setpoint.set(Pol.LH)
                max_lh_energy = float(
                    self.gap_energy_motor_lut.lut.root[Pol.LH].max_energy
                )
                lh_setpoint = min(target_energy, max_lh_energy)
                LOGGER.info(f"Changing polarisation to {value} via {Pol.LH}")
                await self.energy.set(lh_setpoint)
            await self.polarisation.user_setpoint.set(value)
            await self.energy.set(target_energy)
