# Render every cross-check case with the R package.
#
# Usage (from the repo root, with the R package checked out beside it):
#   Rscript data-raw/xcheck/render_r.R [path/to/rtfreporter]
#
# The path should be a checkout of the R commit the port tracks (0.8.2.9026,
# 2385a6b, since 0.5.0; see README.md), so the goldens say which R the port
# matches.  Writes one RTF per case into tests/xcheck_golden/, which is
# committed so the Python test suite can compare against R's output without
# needing R installed.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  # no devtools: the installed package (`R CMD INSTALL <pkg>` first)
  suppressMessages(library(rtfreporter))
}

if (!requireNamespace("jsonlite", quietly = TRUE)) {
  stop("jsonlite is required: install.packages('jsonlite')")
}

here    <- file.path(getwd(), "data-raw", "xcheck")
out_dir <- file.path(getwd(), "tests", "xcheck_golden")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)

spec  <- jsonlite::fromJSON(file.path(here, "cases.json"), simplifyVector = FALSE)
cases <- spec$cases

# An index may be given as {"r": 1, "py": 0}; take the R side.
# `[[` rather than `$`: `$` partial-matches, so a {"rtf_border": ...} object
# would be mistaken for an index object.
pick <- function(v) if (is.list(v) && !is.null(v[["r"]])) v[["r"]] else v

as_df <- function(cols) {
  # a JSON null is a missing value, not a dropped one
  cols <- lapply(cols, function(v)
    unlist(lapply(v, function(z) if (is.null(z)) NA else z), use.names = FALSE))
  as.data.frame(cols, stringsAsFactors = FALSE, check.names = FALSE)
}

# A border written as JSON: {"all": true, "inside_h": "double", "top": false}
# -> rtf_border(...).  A side is TRUE / FALSE / a style name, or an object
# {"style": , "width": , "color": } -> rtf_border_line().
as_border <- function(b) {
  sides <- lapply(b, function(v) {
    if (is.list(v)) do.call(rtf_border_line, v) else v
  })
  do.call(rtf_border, sides)
}

# A title / footnote block: strings, or named rows {"l": , "c": , "r": }.
as_block <- function(rows) {
  lapply(rows, function(r) if (is.list(r)) unlist(r) else r)
}

# Block-level style for rtf_titles() / rtf_footnotes(): a border is written
# as JSON, everything else passes through.
as_style <- function(st) {
  if (!is.null(st$border)) st$border <- as_border(st$border)
  st
}

written <- character(0)

