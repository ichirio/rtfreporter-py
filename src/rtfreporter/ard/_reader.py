"""A small duck-typed reader of a data frame, for the ARD builders.

Reads, by methods and module name (pandas and polars are never imported):

* a pandas DataFrame or Series, a polars DataFrame, LazyFrame or Series;
* a dict of columns, a list of row dicts, a ``(names, rows)`` pair;
* an ARD (anything with ``to_records()``, ``columns`` and ``levels``).

Missing values (``None``, float ``NaN``, pandas ``NaT`` and ``NA``) are read as
``None``; numpy scalars become the plain Python value.  The level order of a
pandas Categorical or a polars Enum / Categorical column is kept in
``Frame.levels``.  A pandas index is read as leading column(s) only when it
carries row labels (named, several levels, or not an integer index).

This module imports only the standard library: it is part of the independent
ARD subpackage.
"""

from __future__ import annotations

import math
from typing import Any

#: The separator that joins the levels of a pandas MultiIndex column name.
MULTI_SEP = "____"


class Frame:
    """What :func:`read_frame` returns."""

    __slots__ = ("column_names", "rows", "multi_columns", "levels")

    def __init__(self, column_names, rows, multi_columns=False, levels=None):
        self.column_names = column_names
        self.rows = rows
        self.multi_columns = multi_columns
        #: column name -> declared level order, for pandas Categorical and
        #: polars Enum / Categorical columns only.  The rows hold plain
        #: scalars; the ARD builders read the order from here.
        self.levels = levels if levels is not None else {}


def _module(x) -> str:
    return type(x).__module__.split(".")[0]


def clean(v):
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


def check_index(index) -> None:
    if index is not None and not isinstance(index, bool):
        raise ValueError("`index` must be True, False or None (shown when it carries row labels).")


def _show_index(idx, index) -> bool:
    if index is not None:
        return index
    if getattr(idx, "nlevels", 1) > 1:
        return True
    if any(n is not None for n in getattr(idx, "names", [None])):
        return True
    return getattr(getattr(idx, "dtype", None), "kind", "") not in ("i", "u")


def _col_name(c) -> str:
    if isinstance(c, tuple):
        parts = [str(p) for p in c]
        while len(parts) > 1 and parts[-1] == "":
            parts.pop()
        return MULTI_SEP.join(parts)
    return str(c)


def _pandas_levels(df, names) -> dict:
    out: dict = {}
    try:
        for i, nm in enumerate(names):
            col = df.iloc[:, i]
            if str(getattr(col, "dtype", "")) == "category":
                out[nm] = [clean(v) for v in col.cat.categories.tolist()]
    except Exception:  # metadata only: never stop a read
        return {}
    return out


def _polars_levels(df) -> dict:
    out: dict = {}
    try:
        for nm in df.columns:
            col = df[nm]
            dt = col.dtype
            kind = type(dt).__name__ if not isinstance(dt, type) else dt.__name__
            if kind == "Enum":
                out[nm] = [clean(v) for v in dt.categories.to_list()]
            elif kind == "Categorical":
                out[nm] = [clean(v) for v in col.cat.get_categories().to_list()]
    except Exception:  # metadata only: never stop a read
        return {}
    return out


def _from_pandas(df, index) -> Frame:
    multi = getattr(df.columns, "nlevels", 1) > 1
    names = [_col_name(c) for c in df.columns]
    levels = _pandas_levels(df, names)
    if _show_index(df.index, index):
        idx_names = ["" if n is None else str(n) for n in df.index.names]
        rows = []
        for rec in df.itertuples(index=True, name=None):
            key = rec[0] if isinstance(rec[0], tuple) and len(idx_names) > 1 else (rec[0],)
            rows.append([clean(v) for v in key] + [clean(v) for v in rec[1:]])
        return Frame(idx_names + names, rows, multi, levels)
    rows = [[clean(v) for v in rec] for rec in df.itertuples(index=False, name=None)]
    return Frame(names, rows, multi, levels)


def _from_columns(names, cols) -> Frame:
    n = max((len(c) for c in cols), default=0)
    rows = [[clean(cols[j][i]) if i < len(cols[j]) else None for j in range(len(names))]
            for i in range(n)]
    return Frame(names, rows)


def _hint(x) -> str:
    mod, name = _module(x), type(x).__name__
    if mod == "pandas" and name == "Styler":
        return "  For a pandas Styler, pass its DataFrame (`styler.data`)."
    if mod == "numpy":
        return "  Convert a numpy array to a DataFrame with column names first."
    if mod == "pyarrow":
        return "  Convert a pyarrow Table first (`table.to_pandas()`)."
    return "  Convert it to a pandas or polars DataFrame first."


def read_frame(x: Any, *, index: bool | None = None, what: str = "`data`") -> Frame:
    """Read ``x`` (see the module docstring) or raise a ``TypeError``."""
    check_index(index)
    mod = _module(x)
    if mod == "polars":
        if hasattr(x, "collect") and not hasattr(x, "to_dict"):  # LazyFrame
            x = x.collect()
        if not hasattr(x, "columns") and hasattr(x, "to_frame"):  # Series
            x = x.to_frame()
        if hasattr(x, "to_dict"):
            data = x.to_dict(as_series=False)
            got = _from_columns(list(data.keys()), [list(v) for v in data.values()])
            got.levels = _polars_levels(x)
            return got
    if mod == "pandas" and not hasattr(x, "columns") and hasattr(x, "to_frame"):  # Series
        x = x.to_frame()
    if hasattr(x, "columns") and hasattr(x, "itertuples"):  # pandas DataFrame
        return _from_pandas(x, index)
    if hasattr(x, "to_records") and hasattr(x, "levels") and hasattr(x, "columns"):  # an Ard
        names = [str(c) for c in x.columns]
        return Frame(names, [[clean(r[c]) for c in x.columns] for r in x.to_records()], False,
                     {str(k): list(v) for k, v in dict(x.levels).items()})
    if isinstance(x, dict):
        return _from_columns(list(x.keys()), [list(v) for v in x.values()])
    if isinstance(x, (list, tuple)) and x:
        if isinstance(x[0], dict):
            names: list[str] = []
            for rec in x:
                for k in rec:
                    if k not in names:
                        names.append(k)
            return Frame(names, [[clean(rec.get(k)) for k in names] for rec in x])
        if len(x) == 2 and isinstance(x[0], (list, tuple)):  # a (names, rows) pair
            return Frame(list(x[0]), [[clean(v) for v in r] for r in x[1]])
    raise TypeError(
        f"{what} must be a pandas or polars DataFrame (or Series, or polars LazyFrame), "
        f"a dict of columns, a list of row dicts, or a (names, rows) pair; got a "
        f"{type(x).__name__}." + _hint(x)
    )
