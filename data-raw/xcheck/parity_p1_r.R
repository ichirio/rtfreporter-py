# The R side of the P1 parity fixes (docs/review/py-r-parity-2026-12-16.md in
# the dev notes), for tests/test_parity_p1_vs_r.py:
#
#   * as_rtftables(align_count_pct = ) with TRUE, a built-in's name, a
#     function and a list;
#   * number and logical cells written as R's as.character() writes them;
#   * the fmt_* helpers and round_num() on vectors with NA and U+200B;
#   * style_cols() (header_color, positional arguments, a page list) and
#     style_zone() on a page list;
#   * shortened choice values (match.arg);
#   * sort_desc = TRUE, with the missing keys last;
#   * rtftable(border = ) with an rtf_table_style() and a plain list of zones.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/parity_p1_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/parity_p1/ (*.rtf and values.json).

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  # no devtools: the installed package (`R CMD INSTALL <pkg>` first)
  suppressMessages(library(rtfreporter))
}

out_dir <- file.path(getwd(), "tests", "xcheck_golden", "parity_p1")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)

write_doc <- function(content, id) {
  doc <- rtf_document() |> rtf_tables(content)
  generate_rtfreport(doc, file.path(out_dir, paste0(id, ".rtf")), overwrite = TRUE)
}
err <- function(expr) tryCatch({ force(expr); NA_character_ },
                               error = function(e) conditionMessage(e))

# ---- 1. align_count_pct ----------------------------------------------------
ae <- data.frame(
  Term    = c("Any event", "Headache", "Nausea", "Fatigue"),
  Placebo = c("12 (40.0)", "3 (10.0)", "0", "10 (33.3)"),
  Drug    = c("25 (83.3)", "9 (30.0)", "1 (3.3)", "0"),
  check.names = FALSE, stringsAsFactors = FALSE)
my_fmt <- function(x) toupper(x)
acp <- list(
  acp_true          = TRUE,
  acp_count_paren   = "count_paren",
  acp_fmt_count_paren = "fmt_count_paren",
  acp_count_paren_bare = "count_paren_bare",
  acp_value_paren   = "value_paren",
  acp_right_align   = "right_align",
  acp_count_pct     = "count_pct",
  acp_function      = fmt_count_paren,
  acp_list          = list(NULL, "count_paren", "right_align")
)
for (id in names(acp)) {
  write_doc(as_rtftables(ae, align_count_pct = acp[[id]]), id)
}

# ---- 2. number and logical cells -------------------------------------------
num <- data.frame(
  Label = c("a", "b", "c", "d"),
  Dbl   = c(1, 2.5, 100000, 1 / 3),
  Small = c(1e-04, 0.25, -2, Inf),
  Big   = c(123456, 1e15, 100000.1, NA),
  Lgl   = c(TRUE, FALSE, NA, TRUE),
  Int   = c(1L, 100000L, NA, -3L),
  stringsAsFactors = FALSE)
write_doc(list(rtftable(num)), "cells_rtftable")
write_doc(as_rtftables(num), "cells_as_rtftables")

# ---- 3. the fmt_* helpers on vectors ---------------------------------------
values <- list(
  count_paren      = fmt_count_paren(c("3 (5.0)", "12 (50.0)", NA, "12\u200b(50.0)")),
  count_paren_bare = fmt_count_paren(c("3 (5.0)", "12", NA), bare = TRUE),
  right_align_num  = fmt_right_align(c(3, 12, NA)),
  value_paren      = fmt_value_paren(c("5.1 (1.2)", "10.25 (0.3)", NA)),
  count_pct        = fmt_count_pct(c(1, 10, NA), c(0.1, 0.5, 0.2)),
  round_num        = round_num(c(0.5, 1.5, 2.5, NA)),
  # ---- 5. shortened choice values (match.arg) ----
  count_pct_perc   = fmt_count_pct(c(1, 10), c(10, 50), pct_unit = "perc"),
  signif_fix       = fmt_signif(c(0.000123, 12.3456), digits = 2L, small = "fix"),
  err_split        = err(as_rtftables(ae, split = "g")),
  err_split_bad    = err(as_rtftables(ae, split = "zz")),
  err_group_by_bad = err(as_rtftables(ae, group_by = "zz")),
  err_acp_bad      = err(as_rtftables(ae, align_count_pct = "bogus")),
  err_acp_type     = err(as_rtftables(ae, align_count_pct = 1)),
  err_sort_desc    = err(as_rtftables(ae, sort_by = "Term", sort_desc = c(TRUE, FALSE))),
  err_style_cols_color = err(style_cols(rtftable(ae), color = "red")),
  err_style_cols_flag  = err(style_cols(rtftable(ae), bold = "yes")),
  err_style_zone_list  = err(style_zone(list(rtftable(ae), "x"), body = rtf_border(bottom = TRUE)))
)
jsonlite::write_json(values, file.path(out_dir, "values.json"), auto_unbox = TRUE,
                     na = "null", pretty = TRUE)

