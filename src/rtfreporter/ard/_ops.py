"""The typed operations: :class:`Summary` and :class:`Count`."""

from __future__ import annotations

from ._stats import DENOMINATORS, SUMMARY_STATS, is_missing


class Summary:
    """The summary operation: continuous statistics of one or more variables.

    ``Summary("AGE")`` or ``Summary(["AGE", "HEIGHT"], stats=["N", "mean"])``.
    ``variables`` is a column name or a list of names; ``stats`` selects (and
    orders) the statistics from ``N, mean, sd, median, p25, p75, min, max``,
    default all eight.
    """

    __slots__ = ("variables", "stats")

    def __init__(self, variables, stats=None):
        vs = _names(variables, "`variables`")
        if stats is None:
            st = SUMMARY_STATS
        else:
            st = tuple([stats] if isinstance(stats, str) else stats)
            bad = [s for s in st if s not in SUMMARY_STATS]
            if bad or not st:
                raise ValueError(f"`stats` must be from {list(SUMMARY_STATS)}; got {list(st)}.")
        object.__setattr__(self, "variables", vs)
        object.__setattr__(self, "stats", st)

    def __setattr__(self, name, value):
        raise AttributeError("A Summary operation cannot be changed; make a new one.")

    def __eq__(self, other):
        return (isinstance(other, Summary)
                and (self.variables, self.stats) == (other.variables, other.stats))

    def __hash__(self):
        return hash((Summary, self.variables, self.stats))

    def __repr__(self):
        return f"Summary(variables={list(self.variables)!r}, stats={list(self.stats)!r})"


class Count:
    """The count operation: counts and percents of categorical variables.

    ``Count("SEX")``, ``Count(["SEX", "RACE"])`` or
    ``Count("AESER", values={"AESER": "Y"})``.  Each level of a variable gives
    three rows, ``n`` (the count), ``N`` (the denominator) and ``p`` (``n / N``,
    a fraction in 0 to 1), as ``cards::ard_tabulate`` does.

    Args:
        variables: a column name or a list of names.
        values: ``None`` (every level) or ``{variable: value}`` /
            ``{variable: [value, ...]}``, the levels to output (like
            ``cards::ard_tabulate_value``).  Variables not in it give every
            level.  ``N`` and ``p`` still use all the rows of the group.  A value
            that is not a level of the variable is an error.
        denominator: what ``N`` counts.  Default ``None``: use the ``denominator``
            given to :func:`ard` (the group's header N), or ``"column"`` if there is
            none.  ``"column"``: the rows of the
            group with a non-missing value.  ``"row"``: the rows of the level
            over all groups.  ``"cell"``: all rows with a non-missing value.  Or
            a data frame (the analysis population): the rows of the group in it.
            A setting here wins over the one of :func:`ard`.

    A missing value is not a level and is not in ``N``.  A declared level with no
    rows (see ``levels=`` of :func:`ard`, or a pandas Categorical) has ``n = 0``.
    A ``bool`` column always has the levels ``False`` and ``True``.  When ``N``
    is 0, ``p`` is missing.
    """

    __slots__ = ("variables", "values", "denominator")

    def __init__(self, variables, *, values=None, denominator=None):
        vs = _names(variables, "`variables`")
        sel = ()
        if values is not None:
            if not isinstance(values, dict) or not values:
                raise TypeError("`values` must be a dict of variable -> value or list of values.")
            extra = [k for k in values if k not in vs]
            if extra:
                raise ValueError(f"`values` names {extra}, which are not in `variables` {list(vs)}.")
            items = []
            for k, v in values.items():
                lst = tuple(v) if isinstance(v, (list, tuple)) else (v,)
                if not lst or any(is_missing(x) for x in lst):
                    raise ValueError(f"`values` for `{k}` must be one or more non-missing values.")
                if len(set(lst)) != len(lst):
                    raise ValueError(f"`values` for `{k}` repeats a value: {list(lst)}.")
                items.append((k, lst))
            sel = tuple(items)
        if denominator is not None and not (isinstance(denominator, str)
                                            and denominator in DENOMINATORS):
            if isinstance(denominator, str):
                raise ValueError(f"`denominator` must be one of {list(DENOMINATORS)} or a data "
                                 f"frame; got {denominator!r}.")
        object.__setattr__(self, "variables", vs)
        object.__setattr__(self, "values", sel)
        object.__setattr__(self, "denominator", denominator)

    def __setattr__(self, name, value):
        raise AttributeError("A Count operation cannot be changed; make a new one.")

    def __eq__(self, other):
        return (isinstance(other, Count) and self.variables == other.variables
                and self.values == other.values
                and (self.denominator == other.denominator
                     if isinstance(self.denominator, str) or self.denominator is None
                     else self.denominator is other.denominator))

    def __hash__(self):
        den = (self.denominator if isinstance(self.denominator, str) or self.denominator is None
               else id(self.denominator))
        return hash((Count, self.variables, self.values, den))

    def __repr__(self):
        den = self.denominator if (isinstance(self.denominator, str)
                                   or self.denominator is None) else "<data frame>"
        sel = {k: list(v) for k, v in self.values}
        return f"Count(variables={list(self.variables)!r}, values={sel or None!r}, denominator={den!r})"


def _names(x, what) -> tuple:
    if isinstance(x, str):
        return (x,)
    if isinstance(x, (list, tuple)) and x and all(isinstance(v, str) for v in x):
        return tuple(x)
    raise TypeError(f"{what} must be a column name or a non-empty list of names.")
