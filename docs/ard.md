# ARD builders

`ard()` turns a data frame into the analysis results data (ARD) that the R
package's plan engine reads: one row per statistic, in the columns of the R
`cards` package (`group1`, `group1_level`, `variable`, `variable_level`,
`context`, `stat_name`, `stat_label`, `stat`, `fmt_fun`, `warning`, `error`).
The function and its arguments are this package's own; the column names and
`stat_name` values are cards', so an ARD built here is read by the R engine
unchanged.  It is pure Python (no numpy or scipy).

```python
import rtfreporter as rr

a = rr.ard(adsl, by="ARM", operations=[rr.Summary("AGE")], output_id="T-14-1-1")
a.to_records()    # list of dicts
a.to_pandas()     # a DataFrame (pandas needed only for this call)
```

`operations` is an ordered list of typed operations; rows come out in that
order (each operation: group, then variable, then level), then the header-N rows
once.  `Summary` and `Count` can be mixed in one list.

- `Summary(variables, stats=None)`: the statistics `N`, `mean`, `sd`, `median`,
  `p25`, `p75`, `min`, `max` (all eight by default).
- `Count(variables, *, values=None, denominator="column")`: counts and percents
  of categories (below).

Confidence intervals and hierarchies are further operation types, to come.

## Values

They follow R, and `tests/test_ard_vs_r.py` compares them with cards:

- missing values are left out; `N` is the number of the others;
- quartiles are R's `quantile(type = 2)` (an exact rank `n * p` averages the two
  neighbours, otherwise the rank is rounded up);
- `sd` uses `n - 1` and is missing for fewer than two values;
- a group with no value has `N = 0` and the rest missing.

## Count

```python
rr.ard(adsl, by="ARM", operations=[rr.Count(["SEX", "RACE"])])
rr.ard(adae, by="ARM", operations=[rr.Count("AESER", values={"AESER": "Y"})])
```

Each level of a variable gives `n` (label `n`), `N` (label `N`) and `p`
(label `%`, a fraction from 0 to 1), as `cards::ard_tabulate()` does; `fmt_fun`
is 0 for `n` and `N` and 1 for `p`.  The `context` is `tabulate`, or
`tabulate_value` for a variable given in `values`.

- **Levels** of a variable: `levels={"SEX": [...]}`, then the order of a pandas
  Categorical or polars Enum, then (for a `bool` column) `False` and `True`, then
  the observed values sorted.  A declared level with no rows has `n = 0`.  A
  value outside `levels=` is an error.  Like cards' `ard_stack()`, the rows with a
  missing `by` value are left out first, so a level seen only in them is not a
  level.
- **Missing** values of the variable are not a level and are not in `N`.  A group
  with no non-missing value has `n = 0`, `N = 0` and a missing `p`.