# shortened choices in a table
grp <- data.frame(SOC = c("Cardiac", "Cardiac", "Cardiac", "Gastro", "Gastro", "Gastro"),
                  PT  = c("AF", "Brady", "Tachy", "Nausea", "Vomiting", "Diarrhoea"),
                  N   = c("3", "1", "2", "8", "4", "2"), stringsAsFactors = FALSE)
write_doc(as_rtftables(grp, split = "group_s", group_col = "SOC", max_rows = 4L,
                       group_by = "val", blank_rows = "between_groups"),
          "prefix_split_group_by")
write_doc(as_rtftables(grp, stub = stub_spec(c("SOC", "PT"), layout = "col")),
          "prefix_stub_layout")
write_doc(list(rtftable(grp, blank_rows = blank_rows_by_rule("PT", "^V", where = "aft")) |>
                 add_header_row(c("", "Term", "n"), .position = "bot")),
          "prefix_rule_position")
write_doc(list(rtftable(grp, border = rtf_border(bottom = rtf_border_line("dou")))),
          "prefix_border_line")

# ---- 4. style_cols / style_zone --------------------------------------------
t4 <- rtftable(ae, col_header = list(c("", "Treatment", "Treatment"),
                                     c("Term", "Placebo", "Drug")))
write_doc(list(style_cols(t4, cols = c("Placebo", "Drug"), header_color = "#C00000",
                          header_bold = TRUE, color = "#1F4E79")),
          "style_cols_header_color")
# positional, in R's order: cols, align, bold
write_doc(list(style_cols(t4, "Drug", "right", TRUE)), "style_cols_positional")
pages <- as_rtftables(ae, split = "rows", split_rows = 2L)
write_doc(style_cols(pages, cols = "Drug", header_color = "#7F7F7F", italic = TRUE),
          "style_cols_pages")
write_doc(style_zone(pages, last_row = rtf_border(bottom = "double")), "style_zone_pages")
# a promoted label cell keeps the column's header colour
t4p <- style_header(t4, row = 2L, cols = "Drug", border = rtf_border(bottom = "double")) |>
  style_cols(cols = "Drug", header_color = "#C00000")
write_doc(list(t4p), "style_cols_header_color_promoted")

# ---- 6. sort_desc ----------------------------------------------------------
srt <- data.frame(K = c("c", NA, "a", "c", NA, "b"), K2 = c(2, 1, 3, 1, 2, NA),
                  V = c("1", "2", "3", "4", "5", "6"), stringsAsFactors = FALSE)
write_doc(as_rtftables(srt, sort_by = "K", sort_desc = TRUE), "sort_desc_true")
write_doc(as_rtftables(srt, sort_by = c("K", "K2"), sort_desc = c(FALSE, TRUE)),
          "sort_desc_two_keys")

# ---- 7. rtftable(border = ) ------------------------------------------------
st <- rtf_table_style(border_header = rtf_border(top = "double", bottom = TRUE),
                      border_last_row = rtf_border(bottom = TRUE))
write_doc(list(rtftable(ae, border = st)), "border_table_style")
write_doc(list(rtftable(ae, border = list(header = list(top = "double", bottom = "single",
                                                         width = 20),
                                          body = list(bottom = "dash"),
                                          last_row = list(bottom = "thick", width = 30)))),
          "border_plain_list")

cat("wrote", out_dir, "\n")
