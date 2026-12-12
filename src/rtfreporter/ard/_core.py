"""The :class:`Ard` container."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from types import MappingProxyType
from typing import Any

from ._schema import ArdSchema, schema_for


class Ard:
    """An ARD: ``columns`` and ``rows`` (tuples, one per result).

    Backend-neutral.  ``to_records()`` gives a list of dicts, ``to_dict()`` a
    dict of columns, ``to_pandas()`` a DataFrame (pandas needed only then).  An
    ``Ard`` is also accepted wherever a table input is (``rtftable()``,
    ``as_rtftables()``); the renderer reads it through the public contract
    (``to_records()``, ``columns``, ``levels``), see :class:`ArdLike`.

    The contract: ``to_records()`` is a list of dicts, one per result, whose keys
    are ``columns`` in order and whose names, order and Python types are those of
    :data:`rtfreporter.ard.COLUMNS`.  ``schema`` describes this ARD's columns.

    ``levels`` is the level definitions, like an R attribute: a read-only mapping
    ``{column_name: (level, ...)}`` from each counted variable and each ``by``
    variable to all its levels in order, unobserved ones included.  A ``Summary``
    variable has no levels and is not a key.  The cells of ``rows`` stay plain
    values.  The mapping is plain (str to tuple), so it converts to JSON as is.
    """

    __slots__ = ("columns", "rows", "_levels")

    def __init__(self, columns: Iterable[str], rows: Iterable[Sequence[Any]],
                 levels: Mapping[str, Iterable[Any]] | None = None) -> None:
        self._levels: dict[str, tuple[Any, ...]] = {
            str(k): tuple(v) for k, v in dict(levels or {}).items()}
        self.columns: tuple[str, ...] = tuple(columns)
        self.rows: list[tuple[Any, ...]] = [tuple(r) for r in rows]
        for r in self.rows:
            if len(r) != len(self.columns):
                raise ValueError("Every ARD row needs one value per column.")

    @property
    def levels(self) -> Mapping[str, tuple[Any, ...]]:
        """The level definitions: a read-only ``{column_name: tuple(levels)}``."""
        return MappingProxyType(self._levels)

    @property
    def schema(self) -> ArdSchema:
        """The typed contract of this ARD: version, columns and levels (read-only)."""
        return schema_for(self.columns, self._levels)

    def __len__(self) -> int:
        return len(self.rows)

    def __iter__(self) -> Iterator[dict[str, Any]]:
        return iter(self.to_records())

    def __repr__(self) -> str:
        return f"Ard({len(self.rows)} rows x {len(self.columns)} columns: {list(self.columns)})"

    def to_records(self) -> list[dict[str, Any]]:
        """The public records contract: one dict per result, keys in ``columns`` order."""
        return [dict(zip(self.columns, r, strict=True)) for r in self.rows]

    def to_dict(self) -> dict[str, list[Any]]:
        return {c: [r[i] for r in self.rows] for i, c in enumerate(self.columns)}

    def to_pandas(self) -> Any:
        import pandas as pd  # optional dependency

        df = pd.DataFrame(self.to_dict(), columns=list(self.columns))
        if self._levels:
            df.attrs["ard_levels"] = {k: list(v) for k, v in self._levels.items()}
        return df


def _merge_levels(a: Mapping[str, Iterable[Any]],
                  b: Mapping[str, Iterable[Any]]) -> dict[str, tuple[Any, ...]]:
    """Union two level-definition mappings (for ``ard_bind()``).

    A variable in only one side is kept.  A variable in both must have the
    identical levels in the identical order; a different order, or a subset in
    the same order, is a ``ValueError`` naming the variable and both orders.
    """
    out = {k: tuple(v) for k, v in dict(a).items()}
    for k, v in dict(b).items():
        v = tuple(v)
        if k in out and out[k] != v:
            raise ValueError(f"The level definitions of `{k}` differ: {list(out[k])} "
                             f"and {list(v)}.  Give `{k}` the same levels in the same order.")
        out[k] = v
    return out
