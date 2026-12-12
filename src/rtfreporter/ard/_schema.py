"""The public, typed contract of an ARD: version, columns and the reader protocol.

An :class:`~rtfreporter.ard.Ard` is exchanged as records (``Ard.to_records()``):
a list of dicts, one per result, with the keys of :data:`COLUMNS` that the ARD
has, in that order.  :data:`ARD_SCHEMA_VERSION` changes only when a column is
renamed, removed, retyped or reordered; adding an optional column is not a
break.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Protocol, runtime_checkable

#: The version of this contract, written as a string.
ARD_SCHEMA_VERSION = "1"

#: The ID columns, in the order they are placed first.  Optional: a column is
#: present only when its value was given.
ID_COLUMNS = ("output_id", "analysis_id", "population_id")
#: The columns present on every ARD, after the (optional) group columns.
VALUE_COLUMNS = ("variable", "variable_level", "context", "stat_name", "stat_label",
                 "stat", "fmt_fun", "warning", "error")
#: The ``variable`` of the study-total row (``context = "total_n"``).
TOTAL_N = "..ard_total_n.."


@dataclass(frozen=True)
class ColumnSpec:
    """One ARD column: its name, accepted Python types and whether it is optional.

    ``types`` are the non-missing value types (``object`` means any value, the
    type of a data variable's level).  ``nullable`` says a cell may be ``None``.
    ``optional`` says the column can be absent (ID columns, and the group
    columns, present only with ``by=``).  ``role`` is ``"id"``, ``"group"`` or
    ``"value"``.
    """

    name: str
    types: tuple[type, ...]
    nullable: bool = False
    optional: bool = False
    role: str = "value"
    description: str = ""


def _spec(name: str, types: tuple[type, ...], description: str, *, nullable: bool = False,
          optional: bool = False, role: str = "value") -> ColumnSpec:
    return ColumnSpec(name, types, nullable, optional, role, description)


#: The full column specification, in the order the columns are emitted.
COLUMNS: tuple[ColumnSpec, ...] = (
    _spec("output_id", (str,), "the output (table) the row belongs to", optional=True,
          role="id"),
    _spec("analysis_id", (str,), "the analysis within the output", optional=True, role="id"),
    _spec("population_id", (str,), "the analysis population", optional=True, role="id"),
    _spec("group1", (str,), "the grouping variable (by=); None for header rows",
          nullable=True, optional=True, role="group"),
    _spec("group1_level", (object,), "the group's level, in its own type", nullable=True,
          optional=True, role="group"),
    _spec("variable", (str,), "the analysed variable, or the total-N marker"),
    _spec("variable_level", (object,), "the level of a counted variable", nullable=True),
    _spec("context", (str,), "summary, tabulate, tabulate_value or total_n"),
    _spec("stat_name", (str,), "the statistic: N, mean, sd, median, p25, p75, min, max, n, p"),
    _spec("stat_label", (str,), "the label shown for the statistic"),
    _spec("stat", (int, float), "the value; None when it is not defined", nullable=True),
    _spec("fmt_fun", (int,), "the number of decimals to show", nullable=True),
    _spec("warning", (str,), "a warning raised computing the row", nullable=True),
    _spec("error", (str,), "an error raised computing the row", nullable=True),
)

_BY_NAME: Mapping[str, ColumnSpec] = MappingProxyType({c.name: c for c in COLUMNS})


@dataclass(frozen=True)
class ArdSchema:
    """What :attr:`Ard.schema` returns: the contract of one ARD (read-only).

    ``version`` is :data:`ARD_SCHEMA_VERSION`; ``columns`` the specification of
    the ARD's own columns, in its order (an unknown column is ``object``, nullable
    and optional); ``levels`` the level definitions ``{column: (level, ...)}``.
    """

    version: str
    columns: tuple[ColumnSpec, ...]
    levels: Mapping[str, tuple[Any, ...]]

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(c.name for c in self.columns)

    @property
    def id_columns(self) -> tuple[str, ...]:
        return tuple(c.name for c in self.columns if c.role == "id")


def schema_for(columns: tuple[str, ...], levels: Mapping[str, tuple[Any, ...]]) -> ArdSchema:
    """The :class:`ArdSchema` of an ARD with these columns and levels."""
    specs = tuple(_BY_NAME.get(c) or ColumnSpec(c, (object,), True, True) for c in columns)
    return ArdSchema(ARD_SCHEMA_VERSION, specs, MappingProxyType(dict(levels)))


@runtime_checkable
class ArdLike(Protocol):
    """What a reader of an ARD needs: the public contract, nothing private.

    ``columns`` the column names in order, ``levels`` the level definitions and
    ``to_records()`` the rows as dicts keyed by ``columns``.
    """

    @property
    def columns(self) -> Any: ...

    @property
    def levels(self) -> Mapping[str, Any]: ...

    def to_records(self) -> list[dict[str, Any]]: ...
