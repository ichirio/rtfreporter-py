# Differences from the R package

`rtfreporter` (Python) follows the R package's function names, argument names,
argument order, and defaults as closely as possible.  There are **two
deliberate divergences**, both chosen for Pythonic ergonomics; the sections
after them list where a call's shape, or a result, cannot be R's.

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
- `col_key(part=)`, `rtf_header_source()`'s stub columns
- `paginate_cols(at=, keep=, cut_by=)` and `auto_col_widths(protect_cols=)`
- `as_rtftables(split_rows=)`: the rows to cut before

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
| `rtf_document(font_lang = c(east_asian = "ja"))`, `options(rtfreporter.font_lang = )` | `rtf_document(font_lang={"east_asian": "ja"})`, `rtfreporter_options(font_lang=)` | a dict for a named vector |
| `font = c(latin = "Times New Roman", east_asian = "MS Mincho")`, fonts per script slot (in `rtf_document(font_table = )`, `rtftable()`, `rtf_titles()`, `rtf_footnotes()`, `rtf_header()` / `rtf_footer()`, `rtf_style()`, `rtf_watermark()`) | `font={"latin": "Times New Roman", "east_asian": "MS Mincho"}` | a dict for a named vector; slots `latin`, `hansi`, `east_asian`, `complex` |
| a band or footnote row `list(columns = c(l = , r = ), row_height_twips = , color = , border = , bold = , italic = , underline = )` | `{"columns": {"l": ..., "r": ...}, "row_height_twips": ..., "bold": True, ...}` | a dict for a named list |
| `print(tbl)`, `format(tbl, n = )`, `summary(tbl)`, `plot(tbl)` | `print(tbl)` (also the REPL display), `tbl.format(n=)`, `tbl.summary()` (returns the text), `tbl.plot()` (matplotlib, returns the Axes) | Python's ways of showing an object; the text is R's line for line, except that `Row title: col` gives the 0-based position, and the `Columns:` line is left out when the header is exactly the column names (R: when no `col_header` was given) |
| `plot(<rtf_border_line>)`, `plot(<rtf_border>)`, `plot(<rtf_table_border>)`, `plot(doc, max_pages = )`, `print(<rtfplot>)` | `side.plot()`, `border.plot()`, `table_border.plot()` (each returns the Axes), `doc.plot(max_pages=)` (returns the Figure), `print(fig)` | the same drawings in matplotlib; the figure's text is R's line for line |
| a misspelt argument of a verb (`set_decimal_split(colS = )`) warns and is dropped; a prefix (`col =`) is matched to `cols` | a `TypeError` naming the near miss ("Did you mean 'cols'?"); no prefix matching | Python's keyword arguments: an unknown one cannot be passed, and Python has no partial matching |
| a path the session's native encoding cannot hold (a Japanese name in a C locale) is an error | works | Python's paths are Unicode whatever the locale |
| `rtf_config(font_lang = NA)` removes it | `rtf_config(font_lang=None)` removes it; not given leaves it | Python has no `NA`; as `rtf_config(watermark=None)` |
| `rtf_tables(doc, list(A = t1, B = t2))`, a named list of pages | `rtf_tables(doc, {"A": t1, "B": t2})`: a dict whose values are tables (or lists of pages, or data frames) | a dict whose values are columns is one table, so the values say which it is |
| `rtf_titles(doc, c("Table 1", "Safety"))`, a character vector: one block for every page | `rtf_titles(doc, [["Table 1", "Safety"]])`, or a string for a one-line block | Python has no vector apart from a list, and a list is R's list: one block per page (a flat list of strings that does not match the page count is still read as one block, as before) |
| `rtf_section(doc, page = c(1, 3), secinfo = list(list(header = h1), list(header = h3)))` | `rtf_section(doc, page=[1, 3], header=[h1, h3])` | keyword arguments instead of the list, as for one section |
| `generate_rtfreport(doc, file_path = "t.rtf")` | `file_path=` (and `rtf_document(file=)`) also takes a `pathlib.Path` | Python's path type |
| `doc \|> rtf_tables(t) \|> generate_rtfreport()`, `tbl \|> style_zone(...)` | also `doc.rtf_tables(t).generate_rtfreport()`, `tbl.style_zone(...)`: a method of the same name on `RtfDocument` (`rtf_titles`, `rtf_footnotes`, `rtf_tables`, `rtf_figures`, `rtf_section`, `rtf_layout`, `rtf_config`, `rtf_text_tokens`, `generate_rtfreport`) and `RtfTable` (`set_col_header`, `add_header_row`, `collapse_repeats`, `paginate_cols`, `set_decimal_split`, `style_body`, `style_cols`, `style_header`, `style_zone`, `header_map`, `rtf_columns`, `rtf_header_source`), which calls the function with the object first | case (2): Python has no pipe operator, and nesting the calls reads inside out (#64) |

## R graphics devices (case 1: cannot be the same)

`render_format` other than `"png"` and `png_device` other than `"auto"`: not
available in Python (figures are PNG; other values are an error).

## Missing values and sort order (case 1: cannot be the same)

| R | Python | why |
|---|---|---|
| `catx()` prints a `NaN` as `"NaN"` and drops only `NA` | a float NaN is dropped like `None` / `pd.NA` | pandas marks a missing number with NaN, so printing it would put `NaN` in every listing built from a frame with gaps (`build_listing()` joins with `catx()`) |
| a character `sort_by` follows the session's collation (`order()`; `"a" < "B"` in an English locale) | code-point order (`"B" < "a"`), as R gives under `LC_COLLATE=C` | R's own result changes with the locale, and Python's `locale` collation differs by platform; a byte-identical order needs both sides on code points |

## Argument checks and their messages

An argument R checks is checked here too, with R's message
(`tests/test_arg_checks_vs_r.py` compares them), written in Python's terms:
`None`, `True` and `False` for `NULL`, `TRUE` and `FALSE`, positions 0-based
(`group_col` must be "a whole position (0..1)").  Two differ in kind:

- `as_rtftables(split="rows")` needs `split_rows` (cut positions), as in R;
  for equal-sized pages use `split="group_force"` with `max_rows`.
- `rtf_col_header()` counts its label rows from 1 in its message ("rows 1, 2
  have 2, 3 labels"): they are the arguments in order, not positions.

## Provisional choices (pending a decision)

These follow R as far as Python allows; the shape is not settled yet and may
change before it is:

| R | Python (provisional) |
|---|---|
| `style_body(rows = function(data))`: called once with the whole data frame | both forms: a predicate called once per row with a dict, and R's function of the whole frame; today only the per-row predicate |
| `as_rtftables(read_meta = "labels")` on a data frame: each column's `label` attribute | `df.attrs["labels"]` (a dict of column -> label) for pandas, the column metadata for polars; today the token is accepted and reads nothing |
| `combine_sections(a, "B" = b, c)`: named and unnamed groups in any order | `combine_sections(*groups, {"B": b})`: positional groups plus a dict, since Python cannot interleave positional and keyword arguments; today only keyword groups |
| `assemble_rtf()` / `assemble_folder()` read an `.xlsx` spec or table of contents | through openpyxl, as an optional extra; today a `.csv` or a frame |
| `gt_group` page values | a list of great_tables `GT` objects; today not available (see below) |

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
`RtfDocument` / `RtfTable` methods carry the R functions' own names (see the
table above).
