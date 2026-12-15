# Differences from the R package

`rtfreporter` (Python) follows the R package's function names, argument names,
argument order, and defaults as closely as possible.  There are **two
deliberate divergences**, both chosen for Pythonic ergonomics.

For how the two projects relate — the R-first development policy, the shared
Discussions forum, and the adapter differences forced by the ecosystem — see
[Relationship to R](relationship-to-r.md).

## 1. Indices are 0-based

Every index-taking argument is **0-based** (R is 1-based).  A column *name* may
be used anywhere an index is accepted.  This applies to, among others:

- `drop_cols`, `sort_by`, `group_col`, `collapse_repeats`, `stub_spec(vars=)`
- `col_cell(pos=...)` — the R **inclusive** two-element range semantics are
  kept, just 0-based: `col_cell((1, 3), "Treatment")` spans columns 1, 2, and 3.
  Validation requires `start >= 0` and `start <= end`.
- `row_title`
- `cell_styles` row keys

For example, R's `col_cell(pos = c(2, 5), "Treatment")` becomes
`col_cell((1, 4), "Treatment")` in Python.

## 2. `blank_rows` sentinels are named constants

R uses magic integers for the two special blank-row positions: `0` = *before
the first row* and `-1` = *after the last row*.  Python replaces these with two
**distinct, importable sentinel objects** so a stray `-1` cannot be silently
misread:

```python
from rtfreporter import rtftable, BEFORE_FIRST, AFTER_LAST

rtftable(data, blank_rows=[BEFORE_FIRST, 2, AFTER_LAST])
```

A bare integer position is **0-based** and means "insert a blank row *after*
data row `i`".  A bare negative integer raises an error pointing at
`AFTER_LAST`.

### R → Python mapping

| R `blank_rows`          | Python `blank_rows`      |
| ----------------------- | ------------------------ |
| `0`                     | `BEFORE_FIRST`           |
| `k` (1-based, after row `k`) | `k - 1` (0-based int) |
| `-1`                    | `AFTER_LAST`             |

So R's `blank_rows = c(0, 2, -1)` (before first; after data row 2; after last)
becomes Python `blank_rows=[BEFORE_FIRST, 1, AFTER_LAST]`.

## Where the shape of a call differs

A few calls take a Python-shaped argument where R's would not translate. Each
does the same job as its R counterpart:

| R | Python | why |
|---|---|---|
| `rtf_section(doc, page, secinfo = list(header = , footer = ))` | `rtf_section(doc, page, header=, footer=, watermark=)` | keyword arguments instead of a list; `page=None` means "from the next page" |
| `rtf_header_source()` returns R source (`set_col_header(...) \|> style_zone(...)`) | returns Python statements on a table named `tbl` | the snippet has to run in the language you paste it into |
| `rtfplot()` draws a ggplot2 / lattice / grid object | draws a matplotlib figure, a plotnine plot, or a drawing function | the plotting libraries of each ecosystem |
| `listing_code()`, `listing_wrap_code()` write R source | write Python source | as above |
| `{PROGRAM}` is found from `source()`, `Rscript`, knitr or RStudio | found from the script Python runs, then a Jupyter notebook | each language's way of running a program; a name with no extension is completed with `.py` / `.ipynb` instead of `.R` / `.Rmd` / `.qmd` |
| `rtf_document(tokens = list(STUDY = ))`, `options(rtfreporter.tokens = )` | `rtf_document(tokens={"STUDY": ...})`, `rtfreporter_options(tokens=)` | a dict for a named list |
| `rtf_text_tokens()` returns a data frame | returns a list of row dicts (`token`, `kind`, `when`, `description`, `example`) | no data-frame dependency in the core |
| `assemble_rtf(toc = <data.frame or .xlsx / .csv>)` | `toc=<list of dicts, a pandas / polars DataFrame, or a .csv path>` | the spec file is a `.csv` here |
| `rtf_document(font_lang = c(east_asian = "ja"))`, `options(rtfreporter.font_lang = )` | `rtf_document(font_lang={"east_asian": "ja"})`, `rtfreporter_options(font_lang=)` | a dict for a named vector.  R's fonts per script slot (`font = c(latin = , east_asian = )`) are not ported, so `font_lang` sets the document languages (`\deflang`, `\deflangfe`, `\adeflang`) and the latin language's `\fcharset` |
| `rtf_config(font_lang = NA)` removes it | `rtf_config(font_lang=None)` removes it; not given leaves it | Python has no `NA`; as `rtf_config(watermark=None)` |
| `generate_rtfreport(doc, file_path = "t.rtf")` | `file_path=` (and `rtf_document(file=)`) also takes a `pathlib.Path` | Python's path type |
| `doc \|> rtf_tables(t) \|> generate_rtfreport()`, `tbl \|> style_zone(...)` | also `doc.rtf_tables(t).generate_rtfreport()`, `tbl.style_zone(...)`: a method of the same name on `RtfDocument` (`rtf_titles`, `rtf_footnotes`, `rtf_tables`, `rtf_figures`, `rtf_section`, `rtf_layout`, `rtf_config`, `rtf_text_tokens`, `generate_rtfreport`) and `RtfTable` (`set_col_header`, `add_header_row`, `collapse_repeats`, `paginate_cols`, `set_decimal_split`, `style_body`, `style_cols`, `style_header`, `style_zone`, `header_map`, `rtf_columns`, `rtf_header_source`), which calls the function with the object first | case (2): Python has no pipe operator, and nesting the calls reads inside out (#64) |

## R graphics devices (case 1: cannot be the same)

EMF output (R's devEMF) and R's ragg / png devices are not supported in
Python; figures are PNG.  `rtfplot()` and `rtf_figures()` keep R's
`png_device` (only `"auto"`) and `render_format` (only `"png"`) for parity.

## Page values from R-only sources (case 1: cannot be the same)

In R a `{<column>}` token can also take its page's value from the source
object: a tfrmt `page_plan` note on a `gt_group` member, or an rtables page's
`page_titles`.  Python has no `gt_group` (great_tables has no multi-table
container) and no rtables, so these sources do not exist here.  Page values
come from what the port does have: `split="by_value"` with `group_col`,
`page_by`, and the `by_value` + stub path (#39).

## Everything else matches R

The module-level functions (`rtf_document`, `rtf_tables`, `rtf_header`,
`rtf_border`, `generate_rtfreport`, ...) mirror the R exports.  The Python class
names (`RtfTable`, `RtfDocument`, `ColSpec`, ...) are Python-only types — R has
no exposed classes (it is pure S3), so there is nothing to match — and the
fluent `RtfDocument` methods are an additional convenience layer over the
R-named functions.
