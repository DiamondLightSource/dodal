from dataclasses import dataclass
from typing import TypeVar

from ophyd_async.core import (
    DeviceMock,
    SignalRW,
    default_mock_class,
    derived_signal_rw,
    set_mock_value,
)
from ophyd_async.epics.motor import Motor, MotorFlyableMovableLogic

from dodal.log import LOGGER

MotorStringSetpointT = TypeVar("MotorStringSetpointT", bound="MotorStringSetpoint")


class MotorStringSetpointMock(DeviceMock[MotorStringSetpointT]):
    """Mock with sensible motor defaults and a valid string setpoint, so that the
    float setpoint can be read.

    Unlike `InstantMotorMock`, writing the setpoint does not move the readback, as
    undulator motors only move when the undulator is told to move. See
    `UndulatorGatedMock`.
    """

    async def connect(self, device: MotorStringSetpointT) -> None:
        await super().connect(device)
        set_mock_value(device.velocity, 1000)  # Prevent ZeroDivisionError
        set_mock_value(device.max_velocity, 1000)
        set_mock_value(device.motor_done_move, 1)
        set_mock_value(device.user_setpoint_str, "0.0")


@default_mock_class(MotorStringSetpointMock)
class MotorStringSetpoint(Motor):
    """Create a float interface for an string-valued setpoint PV Motor.

    Undulator motors expose their setpoint PV as a string rather than a numeric
    value. This helper creates both the underlying string signal and a derived
    float signal that transparently converts between ``float`` values used by
    clients and the string representation required by the IOC.
    """

    user_setpoint_str: SignalRW[str]

    def __init__(self, prefix: str, name: str = ""):
        super().__init__(prefix, name)
        self.user_setpoint = derived_signal_rw(
            self._read_user_setpoint,
            self._set_user_setpoint,
            setpoint=self.user_setpoint_str,
        )

    async def _set_user_setpoint(self, value: float) -> None:
        await self.user_setpoint_str.set(str(value))

    def _read_user_setpoint(self, setpoint: str) -> float:
        return float(setpoint)


@dataclass
class UnstoppableMotorFlyableMoveLogic(MotorFlyableMovableLogic):
    """Motor move logic for motors that cannot be stopped."""

    async def stop(self):
        LOGGER.warning(f"Stopping {self.readback.name} is not supported.")
