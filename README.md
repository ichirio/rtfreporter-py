# rtfreporter <img src="https://ichirio.github.io/rtfreporter-py/assets/logo.svg" align="right" height="120" alt="rtfreporter logo — a clinical TFL page" />

[![PyPI version](https://img.shields.io/pypi/v/rtfreporter.svg)](https://pypi.org/project/rtfreporter/)

**A Python toolkit for clinical RTF Tables, Listings and Figures (TLFs).**

Most data frames, table objects and plots become a paginated RTF report through
**`as_rtftables()`** and **`rtfplot()`**, in a few lines. `rtfreporter` takes
care of the clinical layout: column headers repeated on every page, groups
continued with `(Cont.)`, footnotes, column paging for wide tables, and a
layout that stays the same from run to run. It writes the RTF itself, with no
third-party RTF engine, and is a port of the R package
[`rtfreporter`](https://ichirio.github.io/rtfreporter/): same function names,
same arguments, same output.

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

## Install

```bash
pip install rtfreporter          # core (no hard dependencies)
pip install "rtfreporter[all]"   # + pandas, polars, great_tables
```

The R package: [GitHub](https://github.com/ichirio/rtfreporter),
[documentation](https://ichirio.github.io/rtfreporter/).

## Quickstart

```python
import pandas as pd
from rtfreporter import (as_rtftables, rtf_document, rtf_footer, rtf_header,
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
report = (
    rtf_document(program="/studies/XYZ-001/programs/tfl/t_dm.py",
                 tokens={"STUDY": "XYZ-001"})
    .rtf_section(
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
    .rtf_tables(table)
)

# 3. the RTF file
report.generate_rtfreport("t_dm.rtf")
```

A great_tables `GT`, a polars frame or a matplotlib / seaborn / plotnine plot
goes in the same way; see
[Get started](https://ichirio.github.io/rtfreporter-py/getting-started/).

## Sample data and showcase

Two production-style clinical tables are included, built from real ADaM data
and validated against the R implementation:

```bash
python examples/showcase_dm.py   # Table 14.1.1 demographics
python examples/showcase_ae.py   # Adverse events by SOC / preferred term
```

`examples/data/{adsl,adae}.csv` is a subset of
[pharmaverseadam](https://pharmaverse.github.io/pharmaverseadam/) (Apache-2.0,
derived from the CDISC pilot study), vendored so the examples run with no R and
no network -- see `examples/data/README.md` for provenance. Prefer generated
data? `examples/adam_synthetic.py` is a seeded drop-in with the same columns.

## Documentation

Full documentation, including per-topic guides and the API reference, lives at
<https://ichirio.github.io/rtfreporter-py/>.

Runnable end-to-end examples are in [`examples/`](https://github.com/ichirio/rtfreporter-py/tree/main/examples):
`demographics.py`, `pagination.py`, and `styling.py`.

## Citation

If rtfreporter helps your work, please cite it. GitHub's "Cite this
repository" button reads [`CITATION.cff`](https://github.com/ichirio/rtfreporter-py/blob/main/CITATION.cff):

> Masui Y (2026). rtfreporter: Clinical RTF Reporting Toolkit for Tables,
> Listings and Figures (Python port). https://github.com/ichirio/rtfreporter-py

## Acknowledgements

- This package is a port of the R package
  [rtfreporter](https://github.com/ichirio/rtfreporter), by the same author;
  its API and output are kept in step with it.
- It reads tables built with [pandas](https://pandas.pydata.org/),
  [polars](https://pola.rs/) and [great_tables](https://posit-dev.github.io/great-tables/),
  and embeds figures drawn with [matplotlib](https://matplotlib.org/); the
  tables and figures themselves are their work.
- The example data are a subset of
  [pharmaverseadam](https://pharmaverse.github.io/pharmaverseadam/)
  (from the CDISC pilot study; see [`examples/data/README.md`](https://github.com/ichirio/rtfreporter-py/blob/main/examples/data/README.md)).

rtfreporter is an independent project and is not affiliated with, or endorsed
by, the authors of these packages.

## License

Apache-2.0. See [LICENSE](https://github.com/ichirio/rtfreporter-py/blob/main/LICENSE).
