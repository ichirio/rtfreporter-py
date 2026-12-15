# Getting started

## Install

`rtfreporter` has **no required runtime dependencies**: the core renderer is
pure Python. Data-frame adapters are optional extras:

```bash
pip install rtfreporter              # core only
pip install "rtfreporter[pandas]"    # + pandas
pip install "rtfreporter[polars]"    # + polars
pip install "rtfreporter[gt]"        # + great_tables
pip install "rtfreporter[all]"       # all of the above
```

## From a data frame to RTF

[`as_rtftables()`](reference.md#rtfreporter.adapters.as_rtftables) reads a
table object and returns its pages. [`rtf_tables()`](reference.md) puts them in
a document, and [`generate_rtfreport()`](reference.md) writes the file:

```python
import pandas as pd
from rtfreporter import (as_rtftables, generate_rtfreport, rtf_document,
                          rtf_tables)

# a fictional listing: 60 subjects in two arms
lst = pd.DataFrame({
    "Arm": ["Placebo"] * 30 + ["Drug A"] * 30,
    "Subject": [f"XYZ-{i:03d}" for i in range(1, 61)],
    "Age": [30 + i % 40 for i in range(60)],
})

pages = as_rtftables(lst, split="group_force", group_col="Arm", max_rows=25)
doc = rtf_tables(rtf_document(), pages,
                 titles=[["Listing 16.2.1", "Subjects by Arm"]])
generate_rtfreport(doc, "l_subj.rtf")
```

The first page it writes:

<p align="center" markdown>
![Page 1 of the l_subj.rtf the code above writes, opened in a word processor: Listing 16.2.1, Subjects by Arm, then the Arm, Subject and Age columns between the table rules, with the first 25 Placebo subjects, XYZ-001 to XYZ-025.](assets/rtf-examples/gs_listing.png){ width="720" }
</p>

Every page repeats the column headers; a group cut by a page break goes on
under `Placebo (Cont.)`. See [Pagination](pagination.md) for the other ways to
split.

## Table objects and plots

A great_tables `GT` keeps its spanners, styles, row groups and footnotes:

```python
import polars as pl
from great_tables import GT
from rtfreporter import as_rtftables, rtf_document, rtf_tables

ae = pl.DataFrame({
    "Preferred term": ["Headache", "Nausea", "Fatigue"],
    "Placebo": ["5 (12.5)", "3 (7.5)", "2 (5.0)"],
    "Drug A": ["8 (19.5)", "6 (14.6)", "4 (9.8)"],
})
gt = GT(ae).tab_spanner("Treatment", columns=["Placebo", "Drug A"])
doc = rtf_tables(rtf_document(), as_rtftables(gt))
```

A plot goes in as it is, with no file to write first:

```python
import matplotlib.pyplot as plt
from rtfreporter import rtf_document, rtf_figures, rtfplot

fig, ax = plt.subplots()
ax.plot([0, 4, 8, 12], [0.0, 1.8, 3.1, 4.0], label="Drug A")
ax.plot([0, 4, 8, 12], [0.0, 0.6, 1.1, 1.3], label="Placebo")
ax.legend(frameon=False)
doc = rtf_figures(rtf_document(), [rtfplot(fig)], titles=[["Figure 14.2.1"]])
```

The frames that tableone, statsmodels and lifelines return go in the same way;
see [Importing tables](importing-tables.md) and [Figures](figures.md).

## Why so little code

**1. No conversion code.** `as_rtftables()` reads the object directly, as
above: frames, `GT` objects, result frames and plots.

**2. Cell formatting is ready-made.** If your specification matches, there is
nothing to write:

```python
from rtfreporter import fmt_count_pct, fmt_round, round_num

# ['  5 (12.5)', ' 12 (30.0)'], padded with no-break spaces
fmt_count_pct([5, 12], [5 / 40, 12 / 40])
fmt_round([1.25, 3.0], 1, rounding="sas")   # ['1.3', '3.0']
round_num(2.5, 0, rounding="r")             # 2.0 (half to even, as R's round())
```

`fmt_value_paren()`, `fmt_signif()`, `fmt_count_paren()` and the others are in
the [API reference](reference.md).

**3. Common formats, styles and layouts are built in.** The TFL table style is
the default, column widths are worked out for you, and decimal alignment and
column paging are one call each:

```python
import pandas as pd
from rtfreporter import as_rtftable, paginate_cols, set_decimal_split

lab = pd.DataFrame({
    "Parameter": ["ALT (U/L)", "AST (U/L)"],
    "Week 0": ["22.5 (6.1)", "24.0 (5.8)"],
    "Week 4": ["23.75 (7.0)", "25.1 (6.2)"],
    "Week 8": ["21.9 (5.5)", "103.2 (40.1)"],
})
tbl = set_decimal_split(as_rtftable(lab), cols=["Week 0", "Week 4", "Week 8"])
# two pages, Parameter on both
pages = paginate_cols(tbl, at="Week 8", keep="Parameter")
```

[`rtf_style()`](styling.md) sets fonts, sizes and borders for a whole document.

## Not only clinical tables

Nothing here is specific to a trial. A fictional sales summary, for example:

```python
import pandas as pd
from rtfreporter import (as_rtftables, generate_rtfreport, rtf_document,
                          rtf_tables)

sales = pd.DataFrame({
    "Region": ["North", "South", "East", "West"],
    "Q1____Units": [120, 95, 143, 88],
    "Q1____Revenue": ["1,440", "1,140", "1,716", "1,056"],
    "Q2____Units": [131, 102, 150, 91],
    "Q2____Revenue": ["1,572", "1,224", "1,800", "1,092"],
})
doc = rtf_tables(rtf_document(), as_rtftables(sales),
                 titles=[["Quarterly Sales by Region"]])
generate_rtfreport(doc, "sales.rtf")
```

The `____` in a column name makes `Q1` and `Q2` spanning headers.

## Running headers and footers

[`rtf_section()`](reference.md) adds a header and footer band. Page-number
**tokens** are filled in when the file is written:

```python
from rtfreporter import rtf_document, rtf_footer, rtf_header, rtf_section

doc = rtf_section(
    rtf_document(),
    header=rtf_header([{"l": "Study XYZ-001",
                        "r": "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"}]),
    footer=rtf_footer([{"c": "CONFIDENTIAL"}]),
)
```

See [Headers and footers](headers-footers.md) for the full token vocabulary.

## The document model

A document is a **sequence of contents**: tables and figures, each with its own
titles and footnotes. Running headers and footers come from **sections**, each
covering a range of pages. [`rtftable()`](reference.md#rtfreporter.table.rtftable)
builds one table by hand when you want control over every header, border and
column; the [Document API guide](document-api.md) covers the rest, including the
same-name methods (`doc.rtf_tables(...)`) that chain like R's pipe.
