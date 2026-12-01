from unittest.mock import MagicMock

from ophyd_async.core import get_mock_put, init_devices
from ophyd_async.epics.adcore import ADWriterFactory

from dodal.devices.beamlines.k11 import (
    FrontEndShutter,
    GenericADDetector,
    K11Mirror,
    MotorWithPositions,
)


async def test_motor_with_positions_selects_named_position():
    async with init_devices(mock=True):
        a2 = MotorWithPositions("BL11K-AL-ATTN-02:")
    assert a2.motor.user_readback.source.endswith("BL11K-AL-ATTN-02:Y.RBV")
    assert a2.position.source.endswith("BL11K-AL-ATTN-02:MP:SELECT")

    await a2.set("Al 1 mm")
    get_mock_put(a2.position).assert_awaited_once_with("Al 1 mm")


async def test_front_end_shutter_writes_beamline_control_pv():
    async with init_devices(mock=True):
        fe_shutter = FrontEndShutter("FE11K-CS-BEAM-01:")
    assert fe_shutter.control.source.endswith("FE11K-CS-BEAM-01:BLCON")

    await fe_shutter.set("Open")
    get_mock_put(fe_shutter.control).assert_awaited_once_with("Open")


async def test_mirror_optional_axes_and_readables():
    async with init_devices(mock=True):
        plain = K11Mirror("BL11K-OP-MR-01:")
        bendable = K11Mirror("BL11K-OP-MR-02:", bendable=True, gutter_fins=True)
    assert not hasattr(plain, "bend_upstream")
    assert not hasattr(plain, "temp_fin_upstream")

    reading = await bendable.read()
    assert "bendable-bend_upstream" in reading
    assert "bendable-temp_fin_downstream" in reading
    # Raw jacks are available to move but not read during scans
    assert "bendable-x1" not in reading
    assert bendable.x1.user_readback.source.endswith("BL11K-OP-MR-02:X1.RBV")


async def test_generic_detector_pvs():
    async with init_devices(mock=True):
        camera = GenericADDetector(
            "BL11K-EA-PCO-01:",
            ADWriterFactory.hdf(path_provider=MagicMock(), writer_suffix="HDF5:"),
        )
    assert camera.driver.acquire.source.endswith("BL11K-EA-PCO-01:CAM:Acquire_RBV")
    hdf = getattr(camera, "hdf")  # noqa: B009 - writer is added dynamically
    assert hdf.file_path.source.endswith("BL11K-EA-PCO-01:HDF5:FilePath_RBV")
