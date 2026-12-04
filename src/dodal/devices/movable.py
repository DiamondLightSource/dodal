import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import cached_property
from typing import Generic

from ophyd_async.core import (
    DeviceMock,
    MovableLogic,
    SignalDatatypeT,
    SignalR,
    SignalRW,
    StandardMovable,
    StandardReadable,
    StandardReadableFormat,
    TimeoutCalculator,
    default_mock_class,
    set_and_wait_for_other_value,
)


@dataclass
class MovableWithToleranceLogic(MovableLogic[float]):
    """Movable logic that completes once the readback is within a configured tolerance."""

    tolerance: SignalR[float]

    async def move(self, new_position: float, timeout: TimeoutCalculator) -> None:
        tolerance = await self.tolerance.get_value()
        await set_and_wait_for_other_value(
            self.setpoint,
            new_position,
            self.readback,
            lambda current_position: is_within_tolerance(
                new_position, current_position, tolerance
            ),
            timeout=timeout(),
        )


def is_within_tolerance(setpoint: float, readback: float, tolerance: float) -> bool:
    """Return whether the readback is within the specified tolerance of the setpoint."""
    return abs(setpoint - readback) < abs(tolerance)


@dataclass
class CallbackMovableLogic(MovableLogic[SignalDatatypeT]):
    """Movable logic that delegates the move to an async callback.

    The callback is responsible for doing the move and for updating the setpoint
    signal. The whole callback is bounded by ``move_timeout`` (``None`` means no
    timeout), unless an explicit timeout is passed to ``set``.
    """

    move_callback: Callable[[SignalDatatypeT], Awaitable[None]]
    move_timeout: float | None = None

    async def calculate_timeout(
        self, old_position: SignalDatatypeT, new_position: SignalDatatypeT
    ) -> float | None:
        return self.move_timeout

    async def move(
        self, new_position: SignalDatatypeT, timeout: TimeoutCalculator
    ) -> None:
        await asyncio.wait_for(self.move_callback(new_position), timeout=timeout())


# The readback is usually a derived signal so cannot be driven by the default
# InstantMovableMock.
@default_mock_class(DeviceMock)
class CallbackMovable(
    StandardMovable[SignalDatatypeT], StandardReadable, Generic[SignalDatatypeT]
):
    """A StandardMovable whose motion is performed by an async callback.

    Useful for exposing a value that is calculated from, and moved via, other
    devices (e.g. an insertion device energy) as a standard movable with a
    setpoint and readback.

    Args:
        user_setpoint: Signal holding the last requested position.
        user_readback: Signal giving the current position. This is renamed to the
            name of this device when it is read.
        move_callback: Async callable that performs the move to a new position.
        move_timeout: Default timeout for a move, ``None`` for no timeout.
        name: Name of the device.
    """

    def __init__(
        self,
        user_setpoint: SignalRW[SignalDatatypeT],
        user_readback: SignalR[SignalDatatypeT],
        move_callback: Callable[[SignalDatatypeT], Awaitable[None]],
        move_timeout: float | None = None,
        name: str = "",
    ) -> None:
        self.user_setpoint = user_setpoint
        with self.add_children_as_readables(StandardReadableFormat.HINTED_SIGNAL):
            self.user_readback = user_readback
        self._move_callback = move_callback
        self._move_timeout = move_timeout
        super().__init__(name=name)

    @cached_property
    def movable_logic(self) -> CallbackMovableLogic[SignalDatatypeT]:
        return CallbackMovableLogic(
            setpoint=self.user_setpoint,
            readback=self.user_readback,
            move_callback=self._move_callback,
            move_timeout=self._move_timeout,
        )
