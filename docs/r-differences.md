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
A message that names a position counts it the same way: R's "`paginate_cols(at)`
index 99 out of range (1..7)." is "`paginate_cols(at)` index 98 out of range
(0..6)." here.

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

The `blank_rows` a built table or page holds (`tbl.blank_rows`) keep R's
numbering: `k` is after row `k` and `0` is the top edge, as R stores them.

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
| `print(tbl)`, `format(tbl, n = )`, `summary(tbl)`, `plot(tbl)` | `print(tbl)` (also the REPL display), `tbl.format(n=)`, `tbl.summary()` (returns the text), `tbl.plot()` (matplotlib, returns the Axes) | Python's ways of showing an object; the text is R's line for line, except that `Row title: col` gives the 0-based position |
| `plot(<rtf_border_line>)`, `plot(<rtf_border>)`, `plot(<rtf_table_border>)`, `plot(doc, max_pages = )`, `print(<rtfplot>)` | `side.plot()`, `border.plot()`, `table_border.plot()` (each returns the Axes), `doc.plot(max_pages=)` (returns the Figure), `print(fig)` | the same drawings in matplotlib; the figure's text is R's line for line |
| `print(<rtf_border_line>)`, `print(<rtf_border>)`, `print(<rtf_table_border>)`, `print(<rtf_table_style>)` | `print(x)` / `str(x)`; `repr(x)` stays the dataclass's | Python's two ways of showing an object; the printed text is R's line for line |
| a misspelt argument of a verb (`set_decimal_split(colS = )`), or a field the verb does not have (`style_body(foo = TRUE)`, `style_header(labl = )`), warns and is dropped; a prefix (`col =`) is matched to `cols` | a `TypeError` ("got an unexpected keyword argument 'colS'"); Python 3.13 and later add the near miss ("Did you mean 'cols'?"), earlier versions do not; no prefix matching.  A required argument left out (`rtf_watermark()`, `stub_spec()`) is Python's `TypeError` too, not R's "`text` is required" | Python's keyword arguments: an unknown one cannot be passed, and Python has no partial matching |
| a vector argument (`col_rel_width = c(2, 1, 1)`, `col_header = names(df)`, `drop_cols = c("A", "B")`) | a list, a tuple, a numpy array, a pandas Series or a pandas Index, each giving the same output; a numpy number (`np.int64(2)`) is a number | Python has several vector types where R has one |
| a path the session's native encoding cannot hold (a Japanese name in a C locale) is an error | works | Python's paths are Unicode whatever the locale |
| `rtf_config(font_lang = NA)` removes it | `rtf_config(font_lang=None)` removes it; not given leaves it | Python has no `NA`; as `rtf_config(watermark=None)` |
| `rtf_tables(doc, list(A = t1, B = t2))`, a named list of pages; `as_rtftables(list(A = df1, B = df2))` | `rtf_tables(doc, {"A": t1, "B": t2})`: a dict whose values are tables (or lists of pages, or data frames); `as_rtftables({"A": df1, "B": df2})`: a dict whose values are data frames or GT objects (pages named `"A"`, or `"A.<page name>"`) | a dict whose values are columns is one table, so the values say which it is |
| `rtftable(list(df1, df2))`: several data frames, one table each, under shared widths, borders and styles | `rtftable([df1, df2])`, where each item is a pandas / polars DataFrame or a dict of columns. A dict whose values are all lists or arrays is a data frame; a list of dicts of scalars (`[{"x": 1}, {"x": 2}]`) is a list of records, one row each. The same rule decides what a list given to `rtf_tables()` / `as_rtftables()` is: `rtf_tables(doc, [{"a": [1, 2]}])` is one page, as R's `list(df)` | a list of dicts is Python's usual form of records, so the first item says which it is: a data frame (or a dict of columns) makes the list several tables, a dict of single values makes it rows |
| `rtf_titles(doc, c("Table 1", "Safety"))`, a character vector: one block for every page | `rtf_titles(doc, [["Table 1", "Safety"]])`, or a string for a one-line block | Python has no vector apart from a list, and a list is R's list: one block per page (a flat list of strings that does not match the page count is still read as one block, as before) |
| `rtf_section(doc, page = c(1, 3), secinfo = list(list(header = h1), list(header = h3)))` | `rtf_section(doc, page=[1, 3], header=[h1, h3])` | keyword arguments instead of the list, as for one section |
| `rtf_section(doc, page = c(1, 3), header = list(c(l = "A"), c(l = "B")))`: a header given as a list of rows, with several pages, is read as R's list of section objects, and stops when the lengths differ | the list is one band per page (`header=[h1, h3]`): page 1 gets the band of row `"A"`, page 3 that of `"B"`, and a list of another length stops ("Length of page (2) must match length of header (3)."); for one band of several rows on each page give `header=rtf_header([...])` | a list is Python's only vector, so it is the per-page list of the call above |
| `style <- rtf_table_style(...); style$align <- "left"`: a style is a list, changed in place | a `TableStyle` is frozen: `dataclasses.replace(style, align="left")` or `rtf_table_style_with(style, align="left")` gives the changed copy; a table keeps the style it was given either way | a frozen style can be shared between tables without one changing another's |
| `style_body(rows = function(data))`: a function of the whole data frame | `style_body(rows=lambda d: d["Statistic"] == "Mean")`: called once with the body as a pandas DataFrame (a dict of column lists without pandas), returning one bool per row; a function that fails on the frame or returns one bool is a predicate instead, called with each row as a dict | a function of the frame is R's form; the per-row predicate is Python's usual one, and one function can be both |
| `style_body(rows = ~ Item == "Mean")`, a one-sided formula evaluated in the body (per data frame, per page) | `style_body(rows=lambda r: r["Item"] == "Mean")`, the function forms above, evaluated as R's formula is | case (1), cannot be the same: Python has no formulas |
| `as_rtftables(read_meta = "labels")`: a column's `label` attribute heads it | `df.attrs["labels"]`, a dict of column -> label, on a pandas DataFrame | case (1), cannot be the same for polars: pandas keeps such metadata in `attrs`, but polars has no column-metadata API, so a polars frame has no labels to read |
| `set_blank_rows(df, ...)` returns `df`, its class kept (a tibble stays a tibble), with the positions in its `rtf_blank_rows` attribute | returns a `Frame` with the positions in `Frame.blank_rows`, which `rtftable()` reads | case (1), cannot be the same: polars has no metadata API, and pandas `attrs` are dropped by most operations, so the positions could not ride on the input's own class |
| a great_tables / gt column of floats with no `fmt_*()`: R's gt writes the column as `format()` does, so a column of whole numbers is `6`, `4` (and `21.0`, `22.8` where some value has decimals) | the value as great_tables itself shows it: `6.0`, `4.0` (`21.0`, `22.8` the same) | each table package's own way of showing an unformatted number; with a format (`fmt_number(decimals = 0)`, `fmt_integer()`, ...) both write the same text |
| `combine_sections(a, "B" = b, c)`: named and unnamed groups in any order | `combine_sections(a, {"B": b}, c)`: a dict names its groups at any position, so R's order is kept; `combine_sections(A=a, B=b)` when every group is named | Python cannot put a keyword argument between positional ones |
| `assemble_rtf(toc = "toc.xlsx")`, `assemble_folder(spec_file = "toc.xlsx")`: readxl / writexl | the same, through openpyxl: `pip install rtfreporter[xlsx]` | the xlsx library of each ecosystem; a `.csv` needs nothing |
| `rtf_tables(doc, gt::gt_group(g1, g2))`, `as_rtftables(<gt_group>)`: one table's pages | `rtf_tables(doc, [g1, g2])`, `as_rtftables([g1, g2])`: a list of great_tables `GT` objects | great_tables has no multi-table container |
| `rtftable(col_header = c("  Cat", g1 = "G1", "g2"))`: a label row with some labels named (placed on that column) and some not (placed at their position, or on the column they name) | `col_header={"g1": "G1"}`: a dict names every label it holds; the columns it leaves out keep their own name, and a row that names none is a list (positional) | a dict has no unnamed entries, so a row cannot mix the two; nor, with one key per column, can two labels target one column (R's "targeted twice") |
| `set_col_header(values = , by = "name")`, `header_map()`'s `name`: the page list's unique names (`"Per 1...1"`, `"Per 1...2"`) | each page's `.name`, the base name its group gives it (`"Per 1"` on both): the pages of one group share a `values` row | a Python list has no names (see `test_r_paginate_names.py`) |
| `header_map()` returns a data frame (no cell: a zero-row frame with the same columns) | a list of records, one dict per cell with the same keys (no cell: `[]`); `pandas.DataFrame(header_map(x))` makes it a table | no data-frame dependency in the core, as `rtf_text_tokens()` |
| `generate_rtfreport(doc, file_path = "t.rtf")` | `file_path=` (and `rtf_document(file=)`) also takes a `pathlib.Path` | Python's path type |
| `doc \|> rtf_tables(t) \|> generate_rtfreport()`, `tbl \|> style_zone(...)` | also `doc.rtf_tables(t).generate_rtfreport()`, `tbl.style_zone(...)`: a method of the same name on `RtfDocument` (`rtf_titles`, `rtf_footnotes`, `rtf_tables`, `rtf_figures`, `rtf_section`, `rtf_layout`, `rtf_config`, `rtf_text_tokens`, `generate_rtfreport`) and `RtfTable` (`set_col_header`, `add_header_row`, `collapse_repeats`, `paginate_cols`, `set_decimal_split`, `style_body`, `style_cols`, `style_header`, `style_zone`, `header_map`, `rtf_columns`, `rtf_header_source`), which calls the function with the object first | case (2): Python has no pipe operator, and nesting the calls reads inside out (#64) |

## R graphics devices (case 1: cannot be the same)

`render_format` other than `"png"` and `png_device` other than `"auto"`: not
available in Python (figures are PNG; other values are an error).  So there
is no `png_device` option either: `rtfreporter_options()` lists R's options in
R's order without it (and without `ard_pipe`, which belongs to the ARD
builders).  For the same reason `rtfplot()` reads PNG and JPEG files, not EMF
("rtfplot supports PNG and JPEG files only.", R's message without EMF).

## Missing values and sort order (case 1: cannot be the same)

| R | Python | why |
|---|---|---|
| `catx()` prints a `NaN` as `"NaN"` and drops only `NA` | a float NaN is dropped like `None` / `pd.NA` | pandas marks a missing number with NaN, so printing it would put `NaN` in every listing built from a frame with gaps (`build_listing()` joins with `catx()`) |
| `as_rtftables(na = )` writes an infinite number into the page data as the string `"-Inf"` / `"Inf"` | the page data keeps it a float (`-inf`); the written cell is R's, `-Inf` / `Inf`, byte for byte | a page's data keeps a number a number, as for every other value |
| a character `sort_by` follows the session's collation (`order()`; `"a" < "B"` in an English locale) | code-point order (`"B" < "a"`), as R gives under `LC_COLLATE=C` | R's own result changes with the locale, and Python's `locale` collation differs by platform; a byte-identical order needs both sides on code points |

## Argument checks and their messages

An argument R checks is checked here too, with R's message
(`tests/test_arg_checks_vs_r.py` compares them), written in Python's terms:
`None`, `True` and `False` for `NULL`, `TRUE` and `FALSE`, positions 0-based
(`group_col` must be "a whole position (0..1)"), a nested key as a dict has it
(`toc_style.title.size`, R `toc_style$title$size`) and a dict row's keys as
`columns=` (R `columns =`).  R's `NA` has no Python value (`None` is R's
`NULL`), so a check R makes of `NA` has no Python case.  These differ in kind:

- `as_rtftables(split="rows")` needs `split_rows` (cut positions), as in R;
  for equal-sized pages use `split="group_force"` with `max_rows`.
- A listing's `wrap` function must return "a non-empty list of lines" (R: "a
  non-empty character vector of lines"); a str is one line, as R's string.
- A message names the Python form of what R names: `RtfDocument` for "an
  rtf_document object", a data frame (pandas / polars / dict of columns) for
  `data.frame`, a dict for a named list or vector, a list or a string for a
  character vector, `cover.title` for `cover$title`, `position=` for
  `add_header_row(.position = )`, `round()` for `base::round()`, `math.inf`
  for `Inf`, "or None for none" for "or NULL / NA for none".  A choice argument given a non-string
  gives the one "should be one of" message where R's `match.arg()` has
  others, and an unknown argument is Python's `TypeError`.
- `rtf_col_header()` counts its label rows from 1 in its message ("rows 1, 2
  have 2, 3 labels"): they are the arguments in order, not positions.  The
  header and footer bands, and the title and footnote rows, count their rows
  from 1 too ("`rtf_footnotes()` row 2's ..."), R's text word for word, though
  a Python list of rows is indexed from 0: the message names the second row.

## Page values from R-only sources (case 1: cannot be the same)

In R a `{<column>}` token can also take its page's value from the source
object: a tfrmt `page_plan` note on a `gt_group` member, or an rtables page's
`page_titles`.  A list of great_tables `GT` objects takes the place of a
`gt_group` (see above), but tfrmt and rtables do not exist in Python, so these
sources do not exist here.  Page values
come from what the port does have: `split="by_value"` with `group_col`,
`page_by`, and the `by_value` + stub path (#39).

## Table objects of R-only packages (case 1: cannot be the same)

R's `as_rtftables()` reads table objects of R packages: gtsummary, rtables /
tern, rlistings, tfrmt, flextable and huxtable.  These packages have no Python
form, so the R reports made from them cannot be made here.  The same report
is made from a pandas / polars DataFrame or a great_tables `GT` (see
[Importing tables](importing-tables.md) and the showcase pages
[Demographics](showcase-dm.md) and [Adverse events](showcase-ae.md)).

## Pictures drawn by each ecosystem (case 1: cannot be the same)

A figure drawn by ggplot2 or R graphics in R is drawn by matplotlib (or
plotnine, or a drawing function) here (see `rtfplot()` above), so the PNG bytes
embedded in the RTF differ.  Everything around the picture -- the page, the
titles, the footnotes, the picture's size and placement -- is R's byte for
byte; the parity tests compare figure reports with the picture data masked.

## R features newer than this release

R 0.9.1's band-wrap message (#1207: a page band line that may wrap on a full
page is said once, with how much to lower `max_rows`) is not in 0.8.x; it
comes with the next port.

## Everything else matches R

The module-level functions (`rtf_document`, `rtf_tables`, `rtf_header`,
`rtf_border`, `generate_rtfreport`, ...) mirror the R exports.  The Python class
names (`RtfTable`, `RtfDocument`, `ColSpec`, ...) are Python-only types — R has
no exposed classes (it is pure S3), so there is nothing to match — and the
`RtfDocument` / `RtfTable` methods carry the R functions' own names (see the
table above).
