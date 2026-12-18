import math
from typing import Any, Final

import pytest

from dodal.devices.beamlines.i19.transmission.attenuation_budget import (
    AttenuationBudget,
)


@pytest.mark.parametrize(
    "attenuation_bn, energy_kev",
    [(1357.924, 12.345), (678, 8.131), (1005.43, 21), (906, 14)],
)
def test_that_attenuation_budget_can_be_instantiated_from_its_elements(
    attenuation_bn: float | int, energy_kev: float | int
) -> None:
    b = AttenuationBudget(residual_attenuation_bn=attenuation_bn, energy_kev=energy_kev)
    assert isinstance(b, AttenuationBudget)


@pytest.mark.parametrize(
    "energy_kev", [13.5794, 12.345, 6.78, 8.131, 10.0543, 21, 9, 14]
)
def test_that_attenuation_budget_can_be_instantiated_at_full_transmission(
    energy_kev: float | int,
) -> None:
    t = AttenuationBudget.transparently_not_attenuating(energy_kev=energy_kev)
    assert isinstance(t, AttenuationBudget)


@pytest.mark.parametrize(
    "attenuation_bn, energy_kev",
    [(1357.924, 12.345), (678, 8.131), (1005.43, 21), (906, 14)],
)
def test_that_attenuation_budget_is_equal_to_itself(
    attenuation_bn: float | int, energy_kev: float | int
) -> None:
    b = AttenuationBudget(residual_attenuation_bn=attenuation_bn, energy_kev=energy_kev)
    assert b is b
    assert b == b


@pytest.mark.parametrize(
    "attenuation_bn, energy_kev",
    [(1357.924, 12.345), (678, 8.131), (1005.43, 21), (906, 14)],
)
def test_that_attenuation_budget_is_equal_to_another_with_same_values(
    attenuation_bn: float | int, energy_kev: float | int
) -> None:
    b = AttenuationBudget(residual_attenuation_bn=attenuation_bn, energy_kev=energy_kev)
    c = AttenuationBudget(residual_attenuation_bn=attenuation_bn, energy_kev=energy_kev)
    assert b is not c
    assert b == c


@pytest.mark.parametrize(
    "attenuation_bn, energy_kev",
    [(1357.924, 12.345), (678, 8.131), (1005.43, 21), (906, 14)],
)
def test_that_attenuation_budget_is_unequal_where_attenuation_differs(
    attenuation_bn: float | int, energy_kev: float | int
) -> None:
    greater_attenuation_bn = 168.2 + attenuation_bn

    a = AttenuationBudget(residual_attenuation_bn=attenuation_bn, energy_kev=energy_kev)
    b = AttenuationBudget(
        residual_attenuation_bn=greater_attenuation_bn, energy_kev=energy_kev
    )
    assert a is not b
    assert a != b


@pytest.mark.parametrize(
    "attenuation_bn, energy_kev",
    [(1357.924, 12.345), (678, 8.131), (1005.43, 21), (906, 14)],
)
def test_that_attenuation_budget_is_unequal_where_energy_differs(
    attenuation_bn: float | int, energy_kev: float | int
) -> None:
    a_different_energy_kev: float = energy_kev + 5741.5
    assert AttenuationBudget(
        residual_attenuation_bn=attenuation_bn, energy_kev=energy_kev
    ) != AttenuationBudget(
        residual_attenuation_bn=attenuation_bn, energy_kev=a_different_energy_kev
    )


@pytest.mark.parametrize(
    "hypothetical_filter_attenuation_bn", [256.4, 812.8, 1278.339, 2459.043, 4051.2]
)
def test_attenuation_budget_can_be_attritted(
    hypothetical_filter_attenuation_bn,
) -> None:
    example_energy_kev = 6.712
    demand_record = AttenuationBudget(
        residual_attenuation_bn=4051.2, energy_kev=example_energy_kev
    )
    remainder = demand_record.attrit_by(hypothetical_filter_attenuation_bn)
    assert isinstance(remainder, AttenuationBudget)


