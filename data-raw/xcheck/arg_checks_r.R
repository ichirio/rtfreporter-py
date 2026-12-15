# The R package's argument checks that the port lacked (P3 of the parity
# audit), for tests/test_arg_checks_vs_r.py: each case is one call with one
# bad argument, and its error message as R writes it.  A case whose value is
# null is a call R accepts (the Python side checks it runs).
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/arg_checks_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/arg_checks.json.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}

err <- function(expr) tryCatch({ force(expr); NULL },
                               error = function(e) conditionMessage(e))
df <- data.frame(g = c("a", "a", "b"), x = c("1", "2", "3"),
                 stringsAsFactors = FALSE)
tb <- rtftable(df)
doc_with <- function(...) rtf_document() |> rtf_tables(tb, ...)

cases <- list(
  # as_rtftables
  max_rows_negative     = err(as_rtftables(df, max_rows = -1)),
  max_rows_logical      = err(as_rtftables(df, max_rows = TRUE)),
  max_rows_fraction     = err(as_rtftables(df, max_rows = 1.5)),
  min_group_rows_neg    = err(as_rtftables(df, max_rows = 2, group_col = "g",
                                           min_group_rows = -1)),
  cont_label_na         = err(as_rtftables(df, cont_label = NA)),
  cont_label_null       = err(as_rtftables(df, cont_label = NULL)),
  blank_row_first_str   = err(as_rtftables(df, blank_row_first = "yes")),
  blank_row_end_str     = err(as_rtftables(df, blank_row_end = "yes")),
  count_blank_rows_str  = err(as_rtftables(df, count_blank_rows = "yes")),
  group_col_logical     = err(as_rtftables(df, group_col = TRUE)),
  group_col_fraction    = err(as_rtftables(df, group_col = 0.5)),
  group_by_bogus        = err(as_rtftables(df, group_col = "g", group_by = "bogus")),
  na_null               = err(as_rtftables(df, na = NULL)),
  read_meta_typo        = err(as_rtftables(df, read_meta = "lables")),
  split_rows_missing    = err(as_rtftables(df, split = "rows", max_rows = 2)),
  split_rows_fraction   = err(as_rtftables(df, split = "rows", split_rows = 1.5)),
  # rtftable
  row_height_exact_na   = err(rtftable(df, row_height_exact = NA)),
  row_height_exact_num  = err(rtftable(df, row_height_exact = 2)),
  table_width_negative  = err(rtftable(df, table_width_twips = -1)),
  row_height_fraction   = err(rtftable(df, row_height_twips = 1.5)),
  header_row_height_neg = err(rtftable(df, header_row_height_twips = -1)),
  blank_row_height_neg  = err(rtftable(df, blank_row_height_twips = -1)),
  cell_padding_neg      = err(rtftable(df, cell_padding_left_twips = -1)),
  column_widths_neg     = err(rtftable(df, column_widths_twips = c(-1, 100))),
  font_size_zero        = err(rtftable(df, font_size_half_points = 0)),
  col_header_align_bad  = err(rtftable(df, col_header_align = "middle")),
  blank_row_normalize_bad = err(rtftable(df, blank_row_normalize = "foo")),
  read_attributes_str   = err(rtftable(df, read_attributes = "x")),
  # stub, blank rows
  stub_indent_fraction  = err(stub_cols(df, c("g", "x"), indent = 1.5)),
  stub_spec_indent_fraction = err(stub_spec(c("g", "x"), indent = 1.5)),
  by_change_group_by_bad = err(blank_rows_by_change("g", group_by = "bogus")),
  by_rule_where_bad     = err(blank_rows_by_rule(col = "x", pattern = "1",
                                                 where = "nowhere")),
  by_rule_pattern_vec   = err(blank_rows_by_rule(col = "x", pattern = c("1", "2"))),
  by_rule_col_vec       = err(blank_rows_by_rule(col = c("x", "g"), pattern = "1")),
  # document, page, bands, styles
  font_table_empty      = err(rtf_document(font_table = list())),
  color_table_string    = err(rtf_document(color_table = "#FF0000")),
  page_margin_zero      = err(rtf_page(margin_left_in = 0)),
  page_margin_negative  = err(rtf_page(margin_top_in = -1)),
  page_width_inf        = err(rtf_page(width_in = Inf)),
  paper_size_vector     = err(rtf_page(paper_size = c("A4", "Letter"))),
  header_width_fraction = err(rtf_header(list("A"), width = 1.5)),
  header_width_inf      = err(rtf_header(list("A"), width = Inf)),
  header_width_twips_neg = err(rtf_header(list("A"), width_twips = -1)),
  footer_row_height_frac = err(rtf_footer(list("A"), row_height_twips = 1.5)),
  footer_padding_neg    = err(rtf_footer(list("A"), cell_padding_left_twips = -1)),
  style_title_width_frac = err(rtf_style(title_width = 1.5)),
  style_footnote_width_frac = err(rtf_style(footnote_width = 1.5)),
  table_style_row_height_neg = err(rtf_table_style(row_height_twips = -1)),
  table_style_padding_frac = err(rtf_table_style(cell_padding_top_twips = 1.5)),
  # assemble, formatters
  assemble_recursive_str = err(assemble_folder(tempdir(), recursive = "yes")),
  count_paren_nbsp_null = err(fmt_count_paren("1 (2.0%)", nbsp = NULL)),
  right_align_nbsp_null = err(fmt_right_align("1", nbsp = NULL)),
  value_paren_nbsp_null = err(fmt_value_paren("1 (2.0)", nbsp = NULL)),
  # column headers, style verbs, pagination
  col_cell_reversed     = err(col_cell(c(2, 1), "A")),
  col_cell_zero         = err(col_cell(0, "A")),
  col_cell_three        = err(col_cell(c(1, 2, 3), "A")),
  col_cell_na           = err(col_cell(NA, "A")),
  col_header_ragged     = err(rtf_col_header(c("a", "b"), c("a", "b", "c"))),
  style_body_color_name = err(style_body(tb, color = "red")),
  paginate_cols_logical = err(paginate_cols(tb, at = TRUE)),
  paginate_cols_fraction = err(paginate_cols(tb, at = 1.5)),
  listing_spec_named    = err(listing_spec(list(a = listing_col("x"))))
)
out <- file.path(getwd(), "tests", "xcheck_golden", "arg_checks.json")
writeLines(jsonlite::toJSON(cases, auto_unbox = TRUE, null = "null", pretty = TRUE), out)
cat("wrote", out, "\n")
