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
from rtfreporter import (as_rtftables, generate_rtfreport, listing_col,
                         listing_spec, rtf_document, rtf_footer, rtf_header)

# invented severe adverse events, one row per event
sae = pd.DataFrame({
    "TRT01A": ["Placebo"] * 3 + ["Drug A"] * 5,
    "USUBJID": ["XYZ-101-001", "XYZ-101-001", "XYZ-102-004", "XYZ-101-007",
                "XYZ-103-002", "XYZ-103-002", "XYZ-103-002", "XYZ-104-005"],
    "AGE": [64, 64, 71, 58, 77, 77, 77, 69],
    "SEX": ["F", "F", "M", "M", "F", "F", "F", "M"],
    "AEBODSYS": ["Cardiac disorders", "Nervous system disorders",
                 "Gastrointestinal disorders", "Infections and infestations",
                 "Cardiac disorders", "Vascular disorders",
                 "General disorders and administration site conditions",
                 "Respiratory, thoracic and mediastinal disorders"],
    "AEDECOD": ["Atrial fibrillation", "Syncope", "Vomiting", "Pneumonia",
                "Myocardial infarction", "Hypotension", "Fatigue", "Dyspnoea"],
    "ASTDT": ["2026-02-03", "2026-03-11", "2026-02-20", "2026-01-29",
              "2026-02-14", "2026-02-15", "2026-04-02", "2026-03-08"],
    "AENDT": ["2026-02-10", "2026-03-12", "Ongoing", "2026-02-12",
              "2026-02-28", "2026-02-16", "Ongoing", "2026-03-19"],
    "AESER": ["Y", "N", "N", "Y", "Y", "N", "N", "Y"],
    "AEOUT": ["RECOVERED/RESOLVED", "RECOVERED/RESOLVED",
              "NOT RECOVERED/NOT RESOLVED", "RECOVERED/RESOLVED",
              "RECOVERING/RESOLVING", "RECOVERED/RESOLVED",
              "NOT RECOVERED/NOT RESOLVED", "RECOVERED/RESOLVED"],
})

# 1. the listing: what each printed column holds
spec = listing_spec([
    listing_col("TRT01A", width=20, label="Treatment", collapse_repeats=True),
    listing_col("USUBJID", width=12, label="Subject", collapse_repeats=True),
    listing_col(["AGE", "SEX"], label="Age/\nSex", layout="flow"),
    listing_col(["AEBODSYS", "AEDECOD"], width=30,
                label="System Organ Class/\nPreferred Term"),
    listing_col(["ASTDT", "AENDT"], width=11, label="Start/\nEnd"),
    listing_col("AESER", label="Serious"),
    listing_col("AEOUT", width=16, label="Outcome"),
])
pages = as_rtftables(sae, listing=spec, max_rows=30, border="tfl")

# 2. the report: the document around the listing
doc = (
    rtf_document(program="/studies/XYZ-001/programs/tfl/l_sae.py",
                 tokens={"STUDY": "XYZ-001"})
    .rtf_section(
        header=rtf_header([
            {"l": "Ichirio Pharma", "r": "DRAFT"},
            {"l": "Protocol: {STUDY}", "r": "Page {PAGE} of {TOTAL_PAGES}"},
            {"c": ""},
            {"c": "Listing 16.2.7.2"},
            {"c": "Severe Treatment-Emergent Adverse Events"},
            {"c": "<Safety Analysis Set>"}]),
        footer=rtf_footer([
            {"l": "Severe treatment-emergent adverse events, by treatment and subject."},
            {"l": "Age in years at baseline. Ongoing = no end date recorded."},
            {"l": "{PROGRAM_FULL}    Generated on: {DATETIME}"}]))
    .rtf_tables(pages)
)

# 3. the RTF file
generate_rtfreport(doc, "l_sae.rtf")
```

The first page it writes:

<p align="center" markdown>
![Page 1 of the l_sae.rtf the code above writes, opened in a word processor: a running header with Ichirio Pharma, DRAFT, the protocol line and Page 1 of 1, then Listing 16.2.7.2, Severe Treatment-Emergent Adverse Events and the Safety Analysis Set; the Treatment, Subject, Age/Sex, System Organ Class/Preferred Term, Start/End, Serious and Outcome columns between the table rules, each treatment and subject printed once, a blank line between records; under the rule at the foot of the page, the two notes and the program's path with the run date.](assets/rtf-examples/gs_listing.png){ width="720" }
</p>

It is the [Gallery](https://ichirio.github.io/rtfreporter/articles/gallery.html)'s
listing of severe adverse events, on invented records: the RTF is R's, byte
for byte, apart from the run date (`tests/test_samples_vs_r.py`). A listing
is records, not statistics: cells wrap, keys print once, and a record never
splits across pages. See [Listings](listings.md) for the column description
and [Pagination](pagination.md) for the ways to split a table.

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
