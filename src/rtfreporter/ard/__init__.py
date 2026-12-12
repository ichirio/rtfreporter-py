"""Build an analysis results data set (ARD) from a data frame.

``ard()`` takes a data frame and an ordered list of typed operations and
returns an :class:`Ard`: rows in the shape R rtfreporter's plan engine reads
(the columns and ``stat_name`` values of the R ``cards`` package), computed in
pure Python.  The operations are :class:`Summary` (continuous statistics) and
:class:`Count` (counts and percents of categories); confidence intervals and
hierarchies are added as further operation types.

The functions and arguments are this package's own; the data vocabulary
(column names, ``context``, ``stat_name``, the ``..ard_total_n..`` marker) is
cards', because the R engine reads those names.  Values follow R: quartiles by
``quantile(type = 2)``, ``sd`` with ``n - 1`` (missing below two values),
missing values left out and ``N`` the count of the rest; counts as
``cards::ard_tabulate`` (``N`` is the denominator, ``p`` a fraction).

This subpackage is independent: it imports only the standard library and its
own modules, so it can move to a separate package unchanged.  Its public
contract is typed: :data:`ARD_SCHEMA_VERSION`, :data:`COLUMNS`
(:class:`ColumnSpec`), :attr:`Ard.schema` (:class:`ArdSchema`), and
:meth:`Ard.to_records`.  A reader needs only :class:`ArdLike`.
"""

from __future__ import annotations

from ._bind import ard_bind
from ._build import ard
from ._core import Ard
from ._ops import Count, Summary
from ._schema import (
    ARD_SCHEMA_VERSION,
    COLUMNS,
    ID_COLUMNS,
    TOTAL_N,
    ArdLike,
    ArdSchema,
    ColumnSpec,
)

__all__ = [
    "ARD_SCHEMA_VERSION",
    "COLUMNS",
    "ID_COLUMNS",
    "TOTAL_N",
    "Ard",
    "ArdLike",
    "ArdSchema",
    "ColumnSpec",
    "Count",
    "Summary",
    "ard",
    "ard_bind",
]