for (case in cases) {
  id <- case$id
  df <- as_df(case$data)

  a <- lapply(case$as_rtftables, pick)

  # blank_rows_by_change is expressed as the column to watch.
  if (!is.null(a$blank_rows_by_change)) {
    a$blank_rows <- blank_rows_by_change(unlist(a$blank_rows_by_change))
    a$blank_rows_by_change <- NULL
  }
  # blank_rows positions, [0, 3, -1]: one numeric vector
  if (is.list(a$blank_rows) && all(vapply(a$blank_rows, is.numeric, logical(1L)))) {
    a$blank_rows <- unlist(a$blank_rows)
  }
  for (nm in c("sort_by", "drop_cols", "collapse_repeats", "page_by",
               "col_rel_width", "col_header", "row_title")) {
    if (!is.null(a[[nm]])) a[[nm]] <- unlist(a[[nm]], use.names = FALSE)
  }
  # stub: {"vars": [...], "layout": , "label_span": , ...} -> stub_spec().
  if (is.list(a$stub)) {
    s <- a$stub
    s$vars <- unlist(s$vars, use.names = FALSE)
    if (!is.null(s$group_summary)) s$group_summary <- unlist(s$group_summary)
    a$stub <- do.call(stub_spec, s)
  }
  # cell_styles: one entry per row, null or {"bold": [null, true], ...};
  # a null inside a vector is NA ("use the column's own").
  if (!is.null(a$cell_styles)) {
    a$cell_styles <- lapply(a$cell_styles, function(r) {
      if (is.null(r)) return(NULL)
      lapply(r, function(v) unlist(lapply(v, function(z) if (is.null(z)) NA else z)))
    })
  }
  # A whole-table border written as {"rtf_border": {...}}.
  if (is.list(a$border) && !is.null(a$border$rtf_border)) {
    a$border <- as_border(a$border$rtf_border)
  }

  # A shared table style: {"align": , "header_bold": , ...} -> rtf_table_style()
  # ({} = its defaults).
  if (!is.null(case$table_style)) a$style <- do.call(rtf_table_style, case$table_style)

  # A listing: {"cols": [{"name": , "width": , ...}, ...], "spacer": , ...} ->
  # listing_spec(), handed to as_rtftables(listing = ).
  if (!is.null(case$listing)) {
    L <- case$listing
    cols <- lapply(L$cols, function(cl) {
      nm <- unlist(cl$name); cl$name <- NULL
      do.call(listing_col, c(list(nm), lapply(cl, function(v) if (is.list(v)) unlist(v) else v)))
    })
    largs <- L; largs$cols <- NULL
    a$listing <- do.call(listing_spec, c(list(cols), lapply(largs, function(v) if (is.list(v)) unlist(v) else v)))
  }
  pages <- do.call(as_rtftables, c(list(df), a))

  # Post-hoc zone borders, applied to every page.
  if (!is.null(case$style_zone)) {
    zones <- lapply(case$style_zone, as_border)
    pages <- do.call(style_zone, c(list(pages), zones))
  }

  # A content's own title / footnote block border (a plan's plan_titles(border =)):
  # the page's attribute, which rtf_tables() keeps with it -- on every page.
  for (nm in c("titles", "footnotes")) {
    b <- case[[paste0(nm, "_border")]]
    if (!is.null(b)) {
      pages <- lapply(pages, function(p) {
        attr(p, paste0("rtf_", nm, "_border")) <- as_border(b)
        p
      })
    }
  }

  doc_args <- list()
  if (!is.null(case$page)) {
    doc_args$page <- do.call(rtf_page, lapply(case$page, pick))
  }
  if (!is.null(case[["style"]])) {   # [[ ]]: `$` would partial-match style_zone
    # an rtf_style() given to the document (R 0.9.0 removed
    # rtf_default_format(), #975)
    # a section's border is written as JSON, like a block-level one
    st <- case[["style"]]
    for (sec in c("titles", "footnotes", "header", "footer")) {
      if (!is.null(st[[sec]][["border"]])) st[[sec]][["border"]] <- as_border(st[[sec]][["border"]])
    }
    doc_args$style <- do.call(rtf_style, st)
  }
  # The declared fonts, first = the default: a list of family names.
  if (!is.null(case$font_table)) {
    doc_args$font_table <- lapply(case$font_table, function(f) list(name = f))
  }
  # A watermark: a bare string, or {"text": , "angle": , ...} for rtf_watermark().
  if (!is.null(case$watermark)) {
    doc_args$watermark <- if (is.list(case$watermark))
      do.call(rtf_watermark, case$watermark) else case$watermark
  }
  # Tokens of one's own: {"STUDY": "ABC-123", ...}.
  if (!is.null(case$tokens)) doc_args$tokens <- case$tokens
  doc <- do.call(rtf_document, doc_args)

  # rtf_tables() arguments: titles, auto_title, ... (a table's format is
  # as_rtftables()'s)
  rt <- lapply(case$rtf_tables %||% list(), pick)
  doc <- do.call(rtf_tables, c(list(doc, pages), rt))
  # `then`: more rtf_tables() calls after the first (the flow placement, R
  # 0.9.0): each with its own data, and `input` says what is handed over --
  # as_rtftables() pages (the default), the data frame itself, or an
  # rtftable() of it.
  for (nx in case$then %||% list()) {
    ndf <- as_df(nx$data)
    nin <- nx$input %||% "pages"
    tbl <- switch(nin,
      pages    = do.call(as_rtftables, c(list(ndf), lapply(nx$as_rtftables %||% list(), pick))),
      data     = ndf,
      rtftable = rtftable(ndf))
    doc <- do.call(rtf_tables, c(list(doc, tbl), lapply(nx$rtf_tables %||% list(), pick)))
  }
  if (!is.null(case[["titles"]])) {   # [[ ]]: `$` would partial-match titles_border
    doc <- do.call(rtf_titles, c(list(doc, list(as_block(case[["titles"]]))),
                                 as_style(case$titles_style)))
  }
  if (!is.null(case[["footnotes"]])) {   # [[ ]]: `$` would partial-match footnotes_border
    doc <- do.call(rtf_footnotes, c(list(doc, list(as_block(case[["footnotes"]]))),
                                    as_style(case$footnotes_style)))
  }

  if (!is.null(case$header) || !is.null(case$footer)) {
    to_rows <- function(rows) lapply(rows, function(r) unlist(r))
    sec <- list()
    drop_h <- isTRUE(case$header_drop_empty_rows)
    drop_f <- isTRUE(case$footer_drop_empty_rows)
    # more band arguments, {"width_twips": , "border": {...}}; the border is
    # written as JSON, like a block-level one
    band_args <- function(a) {
      a <- a %||% list()
      if (!is.null(a$border)) a$border <- as_border(a$border)
      a
    }
    if (!is.null(case$header)) {
      sec$header <- do.call(rtf_header, c(list(rows = to_rows(case$header),
                                               drop_empty_rows = drop_h),
                                          band_args(case$header_args)))
    }
    if (!is.null(case$footer)) {
      if (identical(case$footer_border, "none")) {
        sec$footer <- rtf_footer(rows = to_rows(case$footer), border = NULL,
                                 drop_empty_rows = drop_f)
      } else {
        sec$footer <- do.call(rtf_footer, c(list(rows = to_rows(case$footer),
                                                 drop_empty_rows = drop_f),
                                            band_args(case$footer_args)))
      }
    }
    doc <- rtf_section(doc, page = 1, secinfo = sec)
  }

  path <- file.path(out_dir, paste0(id, ".rtf"))
  if (file.exists(path)) file.remove(path)
  # The run tokens: a fixed program and time, so R and the port agree.
  if (!is.null(case$run)) {
    old <- options(rtfreporter.render_time = as.POSIXct(case$run$render_time))
    generate_rtfreport(doc, path, program = case$run$program)
    options(old)
  } else {
    generate_rtfreport(doc, path)
  }
  written <- c(written, id)
  cat("  wrote", id, "\n")
}

cat("\n", length(written), "golden files written to", out_dir, "\n")
