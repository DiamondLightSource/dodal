from collections.abc import Sequence
from dataclasses import dataclass

from ophyd_async.core import DetectorTriggerLogic, SignalR
from ophyd_async.epics.adcore import (
    ADAcquireLogic,
    ADBaseIO,
    ADWriterFactory,
    AreaDetector,
    NDPluginBaseIO,
    NDProcessIO,
    prepare_exposures,
    prepare_filter,
    trigger_info_from_driver,
)


@dataclass
class InternalTriggerLogic(DetectorTriggerLogic):
    """Trigger logic using only the generic ADBase driver PVs."""

    driver: ADBaseIO
    process_plugin: NDProcessIO | None

    async def prepare_internal(self, num: int, livetime: float, deadtime: float):
        await prepare_exposures(self.driver, num, livetime, deadtime)

    async def prepare_exposures_per_collection(self, exposures_per_collection: int):
        await prepare_filter(self.process_plugin, exposures_per_collection)

    async def default_trigger_info(self):
        return await trigger_info_from_driver(
            self.driver.num_images, self.process_plugin
        )


class GenericADDetector(AreaDetector[ADBaseIO]):
    """An areaDetector camera driven only through the generic ADBase driver PVs.

    Use this for cameras whose driver has no dedicated ophyd-async support, or whose
    driver-specific PVs do not match the ophyd-async implementation, e.g. the K11 PCO
    and the diagnostic cameras that are not running ADAravis. Only internally
    triggered acquisition is supported.

    Args:
        prefix: PV prefix of the detector, e.g. "BL11K-EA-PCO-01:".
        writer_factories: Factories for the file writer plugins.
        driver_suffix: Suffix of the driver PVs.
        proc_suffix: If provided, an NDProcessIO plugin is created at this suffix.
        plugins: Additional areaDetector plugins to include.
        config_sigs: Additional signals to include in configuration.
        name: Name of the device.
    """

    def __init__(
        self,
        prefix: str,
        *writer_factories: ADWriterFactory,
        driver_suffix: str = "CAM:",
        proc_suffix: str | None = None,
        plugins: dict[str, NDPluginBaseIO] | None = None,
        config_sigs: Sequence[SignalR] = (),
        name: str = "",
    ) -> None:
        driver = ADBaseIO(prefix + driver_suffix)
        proc_plugin = NDProcessIO(prefix + proc_suffix) if proc_suffix else None
        super().__init__(
            driver,
            prefix,
            *writer_factories,
            acquire_logic=ADAcquireLogic(driver),
            trigger_logic=InternalTriggerLogic(driver, proc_plugin),
            plugins=(plugins or {}) | ({"proc": proc_plugin} if proc_plugin else {}),
            config_sigs=config_sigs,
            name=name,
        )
