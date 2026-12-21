# The R side of P5b batch 4 of the parity plan (listings, pagination and
# adapters): R test files that Python covered only thinly, ported to
# tests/test_r_*.py.  The documents those tests build are written here by R,
# so the Python tests compare their output byte for byte; values R computes
# are written as JSON.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/p5b4_r.R [path/to/rtfreporter]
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
                              digits = NA),
             file.path(dir_of(name), paste0(id, ".json")), useBytes = TRUE)
}
# each page's body as a list of rows (character), for a page list
page_rows <- function(p) lapply(p, function(t) {
  d <- t$data
  lapply(seq_len(nrow(d)), function(i) vapply(d[i, , drop = FALSE], function(v) {
    v <- as.character(v); if (is.na(v)) "" else v }, ""))
})

# ---- cont-label-factor --------------------------------------------------------
local({
  nm <- "cont_label_factor"
  fd <- function(levels = c("A", "B")) {
    data.frame(grp = factor(rep(c("A", "B"), each = 5), levels = levels),
               lbl = paste0("row", 1:10), n = as.character(1:10),
               stringsAsFactors = FALSE)
  }
  put_json(nm, "pages", list(
    group_force = page_rows(as_rtftables(fd(), split = "group_force", max_rows = 4,
                                         group_col = 1, group_by = "value")),
    group_safe = page_rows(as_rtftables(fd(), split = "group_safe", max_rows = 4,
                                        group_col = 1, group_by = "value")),
    sort_levels = page_rows(as_rtftables(fd(levels = c("B", "A")), split = "group_force",
                                         max_rows = 4, group_col = 1, group_by = "value",
                                         sort_by = 1))))
})

# ---- cov-gt -------------------------------------------------------------------
local({
  nm <- "cov_gt"
  library(gt)
  one <- function(t) list(rows = page_rows(list(t))[[1L]],
                          footnotes = attr(t, "rtf_footnotes") %||% list(),
                          header = if (is.list(t$col_header)) t$col_header[[length(t$col_header)]]
                                   else t$col_header %||% list())
  df <- data.frame(id = c("a", "b", "c"), x = c(1, 2, 3), y = c(4, 5, 6),
                   stringsAsFactors = FALSE)
  out <- list()
  out$standard <- one(as_rtftable(gt(df, rowname_col = "id") |>
    tab_footnote("Note one", cells_body(columns = x, rows = 1)) |>
    tab_footnote("Note two", cells_stub(rows = 2)) |>
    opt_footnote_marks(marks = "standard")))
  g <- gt(df, rowname_col = "id") |> opt_footnote_marks("extended")
  for (i in 1:5) g <- tab_footnote(g, paste("Body note", i), cells_body(columns = x, rows = 1))
  out$extended <- one(as_rtftable(tab_footnote(g, "Label note", cells_column_labels(y))))
  out$custom <- one(as_rtftable(gt(df) |>
    tab_footnote("First", cells_body(columns = x, rows = 1)) |>
    tab_footnote("Second", cells_body(columns = x, rows = 2)) |>
    tab_footnote("Third", cells_body(columns = x, rows = 3)) |>
    opt_footnote_marks(marks = c("p", "q"))))
  d2 <- data.frame(g = c("A", "A", "B"), id = c("a", "b", "c"), x = c(1, 2, 3))
  out$two_stub_cols <- one(as_rtftable(gt(d2, rowname_col = c("g", "id")) |>
    tab_footnote("On id", cells_stub(rows = 2, columns = "id")) |>
    tab_footnote("On g", cells_stub(rows = 3, columns = "g"))))
  out$two_stub_body <- one(as_rtftable(gt(d2, rowname_col = c("g", "id")) |>
    tab_footnote("On id", cells_stub(rows = 2, columns = "id")) |>
    tab_footnote("On x", cells_body(rows = 3, columns = x))))
  d3 <- data.frame(id = c("a", "b", "c"), x = c(1, 2, 3), y = c(4, 5, 6),
                   grp = c("G1", "G1", "G2"))
  out$summary_marks <- one(as_rtftables(gt(d3, rowname_col = "id", groupname_col = "grp") |>
    summary_rows(groups = everything(), columns = c(x, y), fns = list(Total = "sum")) |>
    tab_footnote("Sum note", cells_summary(groups = "G1", columns = x, rows = 1)) |>
    grand_summary_rows(columns = c(x, y), fns = list(All = "sum")) |>
    tab_footnote("Grand note", cells_grand_summary(columns = y, rows = 1)))[[1L]])
  d4 <- data.frame(id = c("a", "b", "c"), x = c(1, 2, 3), grp = c("G1", "G1", "G2"))
  out$summary_body <- one(as_rtftables(gt(d4, rowname_col = "id", groupname_col = "grp") |>
    summary_rows(groups = everything(), columns = x, fns = list(Total = ~sum(.))) |>
    grand_summary_rows(columns = x, fns = list(All = ~sum(.))))[[1L]])
  d5 <- data.frame(id = c("a", "b"), x = 1:2)
  out$hidden_spanner <- one(as_rtftable(gt(d5) |> tab_spanner("Sp", columns = c(x)) |>
    cols_hide(x) |> tab_footnote("Spanner note", cells_column_spanners("Sp")) |>
    tab_footnote("Label note", cells_column_labels(id))))
  d6 <- data.frame(x = c("A<span class=\"gt_footnote_marks\">7</span>",
                         "B<span class=\"gt_footnote_marks\"> </span>"))
  out$span <- one(as_rtftable(fmt_passthrough(gt(d6), x, escape = FALSE)))
  put_json(nm, "values", out)
})
