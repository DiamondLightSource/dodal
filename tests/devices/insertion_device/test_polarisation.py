from unittest.mock import AsyncMock

from bluesky.protocols import Location
from ophyd_async.core import set_mock_value

from dodal.devices.insertion_device import Pol
from tests.devices.insertion_device.conftest import DummyApple2Controller

pytest_plugins = ["dodal.testing.fixtures.devices.apple2"]


async def test_polarisation_set_changes_setpoint_and_moves_via_energy(
    mock_id_controller: DummyApple2Controller,
):
    await mock_id_controller.energy.user_setpoint.set(500.0)
    mock_id_controller._set_motors_from_energy_and_polarisation = AsyncMock()

    await mock_id_controller.polarisation.set(Pol.PC)

    assert await mock_id_controller.polarisation.user_setpoint.get_value() == Pol.PC
    mock_id_controller._set_motors_from_energy_and_polarisation.assert_awaited_once_with(
        500.0, Pol.PC
    )


async def test_insertion_device_polarisation_locate(
    mock_id_controller: DummyApple2Controller,
):
    set_mock_value(mock_id_controller.gap.user_readback, 20.0)
    await mock_id_controller.polarisation.user_setpoint.set(Pol.LH)
    location = await mock_id_controller.polarisation.locate()
    assert location == Location(setpoint=Pol.LH, readback=Pol.LH)


async def test_insertion_device_polarisation_reads_with_device_name(
    mock_id_controller: DummyApple2Controller,
):
    set_mock_value(mock_id_controller.gap.user_readback, 20.0)
    reading = await mock_id_controller.polarisation.read()
    name = mock_id_controller.polarisation.name
    assert name == f"{mock_id_controller.name}-polarisation"
    assert reading[name]["value"] == Pol.LH


async def test_polarisation_readback_is_none_when_gap_open(
    mock_id_controller: DummyApple2Controller,
):
    set_mock_value(
        mock_id_controller.gap.user_readback,
        mock_id_controller.maximum_gap_motor_position + 1,
    )
    assert await mock_id_controller.polarisation.user_readback.get_value() == Pol.NONE
