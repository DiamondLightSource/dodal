import importlib
import inspect
import pkgutil
from collections.abc import Generator, Iterable
from types import ModuleType
from typing import Any, get_args, get_origin, get_type_hints

from bluesky.utils import CustomPlanMetadata, Msg

from dodal import plan_stubs, plans
from dodal.common.types import PlanGenerator
from dodal.plans.scans import scan, spec_scan

"""Bluesky distinguishes between `plans`: complete experimental proceedures, which open
and close data collection runs, and which may be part of a larger plan that collect data
multiple times, but may also be run alone to collect data, and `plan_stubs`: which
do not create & complete data collection runs and are either isolated behaviours or
building blocks for plans.

In order to make it clearer when a MsgGenerator can be safely used without considering
the enclosing run (as opening a run whilst in a run without explicitly passing a RunID
is likely to cause both runs to fail), when it is required to manage a run and when
running a procedure will create data documents, we have adopted this standard.

We further impose other requirements on both plans and stubs exported from these modules
(and, for plans, any module below them)
to enable them to be exposed in UIs in a consistent way:
- They must have a docstring
- Plans must and Stubs may have an optional argument for metadata, named "md" as in
  bluesky.plans, typed as CustomPlanMetadata | None
- The metadata argument, where present, must be optional with a default of None
"""


def is_bluesky_plan_generator(func: Any) -> bool:
    try:
        return_type = get_type_hints(func).get("return") if callable(func) else None
    except TypeError:
        # get_type_hints fails on some objects (such as Union or Optional)
        return False
    # MsgGenerator, or MsgGenerator[T] for plans which return a value
    yield_and_send_types = get_args(return_type)[:2]
    return get_origin(return_type) is Generator and yield_and_send_types == (Msg, Any)


def get_exported_values(mod: ModuleType) -> Iterable[Any]:
    """Names in the module's __all__, or if it has none, things defined in the module
    itself rather than imported into it.
    """
    if hasattr(mod, "__all__"):
        return (getattr(mod, name) for name in mod.__all__)
    return (
        value
        for value in vars(mod).values()
        if getattr(value, "__module__", None) == mod.__name__
    )


def get_all_available_generators(mod: ModuleType) -> Iterable[PlanGenerator]:
    for value in get_exported_values(mod):
        if is_bluesky_plan_generator(value):
            yield value


def get_all_submodules(package: ModuleType) -> Iterable[ModuleType]:
    """The package itself and every module below it, at any depth."""
    yield package
    for module_info in pkgutil.walk_packages(
        package.__path__, prefix=f"{package.__name__}."
    ):
        yield importlib.import_module(module_info.name)


def get_all_available_generators_in_package(
    package: ModuleType,
) -> Iterable[PlanGenerator]:
    """Generators in the package or any module below it, each only once."""
    seen: set[int] = set()
    for module in get_all_submodules(package):
        for generator in get_all_available_generators(module):
            if id(generator) not in seen:
                seen.add(id(generator))
                yield generator


def assert_has_docstring(plan: PlanGenerator):
    assert plan.__doc__ is not None, f"'{plan.__name__}' has no docstring"


def assert_metadata_requirements(plan: PlanGenerator, signature: inspect.Signature):
    assert "md" in signature.parameters, f"'{plan.__name__}' does not allow metadata"
    md = signature.parameters["md"]
    assert md.annotation == CustomPlanMetadata | None, (
        f"'{plan.__name__}' metadata is not typed as CustomPlanMetadata | None"
    )
    assert md.default is None, f"'{plan.__name__}' metadata default is not None"


def test_plans_in_subpackages_are_found():
    found = set(get_all_available_generators_in_package(plans))
    # spec_scan is defined in dodal, scan is re-exported from bluesky.plans
    assert {spec_scan, scan} <= found


def test_plans_comply():
    for plan in get_all_available_generators_in_package(plans):
        signature = inspect.Signature.from_callable(plan)
        assert_has_docstring(plan)
        assert_metadata_requirements(plan, signature)


def test_stubs_comply():
    for stub in get_all_available_generators(plan_stubs):
        signature = inspect.Signature.from_callable(stub)
        assert_has_docstring(stub)
        if "md" in signature.parameters:
            assert_metadata_requirements(stub, signature)
