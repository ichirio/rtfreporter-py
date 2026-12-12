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

a = rr.ard(adsl, by="ARM", operations=[rr.summary("AGE")], output_id="T-14-1-1")
a.to_records()    # list of dicts
a.to_pandas()     # a DataFrame (pandas needed only for this call)
```

`operations` is an ordered list of typed operations; rows come out in that
order.  This release has `summary(variables, stats=None)`, with the statistics
`N`, `mean`, `sd`, `median`, `p25`, `p75`, `min`, `max` (all eight by default).
Counts, confidence intervals and hierarchies are further operation types, to
come.

## Values

They follow R, and `tests/test_ard_vs_r.py` compares them with cards:

- missing values are left out; `N` is the number of the others;
- quartiles are R's `quantile(type = 2)` (an exact rank `n * p` averages the two
  neighbours, otherwise the rank is rounded up);
- `sd` uses `n - 1` and is missing for fewer than two values;
- a group with no value has `N = 0` and the rest missing.

## Groups and levels

Rows with a missing `by` value are left out of the groups.  The level order is,
in turn: `levels={"ARM": [...]}`, the order of a pandas Categorical or a polars
Enum / Categorical column, then the observed values sorted by code point (R's
default locale order can differ when upper and lower case mix).  A declared level
with no rows is reported with `N = 0`.  With `levels=`, a value outside it is an
error.  Only one `by` column is supported for now.

## Header N rows and IDs

`ard()` always adds the rows R reads for a column header's N: the `by`
variable's own `n`, `N` and `p` per level (`context = "tabulate"`), then
`..ard_total_n..` (`context = "total_n"`).  `output_id`, `analysis_id` and
`population_id` are columns only when given, and come first.

An `Ard` can be passed where a table is taken (`rtftable()`, `as_rtftables()`).
