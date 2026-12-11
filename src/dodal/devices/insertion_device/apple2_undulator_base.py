import abc
import asyncio
from abc import abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from ophyd_async.core import (
    DEFAULT_TIMEOUT,
    Device,
    DeviceMock,
    SignalR,
    SignalW,
    TimeoutCalculator,
    callback_on_mock_put,
    default_mock_class,
    set_mock_value,
    wait_for_value,
)

from dodal.common.enums import EnabledDisabledUpper
from dodal.devices.insertion_device.apple2_motors import (
    MotorStringSetpoint,
    MotorStringSetpointMock,
    UnstoppableMotorFlyableMoveLogic,
)
from dodal.devices.insertion_device.enum import UndulatorGateStatus

T = TypeVar("T")

MAXIMUM_MOVE_TIME = 550  # There is no useful movements take longer than this.


def estimate_motor_timeout(setpoint: float, readback: float, velocity: float):
    return abs((setpoint - readback) * 2.0 / velocity) + DEFAULT_TIMEOUT


async def estimate_motor_timeout_from_signals(
    setpoint: SignalR[float], readback: SignalR[float], velocity: SignalR[float]
) -> float:
    setpoint_val, readback_val, velocity_val = await asyncio.gather(
        setpoint.get_value(), readback.get_value(), velocity.get_value()
    )
    return estimate_motor_timeout(setpoint_val, readback_val, velocity_val)


async def undulator_check_move(
    status: SignalR[EnabledDisabledUpper], gate: SignalR[UndulatorGateStatus]
) -> None:
    """Verify that an undulator is able to accept a move request.

    Raises:
        RuntimeError: If the undulator is disabled or already moving.
    """
    status_val, gate_val = await asyncio.gather(status.get_value(), gate.get_value())
    if status_val is EnabledDisabledUpper.DISABLED:
        raise RuntimeError(f"{status.name} is DISABLED and cannot move.")
    if gate_val is UndulatorGateStatus.OPEN:
        raise RuntimeError(f"{gate.name} is already in motion.")


async def set_move_and_wait_for_gate(
    gate: SignalR[UndulatorGateStatus], set_move: SignalW[int], timeout: float | None
):
    await set_move.set(value=1, timeout=timeout)
    await wait_for_value(gate, UndulatorGateStatus.CLOSE, timeout=timeout)


@dataclass
class UndulatorGatedMoveLogic(UnstoppableMotorFlyableMoveLogic):
    """Move logic for a single undulator motor that uses gated motion.

    Writing the setpoint does not move the motor. The move is started by writing to
    ``set_move`` and is complete when the ``gate`` closes. Moves are refused if the
    undulator is disabled or already moving.
    """

    gate: SignalR[UndulatorGateStatus]
    status: SignalR[EnabledDisabledUpper]
    set_move: SignalW[int]

    async def calculate_timeout(
        self, old_position: float, new_position: float
    ) -> float:
        velocity = await self.velocity.get_value()
        return estimate_motor_timeout(new_position, old_position, velocity)

    async def check_move(self, new_position: float) -> None:
        await undulator_check_move(self.status, self.gate)
        # Check motor is within limits
        await super().check_move(new_position)

    async def move(self, new_position: float, timeout: TimeoutCalculator) -> None:
        await self.setpoint.set(new_position, timeout=timeout())
        await set_move_and_wait_for_gate(self.gate, self.set_move, timeout())


class UndulatorBase(Device, Generic[T]):
    """Base class for Apple2 undulator devices that use gated motion.

    Demand positions are written first. Nothing moves until ``set_move`` is written
    to, and the move is complete when the ``gate`` closes. Moves are refused if the
    undulator is disabled or the gate is already open.

    Subclasses implement writing demand positions and estimating move timeouts, so
    that several of them can be moved at the same time by writing all the demand
    positions and then triggering the move.

    Attributes:
        gate: Read-only signal indicating whether the undulator is moving.
        status: Read-only signal indicating whether the undulator is enabled.
        set_move: Signal used to trigger motion after demands have been written.
    """

    gate: SignalR[UndulatorGateStatus]
    status: SignalR[EnabledDisabledUpper]
    set_move: SignalW[int]

    @abc.abstractmethod
    async def set_demand_positions(self, value: T) -> None:
        """Set the demand positions on the device without actually hitting move."""

    @abc.abstractmethod
    async def check_value(self, value: T) -> None:
        """Check the new position is valid."""

    @abc.abstractmethod
    async def get_timeout(self) -> float | None:
        """Get the timeout for the move based on an estimate of how long it will take."""


UndulatorBaseT = TypeVar("UndulatorBaseT", bound=UndulatorBase)


class UndulatorGatedMock(DeviceMock[UndulatorBaseT]):
    """Default mock for an UndulatorBase.

    It leaves the undulator enabled and ready to move, and simulates its gated
    motion: when ``set_move`` is written to, the gate opens, the readback of each of
    `gated_motors` moves to its setpoint, then the gate closes. This all happens
    before the put to ``set_move`` completes, so anything waiting for the gate to
    close afterwards returns straight away.

    Subclasses must implement `gated_motors`. Tests can replace the simulated motion
    by calling `callback_on_mock_put` on ``set_move`` (e.g. to simulate a gate that
    never closes), as a signal only has one put callback.
    """

    @abstractmethod
    def gated_motors(self, device: UndulatorBaseT) -> Sequence[MotorStringSetpoint]:
        """The motors that move when the undulator is told to move."""

    async def connect(self, device: UndulatorBaseT) -> None:
        await super().connect(device)
        set_mock_value(device.gate, UndulatorGateStatus.CLOSE)
        set_mock_value(device.status, EnabledDisabledUpper.ENABLED)
        motors = self.gated_motors(device)

        async def _move(value: int) -> None:
            if not value:
                return
            set_mock_value(device.gate, UndulatorGateStatus.OPEN)
            for motor in motors:
                setpoint = await motor.user_setpoint.get_value()
                set_mock_value(motor.user_readback, setpoint)
            set_mock_value(device.gate, UndulatorGateStatus.CLOSE)

        callback_on_mock_put(device.set_move, _move)


class UndulatorGatedMotorMock(
    UndulatorGatedMock["GatedUndulatorMotor"],
    MotorStringSetpointMock["GatedUndulatorMotor"],
):
    """Default mock for a single motor that uses gated motion, e.g. the gap."""

    def gated_motors(
        self, device: "GatedUndulatorMotor"
    ) -> Sequence[MotorStringSetpoint]:
        return [device]


@default_mock_class(UndulatorGatedMotorMock)
class GatedUndulatorMotor(MotorStringSetpoint, UndulatorBase[float]):
    """A single undulator motor that moves using gated motion, e.g. the gap."""

    async def set_demand_positions(self, value: float) -> None:
        await self.user_setpoint.set(value)

    async def get_timeout(self) -> float:
        return await estimate_motor_timeout_from_signals(
            self.user_setpoint, self.user_readback, self.velocity
        )
