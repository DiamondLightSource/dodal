from ophyd_async.core import StandardReadable
from ophyd_async.epics.motor import Motor


class MinimalSlits(StandardReadable):
    """Gap only X Y slits."""

    def __init__(
        self,
        prefix: str,
        x_gap: str = "X:SIZE",
        y_gap: str = "Y:SIZE",
        name: str = "",
    ) -> None:
        with self.add_children_as_readables():
            self.x_gap = Motor(prefix + x_gap)
            self.y_gap = Motor(prefix + y_gap)
        super().__init__(name=name)


class Slits(MinimalSlits):
    """Representation of a 4-blade set of slits. Allows control/readout of the gap
    between each pair of blades.
    """

    def __init__(
        self,
        prefix: str,
        x_gap: str = "X:SIZE",
        y_gap: str = "Y:SIZE",
        x_centre: str = "X:CENTRE",
        y_centre: str = "Y:CENTRE",
        name: str = "",
    ) -> None:
        with self.add_children_as_readables():
            self.x_centre = Motor(prefix + x_centre)
            self.y_centre = Motor(prefix + y_centre)
        super().__init__(prefix=prefix, x_gap=x_gap, y_gap=y_gap, name=name)


class SlitsWithZ(StandardReadable):
    """Representation of a set of slits with one motor each for X and Y axes and an
    additional motor to allow movement in Z direction (i.e. along the beam).  The
    position of the real motor for X or Y is used to calculate the gap size and these
    two values (per dimension) are presented by EPICS as separate PVs.  The real
    position of the X and Y motors are included as separate readables to match this.
    """

    def __init__(
        self,
        prefix: str,
        x_gap_size: str = "XSIZE",
        y_gap_size: str = "YSIZE",
        x_gap_raw: str = "XGAP",
        y_gap_raw: str = "YGAP",
        z: str = "Z",
        name: str = "",
    ) -> None:
        with self.add_children_as_readables():
            self.x_gap_size = Motor(prefix + x_gap_size)
            self.y_gap_size = Motor(prefix + y_gap_size)
            self.x_gap_raw = Motor(prefix + x_gap_raw)
            self.y_gap_raw = Motor(prefix + y_gap_raw)
            self.z = Motor(prefix + z)
        super().__init__(name=name)


class SlitsWithIndividualBlades(Slits):
    """Representation of a 4-blade set of slits where each X/Y slit can be controlled
    via the individial blade or by the gap and centres.
    """

    def __init__(
        self,
        prefix: str,
        x_gap: str = "X:SIZE",
        y_gap: str = "Y:SIZE",
        x_centre: str = "X:CENTRE",
        y_centre: str = "Y:CENTRE",
        x_minus: str = "X:MINUS",
        x_plus: str = "X:PLUS",
        y_minus: str = "Y:MINUS",
        y_plus: str = "Y:PLUS",
        name: str = "",
    ) -> None:
        with self.add_children_as_readables():
            self.x_minus = Motor(prefix + x_minus)
            self.x_plus = Motor(prefix + x_plus)
            self.y_minus = Motor(prefix + y_minus)
            self.y_plus = Motor(prefix + y_plus)

        super().__init__(
            prefix=prefix,
            x_gap=x_gap,
            y_gap=y_gap,
            x_centre=x_centre,
            y_centre=y_centre,
            name=name,
        )


class SlitsY(StandardReadable):
    """Representation of a 2-blade slits."""

    def __init__(
        self,
        prefix: str,
        y_gap: str = "Y:SIZE",
        y_centre: str = "Y:CENTRE",
        name: str = "",
    ) -> None:
        with self.add_children_as_readables():
            self.y_gap = Motor(prefix + y_gap)
            self.y_centre = Motor(prefix + y_centre)
        super().__init__(name=name)
