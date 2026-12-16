# The R side of P5b batch 2 of the parity plan: the R test files on column
# headers, widths and the stub that were only thinly covered in Python
# (col-header, block-width, default-widths, table-width-contract, stub-layout,
# stub-spec), ported to tests/test_r_*.py.  The documents those tests build
# are written here by R, so the Python tests compare their output byte for
# byte; the values R computes (widths, rendered rows) are written as JSON.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/p5b_headers_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/p5/<test file>/.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}
`%||%` <- function(a, b) if (is.null(a)) b else a

root <- file.path(getwd(), "tests", "xcheck_golden", "p5")
dir_of <- function(name) {
  d <- file.path(root, name)
  dir.create(d, showWarnings = FALSE, recursive = TRUE)
  d
}
put <- function(name, id, doc) {
  if (!inherits(doc, "rtf_document")) doc <- rtf_tables(rtf_document(), doc)
  f <- file.path(dir_of(name), paste0(id, ".rtf"))
  suppressMessages(generate_rtfreport(doc, f, overwrite = TRUE))
  invisible(f)
}
put_json <- function(name, id, x) {
  writeLines(jsonlite::toJSON(x, auto_unbox = TRUE, pretty = TRUE, null = "null",
                              na = "null", digits = NA),
             file.path(dir_of(name), paste0(id, ".json")), useBytes = TRUE)
}
# one table rendered alone, as rtfreporter:::.render_rtftable() writes it
rendered <- function(tbl, w = 9360L) {
  paste(rtfreporter:::.render_rtftable(tbl, w), collapse = "")
}
no_bands <- function() {
  rtf_document() |> rtf_section(page = 1, secinfo = list(header = NULL, footer = NULL))
}

# ---- col-header ---------------------------------------------------------------
local({
  nm <- "col_header"
  df <- data.frame(Item = "x", A_N = 1L, A_M = 2.5, B_N = 3L, B_M = 4.5,
                   stringsAsFactors = FALSE)
  hdr <- rtf_col_header(
    list(col_cell(1, ""), col_cell(c(2, 5), "Treatment")),
    list(col_cell(1, ""), col_cell(c(2, 3), "Drug A"), col_cell(c(4, 5), "Drug B")),
    c("Item", "N", "Mean", "N", "Mean"))
  put(nm, "multi_row", no_bands() |> rtf_tables(list(rtftable(df, col_header = hdr))))
  df2 <- data.frame(Item = "x", A = 1, B = 2)
  put(nm, "m_sd", no_bands() |> rtf_tables(list(rtftable(df2, col_header = rtf_col_header(
    list(col_cell(1, ""), col_cell(c(2, 3), "M (SD)")))))))
  df3 <- data.frame(A = 1, B = 2, C = 3, D = 4)
  put(nm, "legacy_span", no_bands() |> rtf_tables(list(rtftable(df3, col_header = list(
    list(list(from = 1, to = 2, label = "G1"), list(from = 3, to = 4, label = "G2")),
    c("a", "b", "c", "d"))))))
})

# ---- block-width --------------------------------------------------------------
local({
  nm <- "block_width"
  tbl <- rtftable(data.frame(Stat = c("n", "Mean"), A = c("24", "45.2"),
                             stringsAsFactors = FALSE),
                  border = "tfl", column_widths_twips = c(1500L, 1200L))
  block <- function(fmt = NULL) {
    rtf_document(page = rtf_page(orientation = "landscape"),
                 style = fmt %||% rtf_style()) |>
      rtf_tables(tbl) |>
      rtf_titles(list("A title")) |>
      rtf_footnotes(list(c("Footnote line 1", "line 2")))
  }
  put(nm, "default", block())
  put(nm, "fn_page", block(rtf_style(footnote_width = "page")))
  put(nm, "fn_half", block(rtf_style(footnote_width = 0.5)))
  put(nm, "fn_8000", block(rtf_style(footnote_width = 8000L)))
  put(nm, "fn_content", block(rtf_style(footnote_width = "content")))
  put(nm, "title_page", block(rtf_style(title_format = "table", title_width = "page")))
  put(nm, "title_default", block(rtf_style(title_format = "table")))
  op <- options(rtfreporter.footnote_width = "page")
  put(nm, "fn_option", block())
  options(op)
  put(nm, "both_content", block(rtf_style(title_width = "content",
                                          footnote_width = "content")))
  hdr <- function(h) {
    rtf_document(page = rtf_page(orientation = "landscape")) |>
      rtf_section(page = 1, secinfo = list(header = h)) |>
      rtf_tables(tbl)
  }
  rows <- list(c(l = "L", r = "R"))
  put(nm, "hdr_none", hdr(rtf_header(rows = rows)))
  put(nm, "hdr_page", hdr(rtf_header(rows, width = "page")))
  put(nm, "hdr_half", hdr(rtf_header(rows, width = 0.5)))
  put(nm, "hdr_6000", hdr(rtf_header(rows, width = 6000L)))
  put(nm, "hdr_legacy", hdr(rtf_header(rows, width_twips = 5000L, width = "page")))
})

