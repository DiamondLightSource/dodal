from collections.abc import Mapping

import pytest
from bluesky.plans import count
from bluesky.run_engine import RunEngine
from ophyd_async.core import get_mock_put, init_devices, set_mock_value

from dodal.devices.beamlines.i10 import I10Diagnostic5ADet
from dodal.devices.scaler_card import CountMode


@pytest.fixture
async def d5a() -> I10Diagnostic5ADet:
    async with init_devices(mock=True):
        d5a = I10Diagnostic5ADet("BLXX-DI-")
    set_mock_value(d5a.scaler.integration_time, 1)
    for channel in [d5a.det.channel.drain, d5a.det.channel.diode]:
        set_mock_value(channel.auto_mode, False)
    return d5a


async def test_d5a_count_reads_both_channels_with_one_card_count(
    run_engine: RunEngine,
    run_engine_documents: Mapping[str, list[dict]],
    d5a: I10Diagnostic5ADet,
):
    run_engine(count([d5a.det]))

    assert sorted(run_engine_documents["event"][0]["data"]) == [
        "d5a-det-channel-diode-current",
        "d5a-det-channel-drain-current",
    ]
    get_mock_put(d5a.scaler.start_count).assert_called_once_with(True)


async def test_d5a_count_sets_card_mode_via_root_device_staging(
    run_engine: RunEngine, d5a: I10Diagnostic5ADet
):
    run_engine(count([d5a.det]))

    assert [c.args[0] for c in get_mock_put(d5a.scaler.mode).call_args_list] == [
        CountMode.ONE_SHOT,
        CountMode.AUTO,
    ]
