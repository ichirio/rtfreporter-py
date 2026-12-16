"""Read an accepted table input as ``(column_names, rows)``.

One reader for every entry point (``rtftable()``, ``as_rtftables()``, the
listing builders), so a pandas, polars or plain-Python input reads the same
wherever it is passed.  Types are told apart by their methods and module, never
imported: pandas and polars stay optional.

* pandas DataFrame or Series (a Series is read as its one-column frame);
* polars DataFrame, LazyFrame (collected) or Series;
* a dict of columns, a list of row dicts, or a ``(names, rows)`` pair.

Missing values (``None``, float ``NaN``, pandas ``NaT`` and ``NA``) are read as
``None``; numpy scalars become the plain Python value.

A pandas index is read as leading column(s) when it carries row labels: when it
is named, has several levels, or is not an integer index (``describe()``,
``crosstab()``, ``groupby().agg()``, ``pivot_table()``).  An unnamed integer
index (a default or filtered frame) is left out.  ``index=True`` / ``False``
forces it either way.

The level order of a pandas Categorical or a polars Enum column
is kept in ``Read.levels`` (column name -> list of levels); the rows stay plain
scalars, so the table entry points render what they always did.

Columns with several levels (a pandas MultiIndex) are named by joining the
levels with :data:`MULTI_SEP`, so ``as_rtftables()`` builds a spanning header
from them, as it does from names like ``"Placebo____Day 1"``.
"""

from __future__ import annotations

import math

try:
    from .ard import ArdLike
except ImportError:  # a build without the ard/ subpackage (the 0.8.0 release)
    ArdLike = None

#: The separator that joins the levels of a pandas MultiIndex column name.
MULTI_SEP = "____"


class Read:
    """What :func:`read_input` returns."""

    __slots__ = ("column_names", "rows", "multi_columns", "levels")

    def __init__(self, column_names, rows, multi_columns=False, levels=None):
        self.column_names = column_names
        self.rows = rows
        self.multi_columns = multi_columns
        #: column name -> declared level order, for pandas Categorical and
        #: polars Enum columns only.  The rows hold plain
        #: scalars, as before; the ARD builders read the order from here.
        self.levels = levels if levels is not None else {}


def _module(x) -> str:
    return type(x).__module__.split(".")[0]


def clean(v):
    """A cell value as the renderer takes it: missing -> ``None``."""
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
    # Only an Enum has a fixed level order; a polars Categorical has none
    # (polars 2 removed get_categories), so it keeps the observed levels.
    out: dict = {}
    for nm in df.columns:
        try:
            dt = df[nm].dtype
            kind = type(dt).__name__ if not isinstance(dt, type) else dt.__name__
            if kind == "Enum":
                out[nm] = [clean(v) for v in dt.categories.to_list()]
        except Exception:  # metadata only: never stop a read
            continue
    return out


def _from_pandas(df, index) -> Read:
    multi = getattr(df.columns, "nlevels", 1) > 1
    names = [_col_name(c) for c in df.columns]
    levels = _pandas_levels(df, names)
    if _show_index(df.index, index):
        idx_names = ["" if n is None else str(n) for n in df.index.names]
        rows = []
        for rec in df.itertuples(index=True, name=None):
            key = rec[0] if isinstance(rec[0], tuple) and len(idx_names) > 1 else (rec[0],)
            rows.append([clean(v) for v in key] + [clean(v) for v in rec[1:]])
        return Read(idx_names + names, rows, multi, levels)
    rows = [[clean(v) for v in rec] for rec in df.itertuples(index=False, name=None)]
    if not names:
        # a frame with rows and no columns keeps its rows (pandas < 3 yields
        # no tuples for it), as R's d[, 0]
        rows = [[] for _ in range(len(df))]
    return Read(names, rows, multi, levels)


def _from_columns(names, cols) -> Read:
    n = max((len(c) for c in cols), default=0)
    rows = [[clean(cols[j][i]) if i < len(cols[j]) else None for j in range(len(names))]
            for i in range(n)]
    return Read(names, rows)


def _hint(x) -> str:
    mod, name = _module(x), type(x).__name__
    if mod == "pandas" and name == "Styler":
        return "  For a pandas Styler, pass its DataFrame (`styler.data`)."
    if mod == "numpy":
        return "  Convert a numpy array to a DataFrame with column names first."
    if mod == "pyarrow":
        return "  Convert a pyarrow Table first (`table.to_pandas()`)."
    return "  Convert it to a pandas or polars DataFrame first."


def read_input(x, *, index=None, what: str = "`data`") -> Read:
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
    if ArdLike is not None and isinstance(x, ArdLike):  # an Ard, through its public contract
        names = [str(c) for c in x.columns]
        return Read(names, [[clean(r[c]) for c in x.columns] for r in x.to_records()])
    if isinstance(x, dict):
        return _from_columns(list(x.keys()), [list(v) for v in x.values()])
    if isinstance(x, (list, tuple)) and x:
        if isinstance(x[0], dict):
            names: list[str] = []
            for rec in x:
                for k in rec:
                    if k not in names:
                        names.append(k)
            return Read(names, [[clean(rec.get(k)) for k in names] for rec in x])
        if len(x) == 2 and isinstance(x[0], (list, tuple)):  # a (names, rows) pair
            return Read(list(x[0]), [[clean(v) for v in r] for r in x[1]])
    raise TypeError(
        f"{what} must be a pandas or polars DataFrame (or Series, or polars LazyFrame), "
        f"a dict of columns, a list of row dicts, or a (names, rows) pair; got a "
        f"{type(x).__name__}." + _hint(x)
    )
