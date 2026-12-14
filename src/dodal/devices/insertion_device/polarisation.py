from collections.abc import Awaitable, Callable

from ophyd_async.core import derived_signal_r, soft_signal_rw

from dodal.devices.insertion_device.apple2_undulator_gap import UndulatorGap
from dodal.devices.insertion_device.apple2_undulator_phase_axes import (
    UndulatorLockedPhaseAxes,
    UndulatorPhaseAxes,
)
from dodal.devices.insertion_device.enum import Pol
from dodal.devices.movable import CallbackMovable


class InsertionDevicePolarisation(CallbackMovable[Pol]):
    """Apple2 ID polarisation as a standard movable.

    The setpoint holds the requested polarisation. The readback is determined from
    the gap and phase motor positions by ``read_polarisation``. This is needed
    because some polarisations (e.g. LH3) cannot be distinguished in hardware.

    Args:
        read_polarisation: Function to determine the polarisation. It is called with
            keyword arguments ``pol`` (the setpoint), ``top_outer``, ``top_inner``,
            ``btm_inner``, ``btm_outer`` and ``gap``. For locked phase axes,
            ``top_inner`` and ``btm_outer`` are always 0.
        move_callback: Async callable that moves the ID to a new polarisation.
        gap (UndulatorGap): The undulator gap motor.
        phase (UndulatorLockedPhaseAxes): The undulator phase axes.
        move_timeout (float | None, optional): Timeout for a polarisation change. The
            default is None as a change may involve multiple energy moves, each of
            which has its own timeout.
        name (str, optional): Name of the device.
    """

    def __init__(
        self,
        read_polarisation: Callable[..., Pol],
        move_callback: Callable[[Pol], Awaitable[None]],
        gap: UndulatorGap,
        phase: UndulatorLockedPhaseAxes,
        move_timeout: float | None = None,
        name: str = "",
    ) -> None:
        # For unlocked phase axes, use top_inner and btm_outer readbacks. Locked phase
        # axes do not have these, so use zero value constants instead.
        if isinstance(phase, UndulatorPhaseAxes):
            top_inner = phase.top_inner.user_readback
            btm_outer = phase.btm_outer.user_readback
        else:
            top_inner = btm_outer = 0.0

        user_setpoint = soft_signal_rw(Pol, initial_value=Pol.NONE)
        user_readback = derived_signal_r(
            read_polarisation,
            pol=user_setpoint,
            top_outer=phase.top_outer.user_readback,
            top_inner=top_inner,
            btm_inner=phase.btm_inner.user_readback,
            btm_outer=btm_outer,
            gap=gap.user_readback,
        )
        super().__init__(
            user_setpoint=user_setpoint,
            user_readback=user_readback,
            move_callback=move_callback,
            move_timeout=move_timeout,
            name=name,
        )
