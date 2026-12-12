"""``ard_bind()``: combine ARDs, fill IDs, check duplicates and levels."""

from __future__ import annotations

from ._core import Ard, _merge_levels
from ._schema import COLUMNS, ID_COLUMNS

#: Columns that hold a result, not what it is a result of: not part of the row key.
_VALUE_COLS = frozenset({"stat", "stat_label", "stat_fmt", "fmt_fun", "warning", "error"})


def _blank(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


def _order(seen: list[str]) -> list[str]:
    """The schema's column order; columns it does not know follow, as first seen."""
    known = [c.name for c in COLUMNS if c.name in seen]
    return known + [c for c in seen if c not in known]


def ard_bind(*ards, output_id=None, analysis_id=None, population_id=None) -> Ard:
    """Combine ARDs into one :class:`Ard`, keeping every row in input order.

    Args:
        ards: one or more :class:`Ard` (or anything with ``columns``, ``levels``
            and ``to_records()``).  One is allowed, to only add IDs.
        output_id, analysis_id, population_id: IDs put on the rows that have no
            value for that ID (missing or blank).  An ID a row already has is
            never changed.  The ID columns are present, first, only when an input
            has them or one is given.

    The columns are the union, in the schema's order (IDs first); a row from an
    ARD without a column gets ``None`` there.  The level definitions are the
    union of the inputs' ``levels``; the same variable with different levels (or
    a different order) is a ``ValueError`` naming it.

    Rows that differ in any ID are not duplicates.  The same row key twice,
    IDs included (the key is every column except ``stat``, ``stat_label``,
    ``stat_fmt``, ``fmt_fun``, ``warning`` and ``error``), is a ``ValueError``
    naming the key, even when the values agree.  Whether two rows give one
    table cell different values is checked when the table is made.
    """
    if not ards:
        raise ValueError("`ard_bind()` needs at least one ARD.")
    for a in ards:
        if not (hasattr(a, "columns") and hasattr(a, "levels") and hasattr(a, "to_records")):
            raise TypeError(f"`ard_bind()` takes ARDs; got {type(a).__name__}.")
    given = {k: v for k, v in zip(ID_COLUMNS, (output_id, analysis_id, population_id),
                                  strict=True) if v is not None}
    seen: list[str] = []
    for a in ards:
        for c in a.columns:
            if c not in seen:
                seen.append(c)
    for k in given:
        if k not in seen:
            seen.append(k)
    cols = _order(seen)
    levels: dict = {}
    for a in ards:
        levels = _merge_levels(levels, a.levels)
    keycols = [c for c in cols if c not in _VALUE_COLS]
    rows = []
    first: dict = {}
    for a in ards:
        for rec in a.to_records():
            for k, v in given.items():
                if _blank(rec.get(k)):
                    rec[k] = v
            row = tuple(rec.get(c) for c in cols)
            key = tuple(rec.get(c) for c in keycols)
            if key in first:
                raise ValueError(
                    "Duplicate rows in `ard_bind()`: the same key twice, "
                    f"{dict(zip(keycols, key, strict=True))}.  Give the ARDs different "
                    "`analysis_id` / `output_id` / `population_id`, or drop one.")
            first[key] = True
            rows.append(row)
    return Ard(cols, rows, levels=levels)