- **values**: `{variable: value}` or `{variable: [value, ...]}` outputs only
  those levels (cards' `ard_tabulate_value()`, which takes one).  `N` and `p`
  still use the whole group.  A value that is not a level is an error.  A
  variable not in `values` gives every level.  `Count` does not guess a default
  value for a `bool` or 0/1 column; name it.
- **denominator**: default is the `denominator` given to `ard()` (the group's header
  N, see below), or `"column"` when there is none.  `"column"` (the non-missing rows of the group),
  `"row"` (the rows of the level over all groups), `"cell"` (all non-missing
  rows), or a data frame (the analysis population; its rows of the group, rows
  with a missing `by` value dropped).  A setting on the `Count` wins over the one
  of `ard()`.  `Count` counts rows; `subject=` does not change its `n` (counting
  distinct subjects in the body is planned, issue #35).

## Groups and levels

Rows with a missing `by` value are left out of the groups.  The level order is,
in turn: `levels={"ARM": [...]}`, the order of a pandas Categorical or a polars
Enum column (a polars Categorical has no fixed order, so its levels are the observed ones), then the observed values sorted by code point (R's
default locale order can differ when upper and lower case mix).  A declared level
with no rows is reported with `N = 0`.  With `levels=`, a value outside it is an
error.  Only one `by` column is supported for now.

## Level definitions

An `Ard` carries `ard.levels`, a read-only mapping `{column: (level, ...)}`: the
`by` variable and every `Count` variable, each with all its levels in the order
`ard()` uses (so unobserved levels are included; a `bool` column is `(False, True)`).
`Summary` variables have no levels and are not keys.  Cells stay plain values.
The mapping is str to tuple, so it serialises as is; `to_pandas()` puts a copy in
`df.attrs["ard_levels"]`.  When two ARDs are combined, a variable must have the
identical levels in the identical order in both, otherwise it is an error naming
the variable (a subset in the same order is also an error).

## Header N (BIGN)

`ard()` adds, by default, the rows R reads for a column header's N: the `by`
variable's own `n`, `N` and `p` per level (`context = "tabulate"`), then
`..ard_total_n..` (`context = "total_n"`).  The header N is the size of the
population, not the number of records, so give the population:

```python
rr.ard(adae, by="TRTA", denominator=adsl, subject="USUBJID",
       operations=[rr.Count("AESER")])
```

- **Source**: with `denominator=`, the arms of that frame (it needs the `by` column,
  and the `subject` column if given).  Without it, `data`.  Each arm is its number of
  distinct `subject` values, or of rows when `subject` is not given.
  `..ard_total_n..` is the total, counted the same way.  Rows with a missing `by`
  value are left out.
- **Guard**: if `subject` is given, `data` repeats a subject, there is no
  `denominator` and `header_n=True`, `ard()` raises `ValueError`; a record count is
  never output as the N.  Fix it with `denominator=adsl` or `header_n=False`.
- **Count**: a `Count` with no `denominator` of its own uses the `denominator` of `ard()`
  (its `N` is the arm's header N); its own setting wins.
- **Arms with no rows**: an arm in `denominator` but not in `data` is a group.  The
  `by` levels are `levels=` or the Categorical / Enum order, then the other levels of
  `data`, then of `denominator`; with no declared order, all of them sorted.  The arm
  gets its header N rows; a `Count` gives `n = 0` for the declared levels and a
  `Summary` gives `N = 0` with missing statistics.  A `denominator` value outside
  `levels=` is an error.
- **header_n=False** adds no header rows (use it when the header N comes from another
  ARD).  `Ard.levels` still holds the `by` levels.
- `subject` affects only the header N.  `Count` and the nested bodies still count
  rows until issue #35.

## IDs

`output_id`, `analysis_id` and `population_id` are columns only when given, and
come first.

An `Ard` can be passed where a table is taken (`rtftable()`, `as_rtftables()`).

## Combining ARDs: `ard_bind()`

`ard_bind(*ards, output_id=None, analysis_id=None, population_id=None)` joins
ARDs into one, keeping every row in input order.

- The IDs only fill in: a row that has no value (missing or blank) for an ID
  gets the argument; an ID already on a row is kept.  The ID columns come first
  and exist only when an input has them or one is given.
- The columns are the union, in the schema's order; an ARD without a column gets
  `None` there.  `levels` is the union of the inputs' `levels`; the same variable
  with a different order is a `ValueError` naming the variable.
- Rows that differ in any ID are not duplicates.  The same key twice, IDs
  included (every column except `stat`, `stat_label`, `stat_fmt`, `fmt_fun`,
  `warning` and `error`) is a `ValueError` naming the key, even if the values
  agree.  Whether one table cell gets two different values is checked when the
  table is made, not here.
- Header N rows are kept like any row.  Two ARDs built from the same data and
  both without an `analysis_id` carry the same `..ard_total_n..` row, so give
  them different `analysis_id`s (`ard(..., analysis_id="DM")`, or
  `ard_bind(a, analysis_id=...)` on each) before binding.

```python
a = rr.ard(df, by="arm", operations=[rr.Summary("age")], analysis_id="AGE")
b = rr.ard(df, by="arm", operations=[rr.Count("sex")], analysis_id="SEX")
both = rr.ard_bind(a, b, output_id="T-14-1")
```

## Module and contract

The ARD code is the subpackage `rtfreporter/ard/` and imports only the standard
library and itself (`tests/test_ard_independent.py` checks it), so it can move to
a separate package unchanged.  It has its own small input reader (dict of lists,
list of records, pandas, polars; Categorical / Enum order; missing values as
`None`).  The public names are `ard`, `ard_bind`, `Ard`, `Summary` and `Count`.

The contract is typed and versioned.  In `rtfreporter.ard` (import it with
`importlib.import_module("rtfreporter.ard")`, because `rtfreporter.ard` as an
attribute is the function): `ARD_SCHEMA_VERSION` (`"1"`), `COLUMNS` (a tuple of
`ColumnSpec`: name, Python types, `nullable`, `optional`, `role`), `ID_COLUMNS`
and `ArdLike`, the protocol a reader needs (`to_records()`, `columns`, `levels`).
`Ard.to_records()` is the exchange format; `Ard.schema` is a frozen `ArdSchema`
(`version`, `columns`, `levels`) for that ARD.  The table entry points read an
`Ard` through `ArdLike` only.
