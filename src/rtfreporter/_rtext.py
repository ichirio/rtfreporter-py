"""A cell value as R's ``as.character()`` writes it.

R renders a data-frame cell through ``as.character()``: a whole double has no
decimals (``1``, not ``1.0``), a double uses up to 15 significant digits and
switches to scientific notation when that is no wider (``1e+05``, ``1e-04``),
a logical is ``TRUE`` / ``FALSE`` and an infinite value ``Inf`` / ``-Inf``.
A missing value (``None``, ``NaN``, ``pd.NA``, ``pd.NaT``) is R's ``NA``.
"""

from __future__ import annotations

import math
import numbers


def is_na(v) -> bool:
    """R's ``is.na()`` for one cell: ``None``, a float NaN, ``pd.NA`` or ``pd.NaT``."""
    if v is None:
        return True
    if isinstance(v, float):
        return math.isnan(v)
    name = type(v).__name__
    if name in ("NAType", "NaTType"):
        return True
    if name.startswith("float") and type(v).__module__ == "numpy":
        return bool(v != v)
    return False


def is_logical(v) -> bool:
    """A single logical: Python ``bool`` or a numpy bool scalar."""
    return isinstance(v, bool) or (
        type(v).__module__ == "numpy" and type(v).__name__ in ("bool_", "bool")
    )


def r_double(v: float) -> str:
    """``as.character()`` of a finite or infinite double (not NaN)."""
    if math.isinf(v):
        return "Inf" if v > 0 else "-Inf"
    if v == 0:
        return "0"
    # 15 significant digits, the trailing zeros dropped
    mant, exp = f"{v:.14e}".split("e")
    exp_i = int(exp)
    if "." in mant:
        mant = mant.rstrip("0").rstrip(".")
    digits = len(mant.lstrip("-").replace(".", ""))
    sci = f"{mant}e{'-' if exp_i < 0 else '+'}{abs(exp_i):02d}"
    decimals = max(0, digits - 1 - exp_i)
    fixed = f"{v:.{decimals}f}"
    return fixed if len(fixed) <= len(sci) else sci


def r_as_character(v, na: str = "") -> str:
    """One cell as R's ``as.character()`` writes it; a missing one is ``na``."""
    if isinstance(v, str):
        return v
    if is_na(v):
        return na
    if is_logical(v):
        return "TRUE" if bool(v) else "FALSE"
    if isinstance(v, float) or (
        type(v).__module__ == "numpy" and type(v).__name__.startswith("float")
    ):
        return r_double(float(v))
    return str(v)


def as_vector(x) -> list:
    """A scalar or a vector as a list (a str is a scalar).

    A vector is a list or tuple, a numpy array, or a pandas / polars Series:
    R's formatters take any atomic vector and return one value per element.
    """
    if isinstance(x, (list, tuple)):
        return list(x)
    if isinstance(x, (str, bytes)):
        return [x]
    if getattr(x, "ndim", None) == 0:  # a numpy scalar
        return [x.item()]
    tolist = getattr(x, "tolist", None) or getattr(x, "to_list", None)
    if callable(tolist):
        return list(tolist())
    return [x]


def is_vector(x) -> bool:
    """R's plain vector in its Python forms: a list, tuple, numpy array,
    pandas Series / Index or polars Series -- any sized, iterable value that
    is not a string, bytes, a dict, a set or a data frame.  A 0-d numpy
    array is a scalar."""
    if isinstance(x, (str, bytes, dict, set, frozenset)):
        return False
    if getattr(x, "ndim", 1) == 0 or hasattr(x, "columns"):
        return False
    return hasattr(x, "__len__") and hasattr(x, "__iter__")


def as_list(x) -> list:
    """A vector (see :func:`is_vector`) as a Python list, numpy / pandas
    scalars as Python numbers; a list or tuple keeps its items as they are."""
    if isinstance(x, (list, tuple)):
        return list(x)
    tolist = getattr(x, "tolist", None) or getattr(x, "to_list", None)
    if callable(tolist):
        return list(tolist())
    return list(x)


def match_arg(value, choices, arg: str):
    """R's ``match.arg()`` for one string: an exact choice, or the one choice
    it is a unique prefix of (``"group_s"`` -> ``"group_safe"``).  Anything
    else is an error naming the choices."""
    if isinstance(value, str):
        if value in choices:
            return value
        hits = [c for c in choices if value and c.startswith(value)]
        if len(hits) == 1:
            return hits[0]
    shown = ", ".join(f"“{c}”" for c in choices)
    raise ValueError(f"`{arg}` should be one of {shown}.")


# -- R's argument checks ------------------------------------------------------
# One helper per check the R package repeats, with R's message (NULL / TRUE /
# FALSE written as None / True / False, and positions 0-based).


def _is_number(v) -> bool:
    return not is_logical(v) and isinstance(v, numbers.Real)


def _is_whole(v) -> bool:
    # R's .is_whole_number(): within R's integer range too
    return (_is_number(v) and math.isfinite(v) and float(v) == int(v)
            and abs(v) <= 2147483647)


def check_token_vector(x, arg: str, allowed: str) -> list:
    """A string or a list of non-empty strings (R ``.check_token_vector()``):
    NA, "" and another type are refused, not dropped."""
    vals = [x] if isinstance(x, str) else as_list(x) if is_vector(x) else x
    if (not isinstance(vals, list)
            or not all(isinstance(v, str) and v for v in vals)):
        if isinstance(vals, list) and all(
                isinstance(v, str) or (isinstance(v, float) and v != v) for v in vals):
            got = ", ".join(f'"{v}"' if isinstance(v, str) else "NA" for v in vals)
        else:
            got = f"a {type(x).__name__}"
        raise ValueError(f"`{arg}` must be a subset of {allowed}; got: {got}")
    return list(vals)


def check_flag(v, arg: str) -> bool:
    """One ``True`` / ``False`` (R ``isTRUE(x) || isFALSE(x)``)."""
    if not is_logical(v):
        raise ValueError(f"`{arg}` must be True or False.")
    return bool(v)


def check_twips(v, arg: str):
    """``None`` or one non-negative whole number of twips."""
    if v is None:
        return None
    if not _is_whole(v) or v < 0:
        raise ValueError(f"`{arg}` must be a single non-negative integer (twips) or None.")
    return int(v)


def check_col_ref(ref, n: int, what: str):
    """A column name, or a whole 0-based position: not ``True``, not ``0.5``."""
    if isinstance(ref, str):
        return ref
    if not _is_whole(ref):
        shown = ("None" if ref is None else str(bool(ref)) if is_logical(ref)
                 else r_as_character(ref, na="NA"))
        raise ValueError(f"{what} must be a column name or a whole position "
                         f"(0..{n - 1}), not {shown}.")
    return int(ref)
