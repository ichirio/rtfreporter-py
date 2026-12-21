# The R side of P5b batch 3 (cell formats, decimals and styles): values the
# ported tests compare with R's -- what print() shows for a border and a table
# style, and the rows .render_rtftable() writes for the decimal-split and
# element-style cases.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/p5b_formats_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/p5/<test file>/<id>.json.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}

root <- file.path(getwd(), "tests", "xcheck_golden", "p5")
put_json <- function(name, id, x) {
  d <- file.path(root, name)
  dir.create(d, showWarnings = FALSE, recursive = TRUE)
  writeLines(jsonlite::toJSON(x, auto_unbox = FALSE, pretty = TRUE, null = "null",
                              digits = NA),
             file.path(d, paste0(id, ".json")), useBytes = TRUE)
}
co <- function(x) utils::capture.output(print(x))

# ---- styles: print() --------------------------------------------------------
local({
  S <- rtf_border_line
  put_json("styles", "print", list(
    line_color = co(S("double", width = 20L, color = "#FF0000")),
    line_plain = co(S("single")),
    border = co(rtf_border(top = S("single"),
                           bottom = S("dot", width = 10L, color = "#00FF00"))),
    border_inside = co(rtf_border(top = TRUE, inside_h = "double")),
    table_border = co(rtfreporter:::.rtf_table_border(
      header = rtf_border(top = S("single"), bottom = S("single", color = "#123456")),
      body = rtf_border(top = S("dot")))),
    style_tfl = co(rtf_table_style_tfl()),
    style_center = co(rtf_table_style_with(rtf_table_style_tfl(), header_align = "center")),
    style_pad = co(rtf_table_style(align = "left", bold = TRUE,
                                   cell_padding_left_twips = 72L,
                                   cell_padding_top_twips = 20L,
                                   border_group = rtf_border(bottom = TRUE)))
  ))
})

# ---- decimal-split: the rows .render_rtftable() writes -----------------------
local({
  W  <- 9360L
  df <- data.frame(
    Statistic = c("n", "Mean", "SD", "Median", "p-value", "Category"),
    Value     = c("12", "3.45", "-0.7", "100.0", "<0.001", "n (%)"),
    Other     = c("1", "2", "3", "4", "5", "6"),
    stringsAsFactors = FALSE)
  vert <- rtf_border(left = rtf_border_line("single"),
                     right = rtf_border_line("single"),
                     inside_v = rtf_border_line("single"))
  r <- function(t) rtfreporter:::.render_rtftable(t, W)
  put_json("decimal_split", "rows", list(
    default = r(set_decimal_split(rtftable(df, col_rel_width = c(3, 2, 2)), cols = "Value")),
    padding = r(set_decimal_split(rtftable(df, col_rel_width = c(3, 2, 2),
                                           cell_padding_left_twips = 72L,
                                           cell_padding_right_twips = 72L), cols = "Value")),
    vertical = r(set_decimal_split(style_zone(rtftable(df, col_rel_width = c(3, 2, 2)),
                                              body = vert), cols = "Value")),
    bold = r(set_decimal_split(style_body(rtftable(df, col_rel_width = c(3, 2, 2)),
                                          rows = 2, cols = 2, bold = TRUE), cols = "Value")),
    spanning = r(set_decimal_split(rtftable(df, col_rel_width = c(3, 2, 2),
      col_header = list(list(col_cell(c(2, 3), "Statistics")),
                        c("Statistic", "Value", "Other"))), cols = "Value"))
  ))
})

# ---- element-style: the rows .render_rtftable() writes ------------------------
local({
  df <- data.frame(a = c("x", "y"), b = c("1", "2"), stringsAsFactors = FALSE)
  r <- function(t, ...) rtfreporter:::.render_rtftable(t, 9360L, ...)
  put_json("element_style", "rows", list(
    plain = r(rtftable(df, border = "none")),
    fs24 = r(rtftable(df, border = "none", font_size_half_points = 24L)),
    fs24_rh400 = r(rtftable(df, border = "none", font_size_half_points = 24L,
                            row_height_twips = 400L)),
    fs24_docrh500 = r(rtftable(df, border = "none", font_size_half_points = 24L),
                      doc_row_height = 500L),
    rh0 = r(rtftable(df, border = "none", row_height_twips = 0L))
  ))
})