# ---- default-widths -----------------------------------------------------------
local({
  nm <- "default_widths"
  dm <- function(label = "Age (years)") {
    data.frame(Characteristic = c(label, "  Mean (SD)", "  Median"),
               Placebo = c("", "75.2 (8.59)", "76.0"),
               Active  = c("", "74.4 (7.89)", "75.0"),
               stringsAsFactors = FALSE)
  }
  w <- function(x) as.list(x)
  wide <- cbind(dm(strrep("x", 200)),
                as.data.frame(matrix("1", 3, 10, dimnames = list(NULL, paste0("V", 1:10)))))
  flat <- dm(strrep("x", 200))
  flat$Characteristic <- trimws(flat$Characteristic)
  short <- function(nd) {
    data.frame(Param = c("A", "B"),
               as.data.frame(matrix("1", 2, nd, dimnames = list(NULL, paste0("V", seq_len(nd))))),
               stringsAsFactors = FALSE)
  }
  term <- data.frame(Subject = c("S-001", "S-002"),
                     Term = c(strrep("long term ", 8), "x"),
                     Grade = c("1", "2"), Serious = c("N", "Y"),
                     stringsAsFactors = FALSE)
  d4 <- cbind(dm(), as.data.frame(matrix("1", 3, 4, dimnames = list(NULL, paste0("V", 1:4)))))
  pages <- paginate_cols(rtftable(d4), at = 5, keep = 1)
  put_json(nm, "widths", list(
    dm = w(default_col_widths(dm())),
    long = w(default_col_widths(dm(strrep("x", 60)))),
    huge = w(default_col_widths(dm(strrep("x", 200)), digits = 6L)),
    wide = w(default_col_widths(wide, digits = 6L)),
    flat = w(default_col_widths(flat, digits = 6L)),
    indented = w(default_col_widths(dm(strrep("x", 200)), digits = 6L)),
    short = lapply(c(1L, 2L, 3L, 6L, 12L), function(nd) w(default_col_widths(short(nd), digits = 6L))),
    short1 = w(default_col_widths(short(1L))),
    term = w(default_col_widths(term, digits = 6L)),
    split_rel = lapply(pages, function(p) p$col_rel_width)))
  put(nm, "no_widths", rtf_tables(rtf_document(), list(rtftable(dm()))))
  put(nm, "rel_widths", rtf_tables(rtf_document(), list(rtftable(dm(), col_rel_width = c(2, 1, 1)))))
})

