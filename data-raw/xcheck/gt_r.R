# gt tables rendered with the R package, for the port's differential test
# (tests/test_gt_vs_r.py): the source column names kept verbatim (#458), and
# the gt metadata (alignment, widths, cell styles, labels, spanners) following
# its columns through `drop_cols` and `stub`.  The Python side builds the same
# tables with great_tables.
#
# Usage (from the repo root, with the R release checked out beside it):
#   Rscript data-raw/xcheck/gt_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/gt/.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  # no devtools: the installed package (`R CMD INSTALL <pkg>` first)
  suppressMessages(library(rtfreporter))
}
library(gt)

out_dir <- file.path(getwd(), "tests", "xcheck_golden", "gt")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)
write_doc <- function(pages, id) {
  doc <- rtf_document() |> rtf_tables(pages)
  generate_rtfreport(doc, file.path(out_dir, paste0(id, ".rtf")), overwrite = TRUE)
}

src <- data.frame(
  Characteristic  = c("Age, Mean (SD)", "Sex, n (%)", "Weight, kg"),
  `Drug A (N=60)` = c("54.2 (11.3)", "31 (51.7)", "70.1"),
  `2024 total`    = c("112", "58", "69.8"),
  check.names = FALSE, stringsAsFactors = FALSE)

# 1. non-syntactic names kept; a column addressed by its own name
g1 <- gt(src)
p1 <- as_rtftables(g1) |> set_col_header(c(`Drug A (N=60)` = "Drug A"))
write_doc(p1, "names_verbatim")
writeLines(names(p1[[1]]$data), file.path(out_dir, "names_verbatim.txt"))

# 2. drop_cols by name: alignment, widths and a user width follow the columns
g2 <- gt(src) |>
  cols_align("center", columns = `Drug A (N=60)`) |>
  cols_align("right", columns = `2024 total`) |>
  cols_width(Characteristic ~ pct(50), `Drug A (N=60)` ~ pct(30),
             `2024 total` ~ pct(20))
write_doc(as_rtftables(g2, drop_cols = "Drug A (N=60)"), "drop_align_width")

# 3. drop_cols with body cell styles and a spanner over the kept columns
g3 <- gt(src) |>
  tab_spanner("Treatment", columns = c(`Drug A (N=60)`, `2024 total`)) |>
  tab_style(cell_fill("#FFFF00"), cells_body(columns = `2024 total`, rows = 1)) |>
  tab_style(cell_text(weight = "bold"), cells_body(columns = Characteristic, rows = 2))
write_doc(as_rtftables(g3, drop_cols = "Drug A (N=60)"), "drop_styles_spanner")

# 4. stub on a gt table: labels, alignment and cell styles follow the stub
src4 <- data.frame(SOC = c("Cardiac", "Cardiac", "Skin"),
                   PT  = c("Palpitations", "Tachycardia", "Rash"),
                   n   = c("3", "1", "5"), stringsAsFactors = FALSE)
g4 <- gt(src4) |>
  cols_label(n = "Count") |>
  cols_align("center", columns = n) |>
  tab_style(cell_text(style = "italic"), cells_body(columns = n, rows = 2))
write_doc(as_rtftables(g4, stub = stub_spec(c("SOC", "PT"))), "stub_labels_styles")

# 5. stub + drop_cols together
src5 <- cbind(src4, ord = c("1", "2", "3"))
g5 <- gt(src5) |> cols_align("right", columns = n)
write_doc(as_rtftables(g5, stub = stub_spec(c("SOC", "PT")), drop_cols = "ord"),
          "stub_and_drop")

# 6. by_value + stub: each group's page keeps the gt labels and alignment
write_doc(as_rtftables(g4, split = "by_value", group_col = "SOC",
                       stub = stub_spec(c("SOC", "PT"))), "by_value_stub")
# 7-10. gt's footnote marks and several stub columns (rtfreporter-py #68):
# the marks on the cells, labels, spanners and titles, numbered as gt does,
# and the footnote lines' ^{n}.  With two stub columns R reads the body from
# the data and puts gt's marks on its stub and body cells (rtfreporter#1160).
df7 <- data.frame(g = c("A", "A", "B"), id = c("a", "b", "c"),
                  x = c(1, 2, 3), y = c(4, 5, 6), stringsAsFactors = FALSE)
write_doc(as_rtftables(gt(df7, rowname_col = c("g", "id"))), "two_stub")
g8 <- gt(df7, rowname_col = c("g", "id")) |> tab_header("T", "S") |>
  tab_spanner("Sp", columns = c(x, y)) |>
  tab_footnote("On x", cells_body(columns = x, rows = 2)) |>
  tab_footnote("On label", cells_column_labels(x)) |>
  tab_footnote("On id", cells_stub(rows = 2)) |>
  tab_footnote("General")
write_doc(as_rtftables(g8), "two_stub_marks")
df9 <- data.frame(id = c("a", "b", "c"), x = c(1, 2, 3), y = c(4, 5, 6),
                  stringsAsFactors = FALSE)
g9 <- gt(df9, rowname_col = "id") |> tab_header("T", "S") |>
  tab_spanner("Sp", columns = c(x, y)) |>
  tab_footnote("On y", cells_body(columns = y, rows = 3)) |>
  tab_footnote("On x", cells_body(columns = x, rows = 1)) |>
  tab_footnote("On a", cells_stub(rows = 1)) |>
  tab_footnote("On Sp", cells_column_spanners("Sp")) |>
  tab_footnote("On title", cells_title("title")) |>
  tab_footnote("On x", cells_body(columns = y, rows = 2)) |>
  tab_footnote("General")
write_doc(as_rtftables(g9), "one_stub_marks")
g10 <- gt(df9[, c("id", "x")]) |> opt_footnote_marks("letters") |>
  tab_footnote("First", cells_body(columns = x, rows = 2)) |>
  tab_footnote("Second", cells_column_labels(id))
write_doc(as_rtftables(g10), "letter_marks")

# 11. summary_rows() and grand_summary_rows(): printed where gt prints them,
# at the end of each group and of the table (rtfreporter#1160)
df11 <- data.frame(id = c("a", "b", "c"), x = c(1L, 2L, 3L), y = c(4L, 5L, 6L),
                   grp = c("G1", "G1", "G2"), stringsAsFactors = FALSE)
g11 <- gt(df11, rowname_col = "id", groupname_col = "grp") |>
  summary_rows(groups = everything(), fns = list(Total = ~sum(.)),
               fmt = ~ fmt_integer(.)) |>
  grand_summary_rows(fns = list(All = ~sum(.)), fmt = ~ fmt_integer(.))
write_doc(as_rtftables(g11), "summary_rows")

cat("wrote", out_dir, "\n")
