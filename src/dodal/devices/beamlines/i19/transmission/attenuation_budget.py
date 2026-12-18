from dataclasses import dataclass
from numbers import Real
from typing import Any

from dodal.common.general_maths.transmission_interconversion import (
    CANONICAL_NON_ABSORPTION,
)


@dataclass(frozen=True)
class AttenuationBudget:
    """Immutable transmission system logarithmic attenuation demand - or remaining residual thereof.

    Attributes:
        residual_attenuation_bn: The remaining unallocated absorption which still needs to be allocated.
        energy_kev: The x-ray energy, at which attenuation is calculated for each absorber.

    Note: A budget instance will generate a daughter instance with reduced residal,
    if a subtraction is made via the attrit_by method.
    """

    residual_attenuation_bn: float
    energy_kev: float

    def __post_init__(self) -> None:
        self._validate_arguments_by_type()
        self._validate_arguments_by_range()

    def _validate_arguments_by_type(self):
        for name, value, expectation in [
            ("attenuation_bn", self.residual_attenuation_bn, "zero or positive"),
            ("energy_kev", self.energy_kev, "non-zero positive"),
        ]:
            if isinstance(value, bool) or not isinstance(value, Real):
                forbidden_type = type(value)
                raise TypeError(
                    f"Record field {name} should be a real {expectation} number, received instead {value} of impermissible type {forbidden_type}."
                )

    def _validate_arguments_by_range(self):
        if self.residual_attenuation_bn < CANONICAL_NON_ABSORPTION:
            raise ValueError(
                f"Invalidly initialised with {self.residual_attenuation_bn} Bn. Any attenuation in logarithmic Barnett Units cannot be less than {CANONICAL_NON_ABSORPTION}."
            )
        if not self.energy_kev > 0:
            raise ValueError(
                f"Invalidly initialised with {self.energy_kev} keV.  Photon energy must be a positive number."
            )

    def _has_equal_residual(self, *, other: "AttenuationBudget") -> bool:
        return self.residual_attenuation_bn == other.residual_attenuation_bn

    def _is_for_same_energy(self, *, other: "AttenuationBudget") -> bool:
        return self.energy_kev == other.energy_kev

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, AttenuationBudget):
            return NotImplemented
        return self._has_equal_residual(other=other) and self._is_for_same_energy(
            other=other
        )

    def attrit_by(self, subtraction: float) -> "AttenuationBudget":
        """Produces copy of this budget with a reduced residual.

        Note: This will only permit reductions down to the CANONICAL_NON_ABSORPTION level.
        Any deeper reduction will raise a ValueError (via instantiation validators).
        """
        reduced_bn = self.residual_attenuation_bn - subtraction
        # relies on constructor validation to raise errors if the
        return AttenuationBudget(
            residual_attenuation_bn=reduced_bn, energy_kev=self.energy_kev
        )

    @classmethod
    def transparently_not_attenuating(cls, *, energy_kev: float) -> "AttenuationBudget":
        """Factory method for a fully transparent (non-attenuating) state at a given energy."""
        return cls(
            residual_attenuation_bn=CANONICAL_NON_ABSORPTION, energy_kev=energy_kev
        )