# ---- table-width-contract -----------------------------------------------------
local({
  nm <- "table_width_contract"
  wdf <- data.frame(A = c("aaaa", "bb"), B = c("cccccccc", "d"),
                    C = c("ee", "ffff"), stringsAsFactors = FALSE)
  widths <- function(tbl) {
    doc <- rtf_document(page = list(orientation = "landscape"))
    doc <- rtf_section(doc, secinfo = list(header = rtf_header(list(c("T")))))
    doc <- rtf_tables(doc, list(tbl))
    path <- tempfile(fileext = ".rtf")
    on.exit(unlink(path), add = TRUE)
    generate_rtfreport(doc, path, overwrite = TRUE)
    txt  <- paste(readLines(path, warn = FALSE), collapse = "\n")
    rows <- strsplit(txt, "\\trowd", fixed = TRUE)[[1L]]
    cand <- lapply(rows, function(r) {
      as.integer(sub(".*cellx", "", regmatches(r, gregexpr("\\\\cellx[0-9]+", r))[[1L]]))
    })
    n <- cand[[which.max(vapply(cand, length, integer(1L)))]]
    diff(c(0L, n))
  }
  one <- function(...) as_rtftables(wdf, ...)[[1L]]
  lst <- data.frame(USUBJID = c("01-701-1015", "01-701-1023"),
                    AEDECOD = c("HYPERGLYCAEMIA", "SKIN ULCER"),
                    stringsAsFactors = FALSE)
  spec <- listing_spec(list(listing_col("USUBJID", width = 11),
                            listing_col("AEDECOD", width = 16)), spacer = FALSE)
  put_json(nm, "widths", list(
    nothing = widths(rtftable(wdf)),
    twips = widths(rtftable(wdf, table_width_twips = 6000L)),
    pct = widths(rtftable(wdf, table_width_pct = 50)),
    one_twips = widths(one(table_width_twips = 6000L)),
    auto = widths(one(auto_width = TRUE)),
    auto_twips = widths(one(auto_width = TRUE, table_width_twips = 6000L)),
    auto_pct = widths(one(auto_width = TRUE, table_width_pct = 50)),
    auto_frac = widths(one(auto_width = TRUE, table_width_pct_of_writable = 0.5)),
    listing = widths(as_rtftables(lst, listing = spec, table_width_twips = 6000L)[[1L]]),
    both_pct = widths(rtftable(wdf, table_width_pct = 50, table_width_pct_of_writable = 0.8)),
    one_both_pct = widths(one(table_width_pct = 50, table_width_pct_of_writable = 0.8)),
    auto_both_pct = widths(one(auto_width = TRUE, table_width_pct = 50,
                               table_width_pct_of_writable = 0.8))))
})

# ---- stub-layout --------------------------------------------------------------
local({
  nm <- "stub_layout"
  df <- data.frame(group = c("grp1", "grp1", "grp2", "grp2"),
                   label = c("label1", "label2", "label3", "label4"),
                   HOGE  = c("1 (1.11)", "2 (2.22)", "3 (3.33)", "4 (4.44)"),
                   stringsAsFactors = FALSE)
  r <- function(d, widths) rendered(rtftable(d, border = "tfl", column_widths_twips = widths))
  vars <- c("group", "label")
  out <- cbind(stub_cols(df, vars = vars, indent = 0L, label_span = TRUE),
               EXTRA = c("a", "b", "c", "d", "e", "f"))
  attr(out, "rtf_label_rows") <- c(1L, 4L)
  pg <- paginate_cols(rtftable(out, border = "tfl",
                               column_widths_twips = c(3000L, 3000L, 3000L)),
                      at = 3L, keep = 1L)
  d2 <- data.frame(group = c("grp1", "grp1"), label = c("label1", "label2"),
                   V = c("1.5", "2.25"), stringsAsFactors = FALSE)
  ds <- rtftable(stub_cols(d2, vars = vars, indent = 0L, label_span = TRUE),
                 border = "none", column_widths_twips = c(3000L, 3000L)) |>
    set_decimal_split(cols = 2L)
  put_json(nm, "rendered", list(
    columns = r(stub_cols(df, vars = vars, layout = "columns"), c(2000L, 3000L, 4000L)),
    span = r(stub_cols(df, vars = vars, indent = 0L, label_span = TRUE), c(4000L, 5000L)),
    no_span = r(stub_cols(df, vars = vars, indent = 0L), c(4000L, 5000L)),
    split = lapply(pg, rendered),
    decimal = rendered(ds)))
})

# ---- stub-spec ----------------------------------------------------------------
local({
  nm <- "stub_spec"
  ae <- data.frame(SOC = c("Cardiac", "Cardiac", "GI"),
                   PT  = c("AF", "Brady", "Nausea"),
                   N   = c("3 (2.1%)", "1 (0.7%)", "5 (3.5%)"),
                   stringsAsFactors = FALSE)
  put_json(nm, "rendered", list(
    span = rendered(as_rtftables(ae, stub = stub_spec(c("SOC", "PT"), indent = 0L,
                                                      label_span = TRUE),
                                 border = "tfl", auto_width = TRUE)[[1L]]),
    no_span = rendered(as_rtftables(ae, stub = stub_spec(c("SOC", "PT"), indent = 0L),
                                    border = "tfl", auto_width = TRUE)[[1L]])))
})
