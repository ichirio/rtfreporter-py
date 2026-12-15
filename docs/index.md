<img class="rtf-home-logo" src="assets/logo.svg" alt="rtfreporter logo: a clinical TFL page" />

# rtfreporter

**A Python toolkit for clinical RTF Tables, Listings and Figures (TLFs).**

Most data frames, table objects and plots become a paginated RTF report through
**`as_rtftables()`** and **`rtfplot()`**, in a few lines. `rtfreporter` takes
care of the clinical layout: column headers repeated on every page, groups
continued with `(Cont.)`, footnotes, column paging for wide tables, and a
layout that stays the same from run to run. It writes the RTF itself, with no
third-party RTF engine, and is a port of the R package
[`rtfreporter`](https://ichirio.github.io/rtfreporter/): same function names,
same arguments, same output.

## Quickstart

```python
import pandas as pd
from rtfreporter import (as_rtftables, generate_rtfreport, rtf_document,
                         rtf_footer, rtf_header, rtf_section, rtf_tables,
                         stub_spec)

# the summary statistics: CDISC pilot ADSL, as on the R package's home page
dm = pd.DataFrame({
    "variable": ["Age (years)"] * 3 + ["Sex, n (%)"] * 2,
    "stat": ["Mean (SD)", "Median", "Min, Max", "F", "M"],
    "Placebo\n(N=86)": ["75.2 (8.59)", "76.0", "52, 89",
                        "53 (61.6%)", "33 (38.4%)"],
    "Xanomeline Low Dose\n(N=84)": ["75.7 (8.29)", "77.5", "51, 88",
                                    "50 (59.5%)", "34 (40.5%)"],
    "Xanomeline High Dose\n(N=84)": ["74.4 (7.89)", "76.0", "56, 88",
                                     "40 (47.6%)", "44 (52.4%)"],
})

# 1. the table: each statistic indented under its variable
table = as_rtftables(dm, stub=stub_spec(["variable", "stat"], label=""))

# 2. the report: the document around the table
report = rtf_document(program="/studies/XYZ-001/programs/tfl/t_dm.py",
                      tokens={"STUDY": "XYZ-001"})
report = rtf_section(
    report,
    header=rtf_header([
        {"l": "Ichirio Pharma", "r": "DRAFT"},
        {"l": "Protocol: {STUDY} (CDISC pilot data)",
         "r": "Page {PAGE} of {TOTAL_PAGES}"},
        {"c": ""},
        {"c": "Table 14.1.1"},
        {"c": "Demographic Characteristics"},
        {"c": "<Safety Analysis Set>"}]),
    footer=rtf_footer([
        {"l": "N = number of subjects in the analysis set; "
              "percentages are based on N."},
        {"l": "SD = standard deviation."},
        {"l": "{PROGRAM_FULL}    Generated on: {DATETIME}"}]))
report = rtf_tables(report, table)

# 3. the RTF file
generate_rtfreport(report, "t_dm.rtf")
```

The page it writes:

<p align="center" markdown>
![The t_dm.rtf the code above writes, opened in a word processor: a running header with Ichirio Pharma, DRAFT, the protocol line and Page 1 of 1, then Table 14.1.1, Demographic Characteristics and the Safety Analysis Set; three arm columns headed with their (N=86), (N=84), (N=84) on a second line; Age (years) with Mean (SD), Median and Min, Max indented under it, and Sex, n (%) with F and M; under the rule at the foot of the page, the notes on N and SD and the program's path with the run date.](assets/rtf-examples/qs_dm.png){ width="720" }
</p>

It is the table on the R package's
[home page](https://ichirio.github.io/rtfreporter/), made here from a data
frame with `as_rtftables()`: the RTF is R's, byte for byte, apart from the
program path and the run date. A great_tables `GT`, a polars frame or a
matplotlib / seaborn / plotnine plot goes in the same way; see
[Get started](getting-started.md).

## Why so little code

1. **No conversion code.** `as_rtftables()` reads almost any object, so there
   is no code to write to convert it: pandas and polars frames, great_tables
   `GT` objects, and the frames tableone, statsmodels and lifelines return.
   `rtfplot()` does the same for plots.
2. **Cell formatting is ready-made.** Functions such as `fmt_count_pct()`,
   `fmt_value_paren()`, `fmt_round()`, `fmt_signif()` and `round_num()` (with
   SAS or R rounding) come with the package. If your specification matches
   them, you do not write them yourself.
3. **Common formats, styles and layouts are built in.** The TFL table style and
   `rtf_style()`, default column widths, decimal alignment
   (`set_decimal_split()`), pagination with repeated headers and continued
   titles, and column paging (`paginate_cols()`) are there to use as they are.

## What goes in

| Input | How |
|---|---|
| pandas / polars `DataFrame` or `Series`, a dict of columns, a list of row dicts | `as_rtftables(x)` directly |
| great_tables `GT` (spanners, styles, row groups, footnotes) | `as_rtftables(gt)` directly |
| tableone, statsmodels, lifelines results | take the frame they hold (`t1.tableone`, `fit.summary2().tables[1]`, `cph.summary`), then `as_rtftables()` |
| matplotlib `Figure` / `Axes`, seaborn, plotnine | `rtfplot(fig)`, or straight into `rtf_figures()` |

See [Importing tables](importing-tables.md) and [Figures](figures.md).

## Install

```bash
pip install rtfreporter          # core (no hard dependencies)
pip install "rtfreporter[all]"   # + pandas, polars, great_tables
```

## Built on the R package

!!! info "Features land in R first"

    New functionality is designed and implemented in the
    [R package](https://ichirio.github.io/rtfreporter/), then ported here. The
    Python package does not add features of its own, so the two cannot drift
    apart.

    **Questions and usage discussion happen in one shared place:**
    [Discussions on the R repository](https://github.com/ichirio/rtfreporter/discussions).
    The Python repository keeps its own
    [issue tracker](https://github.com/ichirio/rtfreporter-py/issues) for
    defects specific to the port.

The exported R functions (R 0.8.2.9026, outside the ARD / plan layer) exist here under the same names, and the
output is checked byte-for-byte against R. The one exception is deliberate:
the R package's ARD / plan layer (`table_plan()`, `plan_*()`,
`normalize_ard()`, `widen_ard()`, …) is not ported because it consumes
`cards` / `cardx` data that exist only in R. See
[Relationship to R](relationship-to-r.md#what-a-faithful-port-means-here).

## Where to next

<div class="grid cards" markdown>

- :material-rocket-launch: **[Get started](getting-started.md)**

    Install and a five-minute tour.

- :material-book-open-variant: **[Articles](articles.md)**

    The full guide index — page setup, borders, pagination, styling, assembly.

- :material-chart-box: **[Worked examples](showcase-dm.md)**

    Production-style demographics and adverse-event tables from real ADaM data.

- :fontawesome-brands-r-project: **[Relationship to R](relationship-to-r.md)**

    How the port is developed, and where to ask questions.

- :material-api: **[API reference](reference.md)**

    Every public symbol, grouped as in the R package.

</div>
