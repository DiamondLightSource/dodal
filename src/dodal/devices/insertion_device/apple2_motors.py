from dataclasses import dataclass

from ophyd_async.core import (
    DeviceMock,
    SignalRW,
    callback_on_mock_put,
    derived_signal_rw,
    set_mock_value,
)
from ophyd_async.epics.motor import Motor, MotorFlyableMovableLogic

from dodal.log import LOGGER


class UnstoppableInstantMotorMock(DeviceMock[Motor]):
    """Instant-move mock for motors that have no ``motor_stop`` signal.

    Same as ``ophyd_async.epics.motor.InstantMotorMock`` except it does not hook
    ``motor_stop``, which unstoppable motors delete.
    """

    async def connect(self, device: Motor) -> None:
        set_mock_value(device.velocity, 1000)  # Prevent ZeroDivisionError
        set_mock_value(device.max_velocity, 1000)  # Prevent ZeroDivisionError
        set_mock_value(device.motor_done_move, 1)

        def _instant_move(value):
            set_mock_value(device.motor_done_move, 0)
            set_mock_value(device.user_readback, value)
            set_mock_value(device.motor_done_move, 1)

        callback_on_mock_put(device.user_setpoint, _instant_move)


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

    async def ensure_stopped(self):
        LOGGER.warning(f"Stopping {self.readback.name} is not supported.")
