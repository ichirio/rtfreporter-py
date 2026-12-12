"""A small duck-typed reader of a data frame, for the ARD builders.

Reads, by methods and module name (pandas and polars are never imported):

* a pandas DataFrame, a polars DataFrame or LazyFrame;
* a dict of columns, or a list of row dicts.

Anything else is a ``TypeError``.  Missing values (``None``, float ``NaN``,
pandas ``NaT`` and ``NA``) are read as ``None``; numpy scalars become the plain
Python value.  The level order of a pandas Categorical or a polars Enum /
Categorical column is kept in ``Frame.levels``.  A pandas index is ignored.

This module imports only the standard library: it is part of the independent
ARD subpackage.
"""

from __future__ import annotations

import math
from typing import Any


class Frame:
    """What :func:`read_frame` returns: column names, rows and level orders."""

    __slots__ = ("column_names", "rows", "levels")

    def __init__(self, column_names: list[str], rows: list[list[Any]],
                 levels: dict[str, list[Any]] | None = None) -> None:
        self.column_names = column_names
        self.rows = rows
        #: column name -> declared level order, for pandas Categorical and
        #: polars Enum / Categorical columns only.  The rows hold plain scalars.
        self.levels = levels if levels is not None else {}


def _module(x: Any) -> str:
    return type(x).__module__.split(".")[0]


def clean(v: Any) -> Any:
    """A cell value as the ARD reader takes it: missing -> ``None``."""
    if v is None:
        return None
    mod = _module(v)
    if mod == "numpy" and hasattr(v, "item"):
        v = v.item()
    elif mod == "pandas" and type(v).__name__ in ("NAType", "NaTType"):
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def _from_columns(names: list[str], cols: list[list[Any]]) -> Frame:
    n = max((len(c) for c in cols), default=0)
    rows = [[clean(cols[j][i]) if i < len(cols[j]) else None for j in range(len(names))]
            for i in range(n)]
    return Frame(names, rows)


def _from_pandas(df: Any) -> Frame:
    names = [str(c) for c in df.columns]
    levels = {}
    for i, nm in enumerate(names):
        col = df.iloc[:, i]
        if str(col.dtype) == "category":
            levels[nm] = [clean(v) for v in col.cat.categories.tolist()]
    rows = [[clean(v) for v in rec] for rec in df.itertuples(index=False, name=None)]
    return Frame(names, rows, levels)


def _from_polars(x: Any) -> Frame:
    if not hasattr(x, "to_dict"):  # a LazyFrame
        x = x.collect()
    data = x.to_dict(as_series=False)
    got = _from_columns(list(data.keys()), [list(v) for v in data.values()])
    for nm in x.columns:
        dt = x[nm].dtype
        kind = dt.__name__ if isinstance(dt, type) else type(dt).__name__
        # Only an Enum has a fixed level order; a polars Categorical has none
        # (polars 2 removed get_categories), so its levels are the observed ones.
        if kind == "Enum":
            got.levels[nm] = [clean(v) for v in dt.categories.to_list()]
    return got


def read_frame(x: Any, *, what: str = "`data`") -> Frame:
    """Read ``x`` (see the module docstring) or raise a ``TypeError``."""
    mod = _module(x)
    if mod == "polars" and (hasattr(x, "to_dict") or hasattr(x, "collect")):
        return _from_polars(x)
    if mod == "pandas" and hasattr(x, "itertuples"):
        return _from_pandas(x)
    if isinstance(x, dict):
        return _from_columns([str(k) for k in x], [list(v) for v in x.values()])
    if isinstance(x, (list, tuple)) and x and all(isinstance(r, dict) for r in x):
        names: list[str] = []
        for rec in x:
            for k in rec:
                if k not in names:
                    names.append(k)
        return Frame(names, [[clean(rec.get(k)) for k in names] for rec in x])
    raise TypeError(
        f"{what} must be a pandas or polars DataFrame (or polars LazyFrame), a dict of "
        f"columns or a list of row dicts; got a {type(x).__name__}."
    )