# inauspicious path tests below


@pytest.mark.parametrize(
    "optical_gain_as_negative_attenuation", [-0.005, -2, -2060, -math.e, -713.5]
)
def test_attenuation_budget_cannot_be_instantiated_with_neg_attenuation(
    optical_gain_as_negative_attenuation: float,
) -> None:
    an_energy_kev = 8.3113

    with pytest.raises(ValueError):
        AttenuationBudget(
            residual_attenuation_bn=optical_gain_as_negative_attenuation,
            energy_kev=an_energy_kev,
        )


@pytest.mark.parametrize(
    "unphysical_kev",
    [
        0,
        -12,
        -17.3045,
        -math.pi,
    ],
)
def test_attenuation_budget_cannot_be_instantiated_with_unphysical_energy(
    unphysical_kev: float,
) -> None:
    attenuation_bn = 256.408

    with pytest.raises(ValueError):
        AttenuationBudget(
            residual_attenuation_bn=attenuation_bn, energy_kev=unphysical_kev
        )


NON_NUMERICALS: Final[tuple[Any, ...]] = (
    "1.5",
    "8",
    math.sin,
    True,
    False,
    None,
    KeyError(),
    object(),
    "Hello",
    {},
    [],
    (),
)


@pytest.mark.parametrize("non_numerical_attenuation", NON_NUMERICALS)
def test_that_error_raised_when_attenuation_budget_fails_to_be_instantiated_with_non_numerical_attenuation(
    non_numerical_attenuation: Any,
) -> None:
    an_energy_kev = 24.8177

    with pytest.raises(TypeError):
        AttenuationBudget(
            residual_attenuation_bn=non_numerical_attenuation, energy_kev=an_energy_kev
        )


OTHER_TYPES: Final[tuple[Any, ...]] = (
    "1.5",
    "8",
    -6,
    12,
    14.0224525,
    -123.214,
    0xA4,
    None,
    math.tan,
    True,
    False,
    KeyError(),
    object(),
    "Hello",
    {},
    [],
    (),
)


@pytest.mark.parametrize("any_old_object", OTHER_TYPES)
@pytest.mark.parametrize(
    "attenuation_bn, energy_kev",
    [(1357.924, 12.345), (678, 8.131), (1005.43, 21), (906, 14)],
)
def test_that_attenuation_budget_is_unequal_to_other_types_of_object(
    any_old_object: Any, attenuation_bn: float | int, energy_kev: float | int
) -> None:
    a = AttenuationBudget(residual_attenuation_bn=attenuation_bn, energy_kev=energy_kev)
    assert a is not any_old_object
    assert a != any_old_object


@pytest.mark.parametrize("non_numerical_energy", NON_NUMERICALS)
def test_that_error_raised_when_attenuation_budget_fails_to_be_instantiated_with_non_numerical_energy(
    non_numerical_energy: Any,
) -> None:
    an_attenuation_bn = 256.408

    with pytest.raises(TypeError):
        AttenuationBudget(
            residual_attenuation_bn=an_attenuation_bn, energy_kev=non_numerical_energy
        )


@pytest.mark.parametrize(
    "hypothetical_filter_attenuation_bn", [1256.4, 1812.8, 2278.339, 3459.043, 5051.2]
)
def test_that_attenuation_budget_cannot_be_validly_reduced_by_a_larger_attenuation(
    hypothetical_filter_attenuation_bn,
) -> None:
    example_energy_kev = 18.56
    demand_record = AttenuationBudget(
        residual_attenuation_bn=451.2, energy_kev=example_energy_kev
    )
    with pytest.raises(ValueError):
        # filter attenuation exceeds demand
        _overcooked_residual = demand_record.attrit_by(
            hypothetical_filter_attenuation_bn
        )
