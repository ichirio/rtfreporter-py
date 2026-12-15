# The R side of P5 of the parity plan: the R test files that had no Python
# counterpart, ported to tests/test_r_*.py.  Every document those tests build
# is written here by R, so the Python tests compare their output byte for
# byte; values R computes (page names, data a test builds with R's random
# numbers) are written as JSON / CSV.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/p5_r.R [path/to/rtfreporter]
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
# a document (or a page list) as the RTF file the test compares with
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

# ---- blank-row-normalize ------------------------------------------------------
local({
  nm <- "blank_row_normalize"
  one <- function(df, ...) {
    rtf_document() |>
      rtf_section(page = 1, secinfo = list(header = NULL, footer = NULL)) |>
      rtf_tables(rtftable(df, ...))
  }
  mix <- data.frame(A = c("x", "", "y", "", "", "z"), B = c("1", "", "2", "", "", "3"),
                    stringsAsFactors = FALSE)
  put(nm, "mix_default", one(mix))
  put(nm, "mix_detect", one(mix, blank_row_normalize = "detect"))
  put(nm, "mix_none", one(mix, blank_row_normalize = "none"))
  put(nm, "mix_collapse", one(mix, blank_row_normalize = "collapse"))
  sep <- data.frame(A = c("x", "", "y"), B = c("1", "", "2"), stringsAsFactors = FALSE)
  put(nm, "separator_next_to_blank", one(sep, blank_rows = 2L))
  nbsp <- intToUtf8(160L)
  ind <- data.frame(A = c("Group", paste0(nbsp, nbsp, "Sub"), "x"), B = c("", "", "1"),
                    stringsAsFactors = FALSE)
  put(nm, "nbsp_indent", one(ind, blank_row_normalize = "detect"))
  df <- data.frame(grp = c("A", "A", "B", "B"), val = c("1", "", "2", ""),
                   stringsAsFactors = FALSE)
  put(nm, "paged", as_rtftables(df, split = "rows", split_rows = 3L))
})

# ---- paginate-names -----------------------------------------------------------
local({
  nm <- "paginate_names"
  d1 <- data.frame(visit = c("Wk1", "Wk1", "Wk2", "Wk2", "Wk2", "Wk4"),
                   val = c(10, 11, 20, 22, 21, 30))
  d2 <- data.frame(label = c("Demographics", "  Age", "  Sex", "Vital signs", "  Systolic",
                             "Lab values", "  Hb", "  Plt"), v = 1:8,
                   stringsAsFactors = FALSE)
  d3 <- data.frame(visit = rep("Wk1", 8L), val = 1:8)
  r1 <- rtfreporter:::.paginate_df(d1, split = "by_value", group_col = "visit")
  r2 <- rtfreporter:::.paginate_df(d2, split = "by_value")
  r3 <- rtfreporter:::.paginate_df(d3, split = "by_value", group_col = "visit", max_rows = 3L)
  put_json(nm, "names", list(
    group_col = names(r1), group_rows = unname(vapply(r1, nrow, 1L)),
    indent = names(r2),
    forced = names(r3), forced_base = rtfreporter:::.page_name_base(names(r3)),
    forced_rows = unname(vapply(r3, nrow, 1L))))
  put(nm, "group_col", as_rtftables(d1, split = "by_value", group_col = "visit"))
  put(nm, "forced", as_rtftables(d3, split = "by_value", group_col = "visit", max_rows = 3L))
})

# ---- border-group --------------------------------------------------------------
local({
  nm <- "border_group"
  bg <- data.frame(Item = c("Age", " Mean", " SD", "Sex", " Female", " Male",
                            "Race", " Asian", " White"),
                   Value = as.character(1:9), stringsAsFactors = FALSE)
  rule <- rtf_border(bottom = TRUE)
  put(nm, "group_rule", as_rtftables(bg, group_by = "indent",
                                     style = rtf_table_style(border_group = rule)))
  put(nm, "with_last_row", as_rtftables(bg, group_by = "indent",
        style = rtf_table_style(border_group = rule,
                                border_last_row = rtf_border(bottom = TRUE))))
  put(nm, "default_null", as_rtftables(bg, group_by = "indent",
                                       style = rtf_table_style()))
  put(nm, "no_groups", as_rtftables(bg, style = rtf_table_style(border_group = rule)))
  one <- data.frame(Item = c("Age", " Mean", " SD"), Value = c("1", "2", "3"),
                    stringsAsFactors = FALSE)
  put(nm, "one_group", as_rtftables(one, group_by = "indent",
                                    style = rtf_table_style(border_group = rule)))
  tb <- data.frame(Item = c("Age", " a1", " a2", " a3", " a4", " a5", "Sex", " F", " M"),
                   Value = as.character(1:9), stringsAsFactors = FALSE)
  put(nm, "split_group", as_rtftables(tb, group_by = "indent", split = "group_force",
                                      max_rows = 4,
                                      style = rtf_table_style(border_group = rule)))
  put(nm, "page_last_row", as_rtftables(bg, group_by = "indent", split = "group_safe",
        max_rows = 3, style = rtf_table_style(
          border_group = rtf_border(bottom = rtf_border_line("double")),
          border_last_row = rtf_border(bottom = TRUE))))
  put(nm, "between_groups", as_rtftables(bg, group_by = "indent",
                                         blank_rows = "between_groups",
                                         style = rtf_table_style(border_group = rule)))
  put_json(nm, "print_style",
           paste(capture.output(print(rtf_table_style(border_group = rule))), collapse = "\n"))
})

# ---- numpages-cache --------------------------------------------------------------
local({
  nm <- "numpages_cache"
  d <- dir_of(nm)
  np <- function(tag, n_pages, with_total = TRUE, book_slot = FALSE) {
    right <- if (with_total) "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}" else "Page {AUTO_PAGE}"
    doc <- rtf_section(rtf_document(), page = 1, secinfo = list(
      header = rtf_header(rows = list(c(l = tag, r = right))),
      footer = if (book_slot) rtf_footer(c(c = "{BOOK_PAGE}")) else NULL))
    doc <- rtf_tables(doc, replicate(n_pages, data.frame(A = 1L), simplify = FALSE),
                      titles = list(c(tag)))
    f <- file.path(d, sprintf("%s_%d%s%s.rtf", tag, n_pages,
                              if (with_total) "" else "_nototal",
                              if (book_slot) "_slot" else ""))
    generate_rtfreport(doc, f, overwrite = TRUE)
    f
  }
  f1 <- np("T1", 3L); f2 <- np("T2", 2L)
  assemble_rtf(c(f1, f2), file.path(d, "book.rtf"), overwrite = TRUE)
  assemble_rtf(c(f1, f2), file.path(d, "book_toc.rtf"), overwrite = TRUE,
               toc = c("T1", "T2"))
  s1 <- np("T1", 3L, book_slot = TRUE); s2 <- np("T2", 2L, book_slot = TRUE)
  assemble_rtf(c(s1, s2), file.path(d, "book_slot.rtf"), overwrite = TRUE,
               book_page = "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}")
  n1 <- np("T1", 2L, with_total = FALSE); n2 <- np("T2", 2L, with_total = FALSE)
  assemble_rtf(c(n1, n2), file.path(d, "book_nototal.rtf"), overwrite = TRUE)
})

cat("wrote", root, "\n")
