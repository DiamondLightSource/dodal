from ophyd_async.core import StrictEnum

# Any capitalised enums needs to be removed and replaced with ones from ophyd-async.core
# https://github.com/DiamondLightSource/dodal/issues/1416


class OnOffUpper(StrictEnum):
    ON = "ON"
    OFF = "OFF"


class EnabledDisabledUpper(StrictEnum):
    ENABLED = "ENABLED"
    DISABLED = "DISABLED"


class InOutUpper(StrictEnum):
    IN = "IN"
    OUT = "OUT"


class OpenCloseUpper(StrictEnum):
    OPEN = "OPEN"
    CLOSE = "CLOSE"


class ValveState(StrictEnum):
    FAULT = "Fault"
    OPEN = "Open"
    OPENING = "Opening"
    CLOSED = "Closed"
    CLOSING = "Closing"


class ImageType(StrictEnum):
    """Type of images, so the reconstruction workflow can tell them apart."""

    DARK = "dark"
    FLAT = "flat"
    PROJECTION = "projection"
