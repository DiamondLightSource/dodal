from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from ophyd.sim import NullStatus
from ophyd.status import Status
from ophyd.utils.errors import StatusTimeoutError, WaitTimeoutError
from ophyd_async.core import AsyncStatus, get_mock_put, set_mock_value

from dodal.devices.util.epics_util import SetWhenEnabled, run_functions_without_blocking
from dodal.log import LOGGER, GELFTCPHandler, logging, set_up_all_logging_handlers
from dodal.utils import BeamlinePrefix


class StatusError(Exception):
    pass


def discard_status(status: Status):
    try:
        status.wait(0.1)
    except BaseException:
        pass


def reset_logs():
    old_handlers = list(LOGGER.handlers)
    for handler in old_handlers:
        handler.close()
        LOGGER.removeHandler(handler)

    mock_graylog_handler_class = MagicMock(spec=GELFTCPHandler)
    mock_graylog_handler_class.return_value.level = logging.DEBUG
    with patch("dodal.log.GELFTCPHandler", mock_graylog_handler_class):
        set_up_all_logging_handlers(LOGGER, Path("./tmp/dev"), "dodal.log", True, 10000)
    return mock_graylog_handler_class


def get_bad_status():
    status = Status(obj="Dodal test utils - get bad status")
    status.set_exception(StatusError())
    return status


def get_hanging_status():
    status = Status(obj="Dodal test utils - get hanging status")
    return status


def test_run_functions_without_blocking_errors_on_invalid_func():
    def bad_func():
        return 5

    with pytest.raises(ValueError):
        run_functions_without_blocking([bad_func], 5)  # type: ignore


def test_full_status_gives_error_if_intermediate_status_fails():
    full_status = run_functions_without_blocking([get_bad_status], 5)
    error = full_status.exception()
    assert error is not None


def test_check_call_back_error_gives_correct_error():
    LOGGER.error = MagicMock()
    with pytest.raises(StatusError):
        returned_status = run_functions_without_blocking([get_bad_status])
        returned_status.wait(0.1)

        assert isinstance(returned_status.exception(), StatusError)

    LOGGER.error.assert_called()


def test_wrap_function_callback():
    dummy_func = MagicMock(return_value=Status())
    returned_status = run_functions_without_blocking([lambda: NullStatus(), dummy_func])
    discard_status(returned_status)
    dummy_func.assert_called_once()


def test_wrap_function_callback_errors_on_wrong_return_type(caplog):
    reset_logs()

    def get_good_status():
        status = Status(obj="Dodal test utils - get good status", timeout=0.1)
        status.set_finished()
        return status

    dummy_func = MagicMock(return_value=3)
    returned_status = run_functions_without_blocking(
        [lambda: get_good_status(), dummy_func], timeout=0.05
    )
    with pytest.raises(StatusTimeoutError):
        returned_status.wait(0.2)
    assert returned_status.done is True
    assert returned_status.success is False

    dummy_func.assert_called_once()

    assert "does not return a Status" in caplog.text


def test_status_points_to_provided_device_object():
    expected_obj = MagicMock()
    returned_status = run_functions_without_blocking(
        [NullStatus], associated_obj=expected_obj
    )
    returned_status.wait(0.1)
    assert returned_status.obj == expected_obj


async def test_given_disp_high_when_set_SetWhenEnabled_then_proc_not_set_until_disp_low():  # noqa: N802
    device: SetWhenEnabled = SetWhenEnabled("", name="test")
    await device.connect(True)
    set_mock_value(device.disp, 1)
    proc_mock = get_mock_put(device.proc)
    proc_mock.return_value = NullStatus()
    status: AsyncStatus = device.set(1)
    assert not status.done
    proc_mock.assert_not_called()
    set_mock_value(device.disp, 0)

    await status
    proc_mock.assert_called_once()
    assert status.success


def test_if_one_status_errors_then_later_functions_not_called():
    tester = MagicMock(return_value=NullStatus())
    status_calls = [
        NullStatus,
        NullStatus,
        get_bad_status,
        NullStatus,
        tester,
    ]
    returned_status = run_functions_without_blocking(
        status_calls, associated_obj=MagicMock()
    )
    with pytest.raises(StatusError):
        returned_status.wait(0.1)
    assert returned_status.done
    tester.assert_not_called()


def test_if_one_status_pending_then_later_functions_not_called():
    tester = MagicMock(return_value=NullStatus())
    pending_status = Status()
    status_calls = [
        NullStatus,
        NullStatus,
        lambda: pending_status,
        NullStatus,
        tester,
    ]
    returned_status = run_functions_without_blocking(
        status_calls, associated_obj=MagicMock()
    )
    with pytest.raises(WaitTimeoutError):
        returned_status.wait(0.1)
    tester.assert_not_called()
    pending_status.set_exception(StatusError)
    with pytest.raises(StatusError):
        returned_status.wait(0.1)
    tester.assert_not_called()


@pytest.mark.parametrize(
    "ixx, suffix, expected_beamline_suffix, expected_beamline_prefix,"
    "expected_insertion_prefix, expected_frontend_prefix",
    [
        ("i05", None, "I", "BL05I", "SR05I", "FE05I"),
        ("i05-1", None, "J", "BL05J", "SR05J", "FE05J"),
        ("k07", None, "K", "BL07K", "SR07K", "FE07K"),
        ("b07", None, "B", "BL07B", "SR07B", "FE07B"),
        ("b07-1", None, "C", "BL07C", "SR07C", "FE07C"),
        ("i13-2", None, "I", "BL13I", "SR13I", "FE13I"),
        ("i19-optics", None, "I", "BL19I", "SR19I", "FE19I"),
        ("i09-1", "I", "I", "BL09I", "SR09I", "FE09I"),
        ("b07", "I", "I", "BL07I", "SR07I", "FE07I"),
        ("b07", "J", "J", "BL07J", "SR07J", "FE07J"),
        ("i07", "K", "K", "BL07K", "SR07K", "FE07K"),
        ("b07-1", "I", "I", "BL07I", "SR07I", "FE07I"),
        ("b07-1", "J", "J", "BL07J", "SR07J", "FE07J"),
        ("b07-1", "C", "C", "BL07C", "SR07C", "FE07C"),
    ],
)
def test_beamline_prefix(
    ixx,
    suffix,
    expected_beamline_suffix,
    expected_beamline_prefix,
    expected_insertion_prefix,
    expected_frontend_prefix,
):
    blp = BeamlinePrefix(ixx, suffix)
    assert blp.suffix == expected_beamline_suffix
    assert blp.beamline_prefix == expected_beamline_prefix
    assert blp.insertion_prefix == expected_insertion_prefix
    assert blp.frontend_prefix == expected_frontend_prefix
