# Changelog

All notable changes to this project are documented here.  The format is based
on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

The version is **0.8.1.dev0**.

### Added

- `ard()` takes `denominator=` (the population frame, e.g. ADSL), `subject=` and
  `header_n=` (default `True`).  The header N (BIGN) is counted from the population,
  with distinct subjects when `subject` is given; an arm with no rows in `data` still
  gets its header N rows.  Repeated subjects in `data` with no `denominator` is a
  `ValueError` naming both fixes.  A `Count` with no `denominator` of its own uses the
  one of `ard()` (`Count`'s default is now `None`, meaning that, else `"column"`).
  Checked against cards (`header_n_population`).

- `ard_bind(*ards, output_id=, analysis_id=, population_id=)` combines ARDs: rows in
  input order, the union of columns and `levels` (a level-order conflict is an error
  naming the variable), IDs filled in where missing.  Rows that differ in an ID are
  kept; the same key twice, IDs included, is an error.
- The ARD is an independent subpackage, `rtfreporter/ard/`, that imports nothing
  else from rtfreporter, with a public typed contract: `ARD_SCHEMA_VERSION` (`"1"`),
  the column specification `COLUMNS`, `Ard.schema` and the `ArdLike` protocol.  The
  table entry points read an `Ard` through `to_records()`, `columns` and `levels`
  (the private `_as_read()` hook is gone); output and values are unchanged (#51).
- `ard()`, the `Summary` operation and the `Ard` container: build the analysis results
  data (ARD) that R rtfreporter's plan engine reads, from a pandas / polars
  frame, a dict or a list of records.  This release has the summary operation
  (`N`, `mean`, `sd`, `median`, `p25`, `p75`, `min`, `max`); the columns and
  `stat_name` values are cards', and the header-N rows (the `by` variable's
  `n` / `N` / `p` and `..ard_total_n..`) are always added.  Quartiles are R's
  `quantile(type = 2)`; `sd` is `n - 1` and missing below two values.  An
  `Ard` converts to records, a dict of columns or pandas, and is accepted by
  the table entry points.  See [ARD builders](docs/ard.md).
- `data-raw/ard_oracle/ard_oracle_r.R` and `tests/test_ard_vs_r.py`: the R
  (cards 0.9.0) oracle for these values.
- The `Count` operation of `ard()`: `n`, `N` and `p` per level of categorical
  variables (`cards::ard_tabulate()`), `values=` to output chosen levels
  (`ard_tabulate_value()`), and `denominator=` `"column"` (default), `"row"`,
  `"cell"` or a data frame.  Levels follow `levels=`, a pandas Categorical /
  polars Enum order, `False` / `True` for a `bool` column, then the observed
  values; a declared level with no rows has `n = 0`; a missing value is not a
  level and not in `N`.  `Count` and `Summary` can share one `operations` list.
- `Ard.levels`: the level definitions, a read-only `{column: (level, ...)}` for each
  counted variable and the `by` variable, with unobserved levels, in the order the
  rows use.  `to_pandas()` keeps it in `df.attrs["ard_levels"]`; cells stay plain values.
  Compared with R in the oracle (11 new cases).

## [0.8.0] — 2026-12-21

The first release on PyPI.  The ARD builders (`ard()`, `ard_bind()`, `Ard`,
`Summary`, `Count`) stay in the repository but are not in this release: they
are to become a package of their own.

### Added

- R's piped verbs are also methods of the same name (#64), listed in
  docs/r-differences.md as case (2): `RtfDocument.rtf_titles()`, `rtf_footnotes()`,
  `rtf_tables()`, `rtf_figures()`, `rtf_section()`, `rtf_layout()`, `rtf_config()`,
  `rtf_text_tokens()`, `generate_rtfreport()`, and `RtfTable.set_col_header()`,
  `add_header_row()`, `collapse_repeats()`, `paginate_cols()`, `set_decimal_split()`,
  `style_body()`, `style_cols()`, `style_header()`, `style_zone()`, `header_map()`,
  `rtf_columns()`, `rtf_header_source()`.  `x.verb(...)` is `verb(x, ...)`, so
  `rtf_document().rtf_tables(t).rtf_titles([...])` chains as R's `|>` does.
- `generate_rtfreport(doc)` with no file (no `file_path` and no
  `rtf_document(file=)`) returns the RTF text instead of raising, as R 0.9.1 does
  (rtfreporter#1174).  The cross-check now compares this text with R's files.

- `assemble_rtf()` follows R 0.9.0's table of contents (#20).  `toc_style=`
  (default the option `toc_style`) sets the size and boldness of the title,
  headings and entries, the blank line below the title (`gap`) and the indent
  of each level (`indent`, twips; 0 puts every level flush left); an entry's
  `hanging` lines its wrapped lines up after its number (`True`) or a given
  number of twips in.  `toc_title=` takes a newline as a line break, fills
  the tokens as a page's title does (the session's own, `{DATETIME}`,
  `{PROGRAM}`, `{AUTO_PAGE}` ...) and, as a one-key dict named `l` / `c` /
  `r`, aligns the title.  A table of contents that does not fit one page goes
  on to as many as it needs (`\pagebb` starts each later one), and the cached
  page numbers, the `book_page` and `{AUTO_TOTAL_PAGES}` totals count them.
  The title reader behind `toc="auto"`, a table row with no `label` and
  `assemble_folder()` is R's: the title rows joined with two spaces
  (`"Table 14.1.1  Demographics"`, not the first row alone).  A table of
  contents needs only the column `file`.

- The three R 0.9.0 style keys `rtf_style()` accepted but did not render are
  rendered now (#27).  `cell_padding_top_twips` / `cell_padding_bottom_twips`
  (also arguments of `rtftable()`, `rtf_table_style()`, `rtf_header()` and
  `rtf_footer()`, and the `rtfreporter.*` options) are written into every cell
  definition of the content table, the page header / footer, and the title and
  footnote tables, as Word writes them (`\clpadl` is the top padding,
  `\clpadb` the bottom); blank separator rows take none.  The band `color`
  (`rtf_header(color=)` / `rtf_footer(color=)`, the shared `rtf_style(color=)`
  and a header / footer section's) colours the band's text and joins the
  colour table.  A title block's `border` (`rtf_titles(border=)`, the `titles`
  section of `rtf_style()`) is the whole block's -- `top` above the first row,
  `bottom` below the last, `inside_h` between rows -- and is drawn in the table
  form (`title_format="table"`); the text form ignores it and warns.  Five
  cross-check cases, rendered by R 0.9.0, pin the output byte for byte.
- `fmt_count_pct()` takes R 0.9.0's input checks (R #765): a `count` that is not
  whole (`5.7`) is a `ValueError`; `nbsp` must be a string and `pct_sign` a
  bool (`TypeError`); with `pct_unit="fraction"` a `pct` above 1 warns once per
  session that it will print 100 times too large.  `tests/test_count_pct_vs_r.py`
  compares the rounding and width branches with R's output.
- `assemble_rtf()` orders file names with R's `.natural_key` (a run of digits after its
  length, leading zeros dropped), so long digit runs sort as in R (#48).  New golden:
  `tests/xcheck_golden/assemble/natural_order.txt`.

### Fixed

- `examples/assemble.py` runs to the end again: its last check expected the
  old `toc="auto"` entry ("Table 14.1.1"), not R's title rows joined with two
  spaces.  A test now runs the example (#86).

### Changed

- Docs and examples: the other blocks that rebuilt the document one
  reassignment at a time (`doc = rtf_tables(doc, ...)`) chain the same-name
  methods as the Quickstart does: Adding content, Document API (the worked
  example), Figures, Listings, Pagination, Section splitting, the DM showcase,
  and `examples/assemble.py`, `showcase_dm.py`, `showcase_ae.py`.  The RTF
  they write is byte-identical.
- Docs site: the Quickstart (home page and README) builds the report as one
  chain of the same-name methods, `rtf_document(...).rtf_section(...)
  .rtf_tables(table)`, instead of reassigning `report` step by step, and
  writes it with `report.generate_rtfreport()`; the RTF is unchanged.
- Docs site: the home page Quickstart (and the README's) is the R package's
  home-page table, made with `as_rtftables(stub=stub_spec(...))`: arm headers
  with `(N=xx)` on a second line, each statistic indented under its variable,
  and the notes under the page footer's rule; its RTF is R's, byte for byte,
  apart from the program path and the run date.  New `qs_dm.png`.
- Docs site: the header shows a hex mark with no text (`assets/logo-mark.svg`)
  instead of the full hex logo, whose text read as a blob at the header's size;
  the full logo sits large beside the home page title, as on the R package's site.
- Docs site: the home page Quickstart and Get started's first example show a
  picture of the RTF page their code writes, as the R package's site does;
  `data-raw/docs_shots.py` runs that exact code and makes the pictures
  (LibreOffice to PDF, `pdftoppm`, cropped as R's `data-raw/rtf_png.R` does).

- **Removed** the old differently-named `RtfDocument` methods and `to_rtf()`, as
  decided in #64 (no aliases or deprecation: the package is not on PyPI yet).
  Use R's names, as functions or as the same-name methods:

  | Removed | Use |
  |---|---|
  | `RtfDocument.titles()` | `rtf_titles()` |
  | `RtfDocument.footnotes()` | `rtf_footnotes()` |
  | `RtfDocument.add_table()`, `add_tables()` | `rtf_tables()` |
  | `RtfDocument.add_figure()` | `rtf_figures()` |
  | `RtfDocument.add_section()` | `rtf_section()` (`from_page=` is `page=`) |
  | `RtfDocument.save()`, `save()` | `generate_rtfreport()` |
  | `RtfDocument.to_rtf()`, `to_rtf()` | `generate_rtfreport()` with no file, which returns the RTF text |

  `RtfTable.copy()` stays (case 1).  Docs, examples and tests use R's names.
- `blank_rows=` (in `rtftable()` and `as_rtftables()`): a position past the
  table's last row is an error naming the positions and the table's row count,
  as in R (`` `blank_rows` position 9 out of range: the table has 5 rows ... ``);
  before, it was dropped without a message (#75).
- `blank_rows=` (in `rtftable()` and `as_rtftables()`): a position that is not
  a whole number, such as 2.5, is an error naming it, as in R
  (`` `blank_rows` positions must be whole numbers (0 before the first row, ...), not 2.5. ``);
  before, it was truncated (#79).

- Docs: the home page, Get started and the README lead with `as_rtftables()` /
  `rtfplot()` (frames, table objects and plots straight to RTF), say why so
  little code is needed (no conversion code, ready-made cell formatting, built-in
  formats, styles and layouts), list the inputs, and use R's function names in
  their examples, with fictional data and one non-clinical example (#29).

- `as_rtftables(blank_rows=)`: an integer position (and `BEFORE_FIRST` /
  `AFTER_LAST`) counts rows of the whole body, not of each page, as in R 0.9.0
  (R #1028).  Each blank is placed once, on the page its row lands on, at that
  page's foot when the row ends it; a page no position falls on gets none.
  `page_by` slices the positions into each partition.  Under
  `count_blank_rows=True` a blank before the first row takes a row of page 1, a
  position the cut leaves at the top of a later page is dropped, and a page of
  blank rows alone is not made.  With `split="by_value"` and a stub, each value's
  page is a body of its own, as in R.  Checked against R (`blank_rows_whole_body*`,
  `blank_rows_by_value_stub`) (#39).
- docs/r-differences.md: page values from R-only sources (a `gt_group` member's
  tfrmt note, an rtables page's `page_titles`) are listed as case (1) (#39).

- The header / footer band's border and the footnote block's border are one zone,
  as in R 0.9.0: `top` on the first row, `inside_h` between rows, `bottom` on the
  last row, and `left` / `right` / `inside_v` on each row's cells (before, the whole
  border went on the first row only).  A band's last cell ends at the band's width
  when the width does not divide evenly among its cells.  Checked against R
  (`band_zone_border`) (#46).
- Tests: `tests/test_r_formals_parity.py` compares each ported function's argument
  names and order with R v0.9.0's formals (`data-raw/r_api/r_formals.json`); the
  known gaps are listed in the test and it fails when one closes.
- Table inputs keep the level order of a pandas Categorical and a polars
  Enum column (`Read.levels` in `rtfreporter._inputs`); a polars Categorical has
  no fixed order in polars 2, so it gives none, and one column failing no longer
  drops the others' levels (#56); the rendered tables are unchanged.

### Changed: R 0.9.0's argument names, order and defaults (#49)

Every ported function now takes R v0.9.0's arguments, by name and in R's
order (`tests/test_r_formals_parity.py` lists no gap).  **Breaking:**

- `generate_rtfreport(doc, file_path=None, overwrite=True, program=None,
  program_fallback=None, report=None)`: the first argument is `doc` again, as in
  R; `report=` is kept as a superseded alias, last, as R keeps it (R #594).
  **`overwrite` now defaults to `True`**, as in R: a report program is run
  again and again, so an existing file is written over; pass `overwrite=False`
  to stop when the file is there.  A non-bool `overwrite` is an error.
- `rtf_document()` takes R's order, `font_table, color_table, page, watermark,
  program, tokens, program_fallback, font_lang, style, file`, and
  `rtf_config()` takes `doc, font_table, color_table, page, watermark,
  font_lang, style`.  A call that passed `page` or `style` by position changes
  meaning; by name it is unchanged.
- `rtf_header()` / `rtf_footer()` take R's order: `rows, border, width_twips,
  width, row_height_twips, font_size_half_points, font, markup,
  cell_padding_left_twips, cell_padding_right_twips, cell_padding_top_twips,
  cell_padding_bottom_twips, drop_empty_rows, color`.  A call by position past
  `border` changes meaning.

Added:

- `rtf_document(file=)`: the RTF file the document is written to;
  `generate_rtfreport(doc)` writes there when it is given no `file_path`.
- `rtf_document(font_lang=)` / `rtf_config(font_lang=)` and the `font_lang`
  option: a language per font slot (`{"east_asian": "ja"}`), written as R
  writes it (`\deflang` / `\deflangfe` / `\adeflang` and the latin language's
  `\fcharset`).  R's fonts per script slot are not ported.
- `rtf_table_style(border_group=)`: a rule under the last row of each row group
  that `as_rtftables(group_col=, group_by=)` finds, the groups found on the
  whole body before it is cut into pages; a cell's own border goes over it and
  `border_last_row` wins on a page's last row.  The output is byte-identical to
  R's.
- `rtf_figures(render_width=, render_height=, render_dpi=, png_device=,
  render_format=)` draw its plot objects as `rtfplot()` does; a file path
  ignores them.
- `rtfplot(png_device=, render_format=)` and `rtf_figures()`'s, for R parity:
  `png_device` takes `"auto"` only and `render_format` `"png"` only (`None`
  means each); any other value is an invalid-value error.  EMF output (R's
  devEMF) and R's ragg / png devices are not supported in Python; figures are
  PNG.
- `fmt_value_paren(rounding=)`: how a parenthetical of 100 or more is rounded
  (`"r"` / `"sas"`; `None` reads the `rounding` option).  It used Python's
  `round()` before.

### Changed: R 0.9.0's defaults and output

Every xcheck golden is re-rendered by R v0.9.0 (0858f0d), and the port
writes the same bytes:

- The default font is Courier New (R #723).
- A table that gives no widths sizes the row-heading columns by their
  content and shares the rest equally (`default_col_widths()`, R 4c05c50);
  `paginate_cols()` splits on the whole table's default widths.
- A number that rounds to zero prints without a minus sign ("-0" is gone),
  and `rounding=` ignores case.
- Non-ASCII characters are written as signed 16-bit `\uN?`, with a
  surrogate pair above U+FFFF (R #829).
- Listings: a record's lines are one value when repeats are blanked (a
  wrapped key no longer makes the next key look new), and a continuation
  row that heads a page blanks its first record's repeat.
- `rtftable(border=)` puts the top rule above the column-name header even
  when no `col_header` is given (R #871).
- `style_header()` column styling also reaches label rows an earlier call
  turned into cells (R #872).
- Header and footer bands open with the document font (`\f0`).
- A gt spanner is centred, as gt prints it, unless `tab_style()` aligns it
  (R #1023).
- `align_count_pct` keeps a percent's own decimals ("9.96" stays "9.96",
  R #969).
- `assemble_rtf()` / `assemble_folder()` number every page of the assembled
  file in one Arabic sequence from its first page, and the total counts all
  pages: a cover is page 1, the table of contents comes next, then the
  inputs, with no restart (R #1049).  The table of contents' cached page
  numbers, `{AUTO_PAGE}` / `{AUTO_TOTAL_PAGES}` and `book_page` follow it.
  The cover and TOC pages have 0.75 in left and right margins (R #1112),
  the TOC's page numbers end at the right margin (R #967), every entry has
  a right indent before the page-number column and `\keep` (R #1056), and
  no level is indented (R #1068).

### Added: flow placement (R 0.9.0)

`rtf_tables()` puts a table on the page before it, and `rtf_layout()` shows
the pages:

- `rtf_tables(page_break=, first_rows=, space_before=, cont_title=)`.
  `page_break=False` puts a table under the content before it, on the page
  that one ends on; nothing is measured, and what does not fit the reader
  carries to the next page.  `first_rows` puts that many rows of the table
  on the shared page and paginates the rest (a data frame through
  `as_rtftables(first_rows=)`, a built `RtfTable` cut there); `space_before`
  is the empty lines between the two; `cont_title` is a line under the
  title of each later page of a table.  A table's own later pages and the
  document's first content always begin a page.
- `rtf_figures(page_break=, space_before=)`, the same for a figure.
- `as_rtftables(first_rows=)`: the first page holds those rows, a group the
  cut falls in goes on with its `cont_label` row.
- `rtf_layout(doc)` returns the document's blocks as printed pages
  (`pages`, `n_blocks`, `paper`; each page its `segments`, with the page's
  `number`, `section` and `section_label`); `print()` of it shows one line
  per block.  The sections an `auto_section` heading opens, and the page
  numbers `rtf_section(page=)` counts, are now read from it: a page has one
  heading, that of the first table on it that has one.

The rest of R 0.9.0's flow placement (#39):

- **Page values.**  A table cut into pages on a column --
  `as_rtftables(split="by_value", group_col=)`, `page_by=` -- knows, for
  each page, the column and the value it was cut on (`RtfTable.page_values`,
  `{"PARAM": "ALT"}`).  A title, footnote, header or footer writes `{PARAM}`
  and gets that page's value when the file is written, as it gets
  `{PROGRAM}`: a title or footnote takes the values of its own table, a
  header / footer band the first table on the page that has a value for the
  column (a later table with another value is warned of), and a band that
  uses one is written for each page, as a static `{PAGE}` is.  A `{NAME}`
  the page has no value for is left as written.  `rtf_layout()` shows them:
  `values` on each segment and each page.
- **Block borders.**  A content's own title / footnote block border
  (`RtfTable.titles_border` / `footnotes_border`, R's `rtf_titles_border` /
  `rtf_footnotes_border` attributes, what R's `plan_titles(border=)` sets)
  rides on its block and layout segment (`title_border` / `footnote_border`)
  and wins over the document's (`rtf_titles(border=)`, `rtf_style()`); its
  colours join the colour table.
- **Printing a document.**  `repr()` / `str()` of an `RtfDocument` is its
  layout, one line per content (R's `print.rtf_document()`).
- **`split="by_value"` with a stub.**  With `max_rows`, a value's page longer
  than it is cut as `group_force` cuts, on the stub that page builds (it was
  left in one page); and the pages of a value (or of a `page_by` value) are
  numbered from 1 within it, so `rtf_tables(cont_title=)` and the layout's
  `group` / `page_in_group` read them as R does.

- **Group splits, as R 0.9.0 cuts them.**  `split="group_safe"` /
  `"group_force"` (with or without `first_rows`) follow R's
  `.split_group_force()` / `.split_group_safe()` where the port had an older
  form: with `count_blank_rows`, a counted separator is a row of the group
  before it but not one of its rows (a group whose only rows past a cut are
  separators is not continued, the separators that would open a page are
  dropped, and the widow control reads the tail without them); a
  `collapse_repeats` cell that repeats the row above prints empty, so a row
  holding only it is a blank row too (`blank_repeat`); and a listing's
  records are never cut across pages by a group larger than a record (the
  cut moves back to where the record starts; a record is a group with no
  heading, so it has no `(Cont.)` row).  A `(Cont.)` row also no longer
  makes `blank_rows` read a group change right under it (R #824).

### Added: reading Python's table and figure objects

Results in Python gather in pandas / polars frames and matplotlib figures, so
the port reads those in full:

- A pandas index that carries row labels (named, several levels, or not an
  integer index, as after `describe()`, `crosstab()`, `groupby().agg()` or
  `pivot_table()`) is read as leading column(s); an unnamed integer index
  stays out.  `as_rtftables(index=)` forces it either way.
- pandas MultiIndex columns make a spanning header.
- A pandas or polars `Series` and a polars `LazyFrame` (collected) are read.
- pandas `NaT` and `NA` are missing values, and numpy scalars are read as
  plain values; every entry point (`rtftable()`, `as_rtftables()`, the
  listing helpers) reads its input the same way.
- `rtfplot()` draws a matplotlib `Axes` as its Figure (seaborn's axes-level
  plots, lifelines' KM plot, pandas' `.plot()`).
- altair and plotly charts, a pandas `Styler`, numpy arrays and pyarrow
  tables get an error that names the conversion to make.
- A `GT` whose formatted values or row groups great_tables cannot give is an
  error, no longer printed with its unformatted values.
- "Importing tables" shows how to pass the results of tableone,
  statsmodels, lifelines and DuckDB, and SAS7BDAT / XPT data sets.

### Not ported on purpose

`rtfreporter_ai_manual()`: the R package's AI-assistant manuals describe the
R API.

### Removed: the API R removed in 0.9.0 (R #788)

R 0.9.0 removed the API it deprecated in 0.5.0 - 0.8.x; the port removes the
same names and arguments, with no compatibility aliases.  The internals they
wrapped stay (as private helpers where other code still needs them).

#### Added

- **`fmt_count_pct()`**: the new name of `format_count_pct()`, the same
  arguments and output.
- **`fmt_count_paren(bare=)`**: `bare=True` also pads a bare integer count
  into the count field (what `fmt_count_paren_bare()` did).
- **`default_col_widths()`** (R 4c05c50): the proportions a table that
  gives no widths gets, as relative widths to start from
  (`col_rel_width=list(default_col_widths(df).values())`).
- **`rtf_style()`** (R #804): one style object for every module of a
  document, given to `rtf_document(style=)` / `rtf_config(style=)`.  A shared
  level (`font`, `font_size_half_points`, `row_height_twips`, the four
  `cell_padding_*_twips`, `markup`, `color`, `title_format`, `footnote_format`,
  `title_width`, `footnote_width`) reaches every module that has the argument;
  a section (`table`, `titles`, `footnotes`, `header`, `footer`) reaches its
  module only, under the module's own argument names.  The module's own
  argument beats the section, the section the shared level, which beats the
  `rtfreporter.*` option and the resource baseline; several styles given
  through `rtf_config(style=)` merge key by key, the later winning.
  `RtfStyle` is its type.  (Its `cell_padding_top_twips` /
  `cell_padding_bottom_twips`, band `color` and titles `border` keys are
  rendered as of the entry above, #27.)

#### Removed

- `rtf_border_side()` -> `rtf_border_line()`.
- `rtf_default_format()` / `DefaultFormat` and the `default_format=` argument
  of `rtf_document()` / `rtf_config()` (R #975) -> `rtf_style()`: the same
  keys at its shared level, `rtf_document(style=rtf_style(...))`.  The
  document defaults now read the `rtfreporter.*` options when the document is
  rendered, not when `rtf_default_format()` was called.  The cross-check
  case key `default_format` is now `style` (golden files unchanged).
- `rtf_border_none()` -> `rtf_border()`; `rtf_border_top()` /
  `rtf_border_bottom()` / `rtf_border_box()` -> `rtf_border(top=True)` /
  `rtf_border(bottom=True)` / `rtf_border(all=True)`.
- `rtf_border_with()` -> layer where the border is attached
  (`style_zone()` / `style_header()` / `style_body()` merge side by side), or
  one `rtf_border()` call with a `rtf_border_line()` per side.
- `rtf_border_tfl()` -> `rtftable(border="tfl")` / `rtf_table_style_tfl()`.
- `rtf_table_border()` -> `rtf_border()` attached where it applies
  (`rtftable(border=)`, `style_zone()`, `col_cell(border=)`).
- `update_header_row()` / `update_footer_row()` -> make the band again with
  `rtf_header(rows=)` / `rtf_footer(rows=)`.
- `add_col_header_row()` -> write the row in `rtf_col_header()` itself.
- `col_header_from_names()` -> `as_rtftables(header_sep=)`.
- `set_header_cell()` -> the spanning cell in the header
  (`rtf_col_header()` / `set_col_header()`, a new row with
  `add_header_row()`), restyled with `style_header()`.
- `paginate()` -> `as_rtftables()`.
- `format_count_pct()` -> `fmt_count_pct()`.
- `realign_count_pct()` -> `as_rtftables(align_count_pct=True)` (the built-in
  cell format `"count_pct"`).  The cell-format name `"realign_count_pct"` is
  gone too.
- `fmt_count_paren_bare()` -> `fmt_count_paren(bare=True)`.
- `assemble_files()` / `assemble_spec()` -> `assemble_folder(dir)` (its
  table of contents); `assemble_toc()` / `assemble_from_spec()` ->
  `assemble_rtf(toc=<that table or its .csv path>)`.
- `toc_heading()` / `toc_entry()` -> `assemble_rtf(toc=)` given a table
  (rows with `file`, `label`, `heading`, `level`).
- `assemble_rtf(toc_page_numbering=)` / `assemble_folder(toc_page_numbering=)`
  (R #1049) -> nothing: the pages are one sequence from the first page (see
  "Changed" above).  `assemble_folder()` refuses a keyword `assemble_rtf()`
  does not take before it reads or writes anything.
- `rtftable(spanning_header=)` (and the `rtf_tables()` override of it) ->
  the spanning row as the first row of `col_header=[<spanning row>,
  <label row>]`.
- `as_rtftables(stub_vars=, stub_label=, stub_indent=,
  stub_group_summary=)` -> `stub=stub_spec(vars, label=, indent=,
  group_summary=)` (or `stub=vars`).
- `set_blank_rows(df=)` / `add_cont_label(chunk=)` -> `data=`.
- `text_width_in()` / `auto_col_widths()` / `fit_listing_widths()`:
  `size_half_points=` -> `font_size_half_points=`, and `auto_col_widths(df=)`
  -> `data=`.  As in R, `font=None` (now the default of all three) is the
  package font option (`rtfreporter_options(font=)`).
- `paginate_cols(cols=, by=)` -> `cut_by=` (a list of column blocks, a
  separator, or one key per column); `carry=` -> `keep=`; `width="fill"` /
  `"keep"` -> `fit=True` / `False`; `page_order=` -> `order=`.  New, as in R:
  `paginate_cols(every=)`, a block every this many columns.
- `rtf_tables()`'s table-format arguments (R #790): `font=`,
  `font_size_half_points=`, `row_height_twips=`, `border=`, `col_header=`,
  `col_header_align=`, `col_spec=`, `row_title=`, `col_rel_width=`,
  `table_align=`, `table_width_pct=` and the rest it passed to `rtftable()`
  or applied over a pre-built table's own -> give them where the table is
  built, on `rtftable()` or `as_rtftables()`.  `rtf_tables()` now takes the
  tables, their titles and footnotes, and the `auto_section` / `auto_title`
  headings only; raw data (a dict of columns, a DataFrame) becomes one page
  with `rtftable()`'s defaults, as in R.  The cross-check cases
  `rtf_tables_overrides_auto_title` / `rtf_tables_overrides_header` now give
  the format to `as_rtftables()` and are renamed
  `rtf_tables_auto_title_after_titles` / `as_rtftables_header_columns`
  (golden files unchanged but for the name).

### Following R 0.8.2.9026

The port now follows the R package's development version **0.8.2.9026**
(`main` at 2385a6b, after the v0.8.2 release), outside the ARD / table-plan
engine.  Every R `NEWS.md` entry since v0.8.2 was read; each user-visible
change outside ARD / plan is ported below with the R entry it comes from.
Every cross-check golden file re-rendered from 0.8.2.9026 came out
byte-identical, and five new cases (plus one assembly case) pin the new
features byte-for-byte against R (`data-raw/xcheck/README.md`).

#### Added

- **`{PROGRAM_FULL}`** (R #560): a run token beside `{PROGRAM}`, the same
  path made absolute from the working folder when the file is written, with
  the system's separator; a path that does not exist yet gets its nearest
  existing folder resolved and the rest joined (`.` / `..` folded).
- **The program is found when it is not said** (R #562): with no
  `generate_rtfreport(program=)`, `rtf_document(program=)` or
  `rtfreporter_options(program=)`, a `{PROGRAM...}` token takes the script
  Python runs (`__main__.__file__`, else `sys.argv[0]`), then the notebook a
  Jupyter kernel runs when it knows it (VS Code's `__vsc_ipynb_file__`,
  Jupyter Server 2's `JPY_SESSION_NAME`) -- R's `source()` / `Rscript` /
  knitr / RStudio, in Python terms.  A program found is said in a message on
  stderr; one said is quiet, and a file with no `{PROGRAM...}` token looks
  for nothing (0.4.x looked for the running script at every render).  The
  file name is completed to the one on disk: its real case, and a name with
  no extension becomes the `.py` / `.ipynb` program of that name, else gets
  `.py`.  The error with no program now says `rtf_document(program=)`.
- **`program_fallback`** (R #566): `rtf_document(program_fallback=)` (and
  `generate_rtfreport(program_fallback=)` / `to_rtf()` / `save()` for one
  call) names the program when none is said and none is found -- the last
  resort, said in a message, completed like any program.
- **Tokens of one's own** (R #564): `rtf_document(tokens={"STUDY":
  "ABC-123"})` -- or `rtfreporter_options(tokens=)` for a session, the
  document's value winning -- and a header, footer, title or footnote says
  `{STUDY}`, filled when the file is written (RTF-escaped).  A name is upper
  case, a letter then letters, digits or `_`, and not one of rtfreporter's
  own; a value is one string or number.
- **`rtf_text_tokens(doc=None)`** (R #529, new export): the tokens a page's
  text may carry -- `token`, `kind` (`page` / `run` / `own`), `when`
  (`render` / `viewer` / `assemble`), `description`, `example` -- as a list
  of row dicts, a document's and the session's own tokens included.
- **`rtf_header()` / `rtf_footer(drop_empty_rows=)`** (R #571): `True` leaves
  out a band row whose tokens of one's own are all empty and which says
  nothing else but blanks and brackets (`"<{POPULATION}>"`); a row with no
  token, rtfreporter's own (`{PAGE}`) or an unknown one is always written.
  Default `False`: unchanged.
- **`rtf_border_line()`** (R 0.8.2.9013, new export): the name of
  `rtf_border_side()` -- one line, for any edge.
- **`assemble_folder(dir)` without an `output_file` returns the folder's
  table of contents**, and **`assemble_rtf(toc=)` takes that table** -- a
  list of dicts, a pandas / polars DataFrame, or the path of a `.csv` --
  with `input_files` then optional (R 0.8.2.9014).
- A run of the R cross-check scripts without devtools uses the installed R
  package; `data-raw/r_api/` snapshots R's exports, and
  `tests/test_api_parity.py` checks that every one outside ARD / plan is
  here (93 of 94; `rtfreporter_ai_manual()` is not ported on purpose).

#### Changed

- **`rtf_table_style(align=)` defaults to `None`** (R #522): an unset `align`
  keeps each column's default (row-title column left, the others centred)
  instead of left-aligning every column; `rtf_table_style_tfl()` follows.
  What changes: a table given a style that does not say `align`, whose
  non-row-title columns now centre.  Write `rtf_table_style(align="left")`
  for the old look.
- **`{DATE}` is not a token** (R #532): it was on the list of tokens
  `set_col_header()` leaves for the renderer, but nothing ever filled it; it
  is now an unfilled token there (`{DATETIME:%Y-%m-%d}` is a date).
- **The first argument of `set_blank_rows()` (was `df`) and
  `add_cont_label()` (was `chunk`) is `data`** (R #544).  A positional call
  is unchanged; the old keyword still works and warns once a session.
- `rtf_header_source()` writes `rtf_border_line(...)`.

#### Deprecated

Each still works, warns once a session (`DeprecationWarning`) naming what to
write instead, and is removed in 0.9.0, as in R (0.8.2.9013 / 0.8.2.9014 /
#544):

- `rtf_border_side()` -> `rtf_border_line()`.
- `rtf_default_format()` / `DefaultFormat` and the `default_format=` argument
  of `rtf_document()` / `rtf_config()` (R #975) -> `rtf_style()`: the same
  keys at its shared level, `rtf_document(style=rtf_style(...))`.  The
  document defaults now read the `rtfreporter.*` options when the document is
  rendered, not when `rtf_default_format()` was called.  The cross-check
  case key `default_format` is now `style` (golden files unchanged).
- `add_col_header_row()`, `col_header_from_names()`, `set_header_cell()` ->
  write the rows in `rtf_col_header()` / `set_col_header()`, add a row with
  `add_header_row()`, restyle with `style_header()`; `as_rtftables()` splits
  delimited names (`header_sep=`).
- `update_header_row()` / `update_footer_row()` -> make the band again with
  `rtf_header(rows=)` / `rtf_footer(rows=)`.
- `paginate()` -> `as_rtftables()` (deprecated in R since 0.7.x; the port now
  warns too).
- `rtftable(spanning_header=)` and `rtf_tables(spanning_header=)` -> put the
  spanning row first in `col_header=[<spanning row>, <label row>]` (the RTF is
  byte-identical).
- `as_rtftables(stub_vars=, stub_label=, stub_indent=, stub_group_summary=)`
  -> `stub=stub_spec(vars, label=, indent=, group_summary=)` (or `stub=vars`).
- `assemble_files()`, `assemble_spec()`, `assemble_toc()`,
  `assemble_from_spec()`, `toc_heading()`, `toc_entry()` -> `assemble_folder()`
  and `assemble_rtf(toc=<table>)`.
- `set_blank_rows(df=)`, `add_cont_label(chunk=)` -> `data=`.

#### Not ported (ARD / plan only, or R-only)

- ARD / plan: `normalize_ard()` keeps `stat` numeric (#583), a group count
  stated twice (#554), `plan_header_tokens()` (#536, a new export),
  `plan_levels(.drop_empty=)`, the plan verbs for every `as_rtftables()`
  setting (#518), `plan_paginate_rows(page_by=)` (#516), level relabelling
  (#514), `widen_ard()` level order (#534), `plan_columns(sep=)` (#520),
  `plan_apply()`'s error (#507).
- R-only: CRAN preparation (#512, #524, #526, #551), `CITATION` / README /
  NEWS / AI-manual documentation (#528, #558, #573, #574, #579), cards verb
  names (#556), `print()` methods (#546, #547), the console preview (#550),
  `as_rtftable(gt_obj=)` (the port's argument was already `x`).
- #505 (listing key wrap) and #509 (decimal split font / fill) were already
  matched in 0.4.x; #548 is below.

### Packaging

- CI runs on pushes to `release/**` as well as `main`, on Python 3.10 to 3.14;
  the coverage gate moved from pytest's `addopts` into CI's command.
- Tests that need repository-only files (`data-raw/xcheck/`, `data-raw/r_api/`,
  `data-raw/ard_oracle/`, `examples/`) skip with a reason when those are absent,
  so the tests run from the unpacked sdist (passes and skips, no errors).  The
  sdist's include paths are anchored, so stray READMEs from `data-raw/` and
  `examples/` no longer slip in.
- The docs site deploys from a published GitHub release or a `v*` tag (or a
  manual run), no longer from pushes to `main`, so the public site stays on the
  released version; a pull request only builds it.

- **A release path to PyPI, not yet used** (`.github/workflows/release.yml`):
  the sdist and wheel are built, `twine check --strict`ed and
  installed into a clean venv, then published with PyPI Trusted Publishing
  (OIDC, `pypa/gh-action-pypi-publish`; no token or secret in the repository)
  -- to TestPyPI on a manual run, to PyPI when a GitHub release is published,
  through the GitHub environments `testpypi` and `pypi`.  The maintainer's
  one-time setup and the release checklist are in `docs/releasing.md`.
- The package metadata is ready for PyPI: project URLs Homepage /
  Documentation / Source / Issues / Changelog, the licence file declared
  (`license-files`, PEP 639; the licence classifier, which PEP 639 replaces
  with the `license` expression, is dropped), and the README's logo and links
  absolute, so they work on the PyPI project page.

### Fixed

- **great_tables input: several stub columns, and gt's footnote marks** (#68;
  R 0.9.0 has both, R #1020).  `GT(rowname_col=["g", "id"])` printed only the
  last stub column; every stub column now prints, in data order, under one
  empty spanner cell, as R does.  gt's footnote marks were never written; they
  are now numbered as gt numbers them (title, subtitle, stubhead, spanners,
  labels, then the body row by row, stub first; one number per text; the
  `footnotes_marks` / `footnotes_spec_ref` / `footnotes_spec_ftr` /
  `footnotes_order` options) and written as `^{n}`: on body and stub cells (before
  a right-aligned value, with a no-break space), labels, spanners, titles and row
  groups, and at the head of each footnote line, the notes with no location
  first.  They are read through R's `read_meta` token `"footnote_marks"`
  (same name and place in the token list as R): on by default, since
  `read_meta=True` reads every token, as in R; a token list without it gives
  the bare texts.  Two of R's
  open bugs are kept as R prints them until R fixes them (rtfreporter#1160): a
  table with two stub columns gets no marks in its body, and `summary_rows()`
  rows are left out.  The output is byte-identical to R 0.9.0's (new goldens in
  `tests/xcheck_golden/gt/`).
  The uncovered columns of a gt spanner row are one empty cell per run, as R
  fills them.

- **`as_rtftables()` on a list of frames dropped `first_rows`** (R
  ichirio/rtfreporter#1177, fixed in R next #1178, #1182, #1186; #66).  The
  list recursion now hands every argument on to each element; `group_by`,
  `page_by`, `count_blank_rows`, `cell_format`, `na`, `listing` and
  `auto_width` were dropped too.  `first_rows` goes to the first element only,
  and with `page_by` or a custom `split` a list drops it instead of stopping,
  as R does.

- **An explicit section on the page an auto section starts** (R
  ichirio/rtfreporter#548, fixed in R 0.8.2.9017; #10).  With a running header
  (`rtf_section(doc, header=)`), an explicit `rtf_section(doc, page=n, ...)`
  and `rtf_tables(..., auto_section=True)`, the port took the explicit
  section's header as the base of every auto section and kept two sections
  starting on page n, so an empty extra section was emitted.  Now, as in R:
  the auto sections build on the running header only (a section given its
  page never becomes their base), an explicit section wins the page an auto
  section would start on, and when two sections start on one page the one
  added later is that page's (R keeps one section per page).  R did not
  render here at all on page 1 and rendered the pages twice on page 2; the
  port never crashed, but its output differed from R's.  A new differential
  test, `tests/test_sections_vs_r.py` (goldens written by
  `data-raw/xcheck/sections_r.R` with R 0.8.2.9017), checks the running
  header alone and an explicit section on page 1 and on page 2
  byte-for-byte.

### Verified

- **R ichirio/rtfreporter#546, #547, #549 and #550 do not apply to the
  port.**  #546 (`print.rtf_watermark` not registered) and #547
  (`print(rtf_document())` showing "x inches" for a preset page) are R
  print methods the port has no counterpart of; #549 (`cell_rows()` with
  one bare guard) is in the ARD tables, which the port does not include;
  #550 (the console preview drawing dash / dot rules as single ones) is in
  R's console rendering of a table, which the port does not have.

### Documentation

- **Citation and credits** (#8).  A `CITATION.cff` (GitHub's "Cite this
  repository"), and README sections on how to cite the package and what it
  builds on: the R rtfreporter it is ported from, pandas / polars /
  great_tables / matplotlib, and pharmaverseadam for the example data, whose
  copyright holders `examples/data/README.md` now names.

### Verified

- **R ichirio/rtfreporter#505/#506 ("a listing key prints once per record
  when a key to its left wraps") does not reproduce in the port.**  R's
  pre-fix bug was in `.collapse_repeats_chunk()`'s hierarchical key: a key
  column's repeat test was combined with the columns to its left, so a left
  key that wraps across lines ("Xanomeline" / "High Dose") changed that
  combined key from line to line and made the key to its right (e.g.
  `SUBJ`) reprint on the wrapped continuation line instead of staying
  blank.  The port's `_collapse_repeats()` (`src/rtfreporter/adapters.py`)
  blanks each `collapse_repeats` column against only its own previous
  value, independent of other columns, so it was never susceptible.
  Checked by rendering the trigger scenario (`TRT` wrapping over `SUBJ`,
  both `collapse_repeats` keys) with R pre-fix (c1dae2e), R `main` (post-fix,
  0.8.2.9001), and this port: the port's output is byte-identical to R
  `main` and differs from R pre-fix.  Pinned with
  `test_listing_key_wrap_matches_r` (`tests/test_listing_vs_r.py`) and its
  golden `tests/xcheck_golden/listing/wrap_key.rtf`, rendered by R `main`.

## [0.4.1] — 2026-10-01

### Fixed

- **A row split by `set_decimal_split()` lost the table's font size and the
  cell fill** (#5; the R package's ichirio/rtfreporter#509, fixed there in
  0.8.2.9003).  The split data rows were written without the table's own font
  switch (`rtftable(font_size_half_points=, font=)`), so their numbers fell
  back to the document's size and font, and without the `background` of their
  column or of `cell_styles`, so a shaded column had unshaded rows wherever a
  number was split.  0.4.0 reproduced this on purpose, for byte parity with R
  v0.8.2; it now matches R's fix (the two affected differential golden files
  are rendered by R `main` at the fix -- see `data-raw/xcheck/README.md`).
  Tables without `set_decimal_split()` are byte-identical.

## [0.4.0] — 2026-10-01

### Following R v0.8.2 (#3)

The port now matches the R package's **v0.8.2** release, outside the ARD /
table-plan engine (`normalize_ard()`, `widen_ard()`, `table_plan()`,
`plan_*()`), which stays out of scope for now.  Every change was checked
against R v0.8.2 byte for byte: the `data-raw/xcheck/` harness grew from 24
to 68 cases, plus differential scripts for the formatters, assembly, headers,
styles, figures, decimal alignment, column pagination, listings, great_tables
input and the four recipes.  Every R v0.8.2 export outside ARD / plan now
exists in Python except `rtfreporter_ai_manual()`.

#### Breaking changes

- **`page_split_*()` retired** (R #334): the split strategies are
  `as_rtftables(split=)` / `paginate(split=)` only.
- **The footer is drawn by the footnote band** (R #296); output of documents
  with footers changes accordingly (as R's did).
- **The border constructors of the old model** (`rtf_border_with()`,
  `rtf_table_border()`, `rtf_border_tfl()`) are deprecated and warn once per
  session (R #340-#348); build borders with `rtf_border()` / `style_zone()`.
- **`rounding="r"` rounds as R >= 4.0's `round()`** (it used Python's
  `round()`, which differs on values such as 23.445 and 0.05).
- **`rtfplot()`'s first argument is `x`** (was `path`), a file path or a plot
  object, as R.
- **Argument names follow R:** `col_cell(pos=)` (was `cols=`),
  `generate_rtfreport(report=)` (was `doc=`), `add_cont_label(chunk=)`,
  `set_blank_rows(df=)`, `paginate(x=)`, `style_body / style_cols /
  style_header / style_zone(x=)` (were `tbl=`).  Positional calls are
  unaffected.
- **`rtf_header_source()`** now writes name-based statements
  (`tbl = set_col_header(tbl, rtf_col_header(...), align=[...])`,
  `tbl = style_zone(tbl, ...)`); its arguments are R's
  `(x, level, snippet, add_span_level, stub)`.
- **Positional arguments with `drop_cols`** (`col_rel_width`,
  `column_widths_twips`, `col_spec`, `row_title`, `cell_styles`) address the
  columns **before** the drop and lose the dropped ones, as R.

#### Added

- **Pagination:** `count_blank_rows` (R #362 / #330), group splits cut as R
  cuts them, one-group page break (#408), page-edge separators (#332), gather
  by value (#485), page names as headings and `auto_section` on a name change
  (#433), `as_rtftables(page_by=, na=)`, `paginate_cols()` (column-wise
  pagination with `at` / `cols` / `by`, `carry`, `col_header`,
  `allow_span_break`, `width`, `page_order`).
- **Formatting:** `fmt_signif()`, `fmt_round()`, `fmt_numeric()`,
  `fmt_value_paren()`, `catx()`, `round_num()`, named cell formats, `na=` on
  the formatters (#476 / #350); `set_decimal_split()` (R #304).
- **Run tokens** `{PROGRAM}`, `{PROGRAM_NAME}`, `{PROGRAM_DIR}`,
  `{DATETIME[:fmt]}` with `program=`; the `{BOOK_PAGE}` slot and
  `assemble_rtf(book_page=)`; `{SECTION_PAGES}` error (#410); assembled page
  counts (#401 / #415).
- **`rtf_watermark()`** and `watermark=` on `rtf_document()` / `rtf_config()` /
  `rtf_section()`.
- **Fonts:** per-element fonts (`rtftable(font=, font_size_half_points=)`,
  `font=` on titles / footnotes / header / footer) and a variable-length font
  table (`rtf_document(font_table=)` / `rtf_config(font_table=)`, which raised
  `NotImplementedError` before).
- **Column headers:** `col_key()`, `col_cell(<selector>)`,
  `set_col_header(values=, by=)`, `header_map()`, named label rows (#453), the
  label-row width check (#435); `rtf_header_source(level=, add_span_level=,
  stub=)`.
- **Styling:** cell fill (`background` / `header_background`, `cell_styles`
  background); `style_body(rows=)` per cell; `style_header(row=, cols=,
  label=, border=, underline=)`; block styles for titles and footnotes
  (#291 / #292 / #398); `rtf_tables()` overrides of a pre-built table's
  formatting, `auto_title=` / `title_label_align=`.
- **Stub:** `stub_spec()` and `as_rtftables(stub=)` (the flat `stub_vars`
  family is superseded, R #314); `stub_cols(layout="columns",
  label_span=True)`.
- **Listings:** `listing_col()`, `listing_spec()`, `build_listing()`,
  `as_rtftables(listing=)`, `fit_listing_widths()`, `listing_code()`,
  `listing_wrap()`, `listing_wrap_code()`, `listing_disp_width()`,
  `listing_take()`, `listing_split_after()`.
- **Figures:** `rtfplot()` / `rtf_figures()` draw a plot object (a matplotlib
  figure, a plotnine plot, or a drawing function) at `render_width` x
  `render_height` inches and `render_dpi` (R #394);
  `rtf_figures(width_twips=, height_twips=, align=)`.  New extra
  `rtfreporter[plot]` (matplotlib).
- **great_tables input** takes `stub=` and `drop_cols=`: the table's labels,
  alignment and cell styles follow their columns, as R's gt input does.
- **Docs:** Listings, Figures and "Four recipes: DM, AE, PK, LB" articles;
  the reference index follows R's.

#### Fixed

- `as_rtftables(cell_styles=)` of your own follows its rows across pages
  (R #498); `by_value` + a stub splits on the pre-stub `group_col` and each
  group's page keeps the source's metadata.
- great_tables input with `drop_cols` / `stub` raised "Column index out of
  range"; the gt column names are kept verbatim (R #458).
- The `figure.default_dpi` option was ignored (a constant 96 was used).
- A `col_spec` of your own and a great_tables table's now merge per column
  (yours wins), as R.

### Added

- **Differential cross-check against the R package.** `data-raw/xcheck/cases.json`
  defines cases rendered by **both** implementations; `tests/test_xcheck_vs_r.py`
  requires the two RTF files to be **byte-identical** (line endings aside).
  R's output is committed under `tests/xcheck_golden/`, so CI enforces R parity
  without R installed. 24 cases cover geometry, borders, titles/footnotes,
  header/footer bands, every split strategy, blank rows, stubs, sorting,
  dropped columns, count/percent alignment, auto width, spanning headers and
  markup. See `data-raw/xcheck/README.md`.

- **`rtf_tables(auto_section=)` / `section_label_align=`** — ports R's automatic
  sectioning. A **named** page opens its own RTF section whose header is the
  running header plus a heading row carrying the name; unnamed pages fall
  through, so a multi-page table stays one section. This gives
  `combine_sections()` its consumer: it records the grouping, and
  `auto_section=True` acts on it. `split="by_value"` names pages too, so the
  same call yields one section per group. Verified against R: identical header
  bands and exactly two `\sectd` for the two-table case.
- **`group_by` across the pagination surface.** `page_split_by_value`,
  `page_split_group_safe`, `page_split_group_force` and `set_blank_rows()`
  accepted only `"auto"` and raised `NotImplementedError` otherwise; all four R
  modes (`auto` / `value` / `indent` / `filled`) now work everywhere, sharing
  one detection implementation.
- **`as_rtftables(auto_width=True)`** — sizes each column to its widest content
  via `auto_col_widths()`, computed once on the whole table so paginated pages
  stay aligned. Matches R exactly, including the two details that are easy to
  miss: the first column is protected at its natural width (R's
  `protect_cols = 1L`), and with no `table_width_twips` the total is capped at
  the default writable page width.

- **The R package's hex logo**, reused as the site logo, favicon and README
  mark. The design is identical (hexagon, navy frame, miniature clinical-TFL
  page, `rtfreporter` wordmark, `ichirio` family attribution); only the
  per-package tagline changes, from `CLINICAL · TFL · RTF` to
  `PYTHON · CLINICAL · TFL`, so the two sites read as one project while
  staying distinguishable in a browser tab.
- **Documentation site brought in line with the R package**: navy/Source Sans 3
  styling matching the pkgdown site, an Articles index, and five new user
  guides — Document API, Page and document setup, Adding tables and figures,
  Splitting a report into sections, and Rendering and post-processing.
- `docs/relationship-to-r.md` — states the **R-first development policy** (new
  features are designed and built in the R package, then ported here) and
  directs questions to the **shared Discussions forum on the R repository**.
- The API reference is regrouped into 16 described sections mirroring the R
  reference index, generated by `data-raw/gen_reference.py`, which fails if any
  public symbol is left unlisted.

### Fixed

- **Three divergences the cross-check caught immediately**, all confirmed
  against R before changing anything:
    - **The clinical stub was indented with plain spaces**, where R uses
      non-breaking spaces (U+00A0). A plain space is a wrap opportunity and can
      be collapsed by the viewer, so the indent did not reliably survive into
      Word.
    - **`split_rows` was treated as a page size**; in R it is a list of explicit
      **cut positions**. On 10 rows `split_rows=4` now yields pages of 4 and 6,
      as R does, not 4/4/2. Use `max_rows` for a fixed page size. Positions are
      0-based here, so R's `3` is Python's `2`.
    - **Setting `group_col` inserted separator rows by itself.** R adds none
      unless `blank_rows` asks; `blank_rows="between_groups"` is now required to
      get them.
- `page_split_rows()` accepts `max_rows`, matching what `as_rtftables(split="rows")`
  already allowed.
- **`blank_rows="between_groups"` blanked between every row of an indented
  stub.** It compared cell values instead of using the call's `group_by`, and
  a stub built by `stub_vars` has a different value on every line, so every row
  looked like a group transition. R's documented behaviour is to use "this
  call's `group_by` detection", whose `"auto"` default sees the indentation.
  Verified against R: the demographics body now blanks only at the group heads
  (`[5, 9]` for the reference frame), not after all 16 rows.
- **Three examples and docs snippets called document builders for effect**
  (`doc.add_table(...)` in a loop) and silently produced an empty document,
  since builders became copy-on-modify. They rebind now.
- **Three argument defaults did not match R**, found by diffing every R export's
  formals against the Python signatures:
    - `rtf_footer(border=)` defaulted to `None`; R defaults to
      `rtf_border_top()`, so a footer band now carries its top rule again
      (`\clbrdrtrdrsrdrw15`). `rtf_header` correctly stays borderless.
    - `blank_rows_by_change()` defaulted `include_before_first` /
      `include_after_last` to `False`; R defaults both to `True`. Checked in R:
      `A,A,B,B` yields `[0, 2, 4]`, and an unchanging column still yields
      `[0, 3]`.
    - `blank_rows_by_change()` was missing R's `group_by` argument; all four
      modes are now accepted and share the adapter's detection code.
  `blank_rows="between_groups"` is unaffected — it blanks transitions only
  (R: `[2]`), which is now pinned explicitly rather than relying on the
  defaults.
- **Document builders mutated their input.** `rtf_tables()`, `rtf_figures()`,
  `rtf_section()`, `rtf_titles()`, `rtf_footnotes()` and the fluent
  `RtfDocument` methods changed the document passed in and returned that same
  object, where R uses copy-on-modify. Reusing a configured base document to
  start two reports silently leaked the first report's pages into the second.
  All builders now return an independent copy, matching R
  (`docA`/`docB` from one base: 1 page each, base unchanged).
- The homepage quickstart imported `header` / `footer`, names that no longer
  exist after the 0.2.0 rename.
- The section-splitting guide implied `combine_sections()` produced sections
  on its own. It records the grouping, but R's `rtf_tables(auto_section=)`
  that consumes it is not ported yet; the page now says so and shows the
  explicit `rtf_section()` equivalent.

## [0.3.0] — 2026-08-23

Adds a clinical **showcase** built from real ADaM data, and fixes two
pagination/grouping gaps that building it exposed.

### Added

- **Bundled ADaM sample data** (`examples/data/adsl.csv`, `adae.csv`) — a
  subset of [pharmaverseadam](https://pharmaverse.github.io/pharmaverseadam/)
  (Apache-2.0, CDISC pilot study), so every example runs with no R and no
  network. Provenance and regeneration: `data-raw/export_pharmaverseadam.R`.
- `examples/adam_data.py` — loader applying the showcase derivations, and
  `examples/adam_synthetic.py` — a seeded synthetic generator with the same
  column contract, for users who would rather not vendor the data.
- `examples/showcase_dm.py` — Table 14.1.1 demographics, built both from a
  pandas DataFrame and from a `great_tables` GT object.
- `examples/showcase_ae.py` — adverse events by SOC and preferred term:
  independent SOC-level counts, a 3% preferred-term filter, indentation-driven
  grouping and multi-page output with `(Cont.)`.
- `docs/showcase-dm.md` and `docs/showcase-ae.md`.
- `tests/test_showcase.py` — asserts the output against
  `data-raw/R_reference_numbers.txt`, i.e. figures produced by the R package.

### Fixed

- **`split="group_force"` never produced a continuation.** It split a group
  only when that group alone exceeded `max_rows`, which is `group_safe`
  behaviour. It now ports R's `.split_group_force()`: cut on every `max_rows`,
  apply widow/orphan control via `min_group_rows`, and repeat the group header
  on the next page with `cont_label`. Verified against R, which returns
  identical pages for the same input.
- **`blank_rows="between_groups"` raised `ValueError`.** The R shorthand is now
  supported, including inside a combining list, and defaults to the first
  column when no `group_col` is given.

### Changed

- **`group_by` is implemented.** It previously raised `NotImplementedError` for
  anything but `"auto"`. All four R modes now work (`auto`, `indent`, `value`,
  `filled`), with R's detection order (indent → filled → value). Default blank
  separator rows are derived from the detected groups rather than raw cell
  values under the header-based modes.

## [0.2.0] — 2026-08-22

This release brings the public API into line with the R package, adds the
count/percent formatters, pagination factories and custom-split hook, the
post-hoc styling/header verbs, the options system, the `assemble_*` family with
a clickable Table of Contents, and PyPI-grade packaging (PEP 561 typing marker,
full metadata, a build + `twine check` CI job). The test suite grew to 795
tests at 94% line coverage, enforced in CI via `--cov-fail-under=90`.

### Breaking changes

- **The public API was renamed to match the R package (a clean break; no
  aliases were kept).**  The un-prefixed constructor names are gone; use the
  `rtf_`-prefixed R spellings instead:
  `border_side → rtf_border_side`, `border → rtf_border`,
  `border_none → rtf_border_none`, `border_top → rtf_border_top`,
  `border_bottom → rtf_border_bottom`, `border_box → rtf_border_box`,
  `border_tfl → rtf_border_tfl`, `header → rtf_header`, `footer → rtf_footer`,
  `document → rtf_document`.  The Python class names (`RtfTable`, `RtfDocument`,
  `ColSpec`, ...) and the fluent `RtfDocument` methods are unchanged.
- **`blank_rows` positions are now 0-based** (position `i` inserts a blank row
  *after* data row `i`) and the two R sentinels are the named, importable
  constants **`BEFORE_FIRST`** (R's `0`) and **`AFTER_LAST`** (R's `-1`).  A
  bare negative integer now raises an error pointing at `AFTER_LAST`.  Previous
  code passing `0` / `-1` must switch to `BEFORE_FIRST` / `AFTER_LAST`, and a
  bare integer `k` now means "after data row `k`" (one row later than before).
- **`as_rtftables()` / `as_rtftable()`: the `stub_cols=` argument was renamed to
  `stub_vars=`** (matching R, where `stub_vars` is the argument and `stub_cols()`
  is a separate function).
- **Default column alignment now follows R's `row_title` rule**: the first
  column (the row-title/stub column) defaults to left-aligned and every other
  column defaults to centre-aligned, with the column header following the body
  alignment.  Previously every column defaulted to left.

### Added

- **R-aligned module-level API (the primary documented surface).**  New
  constructors mirroring the R exports: `rtf_document`, `rtf_tables`,
  `rtf_figures`, `rtf_titles`, `rtf_footnotes`, `rtf_section`,
  `generate_rtfreport` (the R pipe API), plus `rtf_page`, `rtf_col_header`, and
  `rtf_table_border`.
- **New `rtftable()` arguments** matching R: `spanning_header`, `row_title`,
  `read_attributes`, `style`, and `table_width_pct_of_writable`.
- **New `as_rtftables()` arguments** matching R: `group_by`, `align_count_pct`,
  `cell_format`, `auto_width`, `table_width_twips`, `stub_group_summary`,
  `count_blank_rows`, and `style`.  The not-yet-ported paths (`group_by` other
  than `"auto"`, `count_blank_rows=True`, `cell_format`, `auto_width`,
  `stub_group_summary="parent"`) raise a clear `NotImplementedError`.
- **`BEFORE_FIRST` / `AFTER_LAST`** blank-row sentinel constants.
- **Count / percent display-width formatters** (`rtfreporter.format_count_pct`):
  `format_count_pct`, `realign_count_pct`, `fmt_count_paren`,
  `fmt_count_paren_bare`, and `fmt_right_align`, ported from R.  Wired into
  `as_rtftables()` via `align_count_pct=True` (the `"n (xx.x)"` realigner) and
  the general `cell_format=` per-column re-formatter.
- **Pagination factories and a custom-split hook** — `page_split_none`,
  `page_split_rows`, `page_split_group_safe`, `page_split_group_force`,
  `page_split_by_value`, `paginate`, and `add_cont_label` for bespoke
  `split=<callable>` strategies.
- **Post-hoc styling / header verbs** — `style_header`, `style_cols`,
  `style_body`, `style_zone`, `add_header_row`, `set_col_header`,
  `set_header_cell`, `rtf_columns`, `rtf_header_source`, `col_header_from_names`,
  `add_col_header_row`, `collapse_repeats`, and `combine_sections`.
- **Options system** — `rtfreporter_options()` / `rtfreporter_reset_defaults()`
  with the R resolution order (explicit argument → option → factory default).
- **`assemble_*` family** — `assemble_rtf`, `assemble_files`, `assemble_spec`,
  `assemble_from_spec`, `assemble_folder`, `assemble_toc`, `toc_heading`, and
  `toc_entry`: concatenate rendered RTF files into one deliverable with a cover
  page and a clickable, bookmarked Table of Contents.
- **Column-width utilities** (`text_width_in`, `auto_col_widths`), the clinical
  indented stub (`stub_cols`), and `rtf_replace_text` for post-render text
  substitution.
- **PEP 561 typing** — a `py.typed` marker shipped in the wheel, plus complete
  PyPI metadata (keywords, classifiers, and `project.urls`).
- **Full-featured `great_tables` (GT) adapter** (`rtfreporter.gt_adapter`).
  The GT path now reads the rendered/display body (`fmt_*` formatted values,
  hidden columns dropped), **multi-level / nested spanners**, **row groups**
  (rendered as full-width group-label rows with children indented into a
  leading stub), per-column **alignment** and **widths**, **title + subtitle**,
  **footnotes + source notes**, and per-cell **styles** from `tab_style()`
  (bold / italic / underline / align / text colour and cell borders) mapped to
  the model's `cell_styles` and header channels. Border mapping follows the R
  package (solid/double/dashed/dotted/hidden → single/double/dash/dot/none,
  px×15 / pt×20 twips, black omitted); a **transparent / zero-alpha border
  yields no border**. Best-effort grand-summary rows where great_tables exposes
  them.
- **`read_meta` token mechanism for GT** — `True` / `False` / a list of
  `GT_META_TOKENS` (`col_header`, `alignment`, `spanning`, `widths`, `titles`,
  `footnotes`, `styles`) to opt in/out of individual metadata channels; the
  clean reshaped body is always produced.
- `RtfTable.name` is now a real field (used for section naming).

## [0.1.0] — 2026-08-19

Initial release: a Pythonic port of the R package
[`rtfreporter`](https://github.com/ichirio/rtfreporter) covering the core
DataFrame → RTF path.

### Added

- **RTF renderer core** — valid RTF documents from a table model, in twips.
  Landscape US-Letter default geometry with uniform 0.75" margins, a
  header/footer band with automatic page-number fields (`{AUTO_PAGE}`,
  `{AUTO_TOTAL_PAGES}`, `{SECTION_PAGES}`, `{PAGE}`, `{TOTAL_PAGES}`),
  ASCII-safe text (non-ASCII emitted as `\uNNNN?`), and `"none"` borders that
  omit the RTF command.
- **`RtfDocument` builder** — a fluent, chainable API
  (`.add_section()`, `.add_table()`, `.add_figure()`, `.titles()`,
  `.footnotes()`, `.to_rtf()`, `.save()`) plus a module-level functional layer.
- **`RtfTable` table model** — multi-row / spanning column headers
  (`col_cell`), per-column `ColSpec`, per-cell styles, border zones, blank
  separator rows.
- **`as_rtftable` / `as_rtftables`** — pandas (core), polars, and
  `great_tables` (GT) adapters; pagination (by rows, by group, one page per
  value) with `(Cont.)` markers and blank rows between groups; spanning headers
  reconstructed from delimited column names; `sort_by`, `drop_cols`,
  `collapse_repeats`, and an indented clinical `stub_cols`.
- **Borders / zones + style verbs** — `border_side` / `border` / `border_tfl`,
  and `style_header` / `style_body` / `style_cols` / `style_zone`.
- **Titles / footnotes** rendered as width-matched blocks; **PNG/JPEG figures**
  embedded at native DPI (reads PNG `pHYs` / JPEG JFIF density).

### Deferred

See `BUILD_REPORT.md` for the list of R features not yet ported (multi-frame
tables, `assemble_rtf`, gtsummary/rtables/flextable/huxtable adapters, the full
options system).
