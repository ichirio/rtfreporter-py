# The four recipes of ?`rtfreporter-recipes` (DM, AE, PK, LB) rendered with the
# R package, for the port's differential test (tests/test_recipes_vs_r.py);
# docs/recipes.md shows the same four programs in Python.  The data and the
# calls are the R help page's, written with `stub = stub_spec()`.
#
# Usage (from the repo root, with the R release checked out beside it):
#   Rscript data-raw/xcheck/recipes_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/recipes/.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  # no devtools: the installed package (`R CMD INSTALL <pkg>` first)
  suppressMessages(library(rtfreporter))
}

out_dir <- file.path(getwd(), "tests", "xcheck_golden", "recipes")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)
out <- function(id) file.path(out_dir, paste0(id, ".rtf"))

# 1. DM -- demographics.  Flat table, grouped by characteristic.
dm <- data.frame(
  Characteristic = c("Age (years)", "Age (years)", "Age (years)", "Sex", "Sex"),
  Statistic      = c("n", "Mean (SD)", "Median", "Male, n (%)", "Female, n (%)"),
  `Drug A`       = c("60", "54.2 (11.3)", "55.0", "31 (51.7%)", "29 (48.3%)"),
  `Drug B`       = c("58", "56.8 (10.1)", "57.5", "27 (46.6%)", "31 (53.4%)"),
  check.names = FALSE, stringsAsFactors = FALSE
)
dm_doc <- rtf_document(page = rtf_page(orientation = "landscape")) |>
  rtf_tables(
    as_rtftables(dm, group_col = "Characteristic", split = "group_safe",
                 max_rows = 20, border = "tfl"),
    titles = list(c("Table 14.1.1", "Demographic and Baseline Characteristics",
                    "<Safety Analysis Set>"))
  )
generate_rtfreport(dm_doc, out("dm"), overwrite = TRUE)

# 2. AE -- adverse events.  SOC / PT hierarchy folded into one stub column,
# n (%) aligned, N in the headers, the footnote's top border under the table.
ae <- data.frame(
  SOC = c(rep("Cardiac disorders", 2), rep("Gastrointestinal disorders", 3)),
  PT  = c("Atrial fibrillation", "Bradycardia", "Nausea", "Vomiting", "Diarrhoea"),
  `Drug A` = c("3 (5.0%)", "1 (1.7%)", "8 (13.3%)", "4 (6.7%)", "2 (3.3%)"),
  `Drug B` = c("2 (3.4%)", "0", "6 (10.3%)", "3 (5.2%)", "5 (8.6%)"),
  check.names = FALSE, stringsAsFactors = FALSE
)
big_n <- c(`Drug A` = 60L, `Drug B` = 58L)     # treated subjects per arm
ae_hdr <- sprintf("%s\nN=%d\nn (%%)", names(big_n), big_n)
names(ae_hdr) <- names(big_n)                  # a named patch: these columns
ae_pages <- as_rtftables(ae, stub = stub_spec(c("SOC", "PT")), group_by = "indent",
                         blank_rows = "between_groups", split = "group_safe",
                         max_rows = 20, cell_format = "count_paren_bare",
                         border = "tfl") |>
  set_col_header(ae_hdr)
ae_doc <- rtf_document(page = rtf_page(orientation = "landscape")) |>
  rtf_tables(ae_pages,
    titles = list(c("Table 14.3.1",
                    "Adverse Events by System Organ Class and Preferred Term",
                    "<Safety Analysis Set>"))) |>
  rtf_footnotes("Percentages use the number of treated subjects (N).",
                border = rtf_border(top = TRUE))
generate_rtfreport(ae_doc, out("ae"), overwrite = TRUE)

# 3. PK -- concentrations.  Decimal alignment and a table wider than a page.
pk <- data.frame(
  Time      = c(rep("1 h", 3), rep("2 h", 3)),
  Statistic = rep(c("n", "Mean", "SD"), 2),
  `Day 1`   = c("24", "1104.5", "233.41"),
  `Day 7`   = c("24", "88.012", "19.223"),
  `Day 14`  = c("24", "9.0125", "2.1044"),
  `Day 28`  = c("24", "1234.5", "301.22"),
  check.names = FALSE, stringsAsFactors = FALSE
)
pk_pages <- as_rtftables(pk, stub = stub_spec(c("Time", "Statistic")),
                         group_by = "indent", blank_rows = "between_groups",
                         column_widths_twips = c(2000L, rep(1800L, 4)),
                         border = "tfl")
pk_pages <- pk_pages |>
  set_decimal_split(cols = 2:5) |>
  paginate_cols(at = 4L, keep = 1L)
pk_doc <- rtf_document(page = rtf_page(orientation = "landscape"))
for (p in pk_pages) pk_doc <- rtf_tables(pk_doc, p)
generate_rtfreport(pk_doc, out("pk"), overwrite = TRUE)

# 4. LB -- laboratory shift, n (%), one parameter per page, named at its top
#    (R/recipes.R at eed2432, rtfreporter#1192).
lb_counts <- list(
  "Alanine Aminotransferase (U/L)" = list(
    A = c(3, 2, 0,   1, 43, 3,   0, 2, 4),     # 58 of N=60
    B = c(2, 1, 0,   2, 42, 2,   0, 3, 4)),    # 56 of N=58
  "Aspartate Aminotransferase (U/L)" = list(
    A = c(2, 3, 0,   0, 47, 2,   0, 1, 5),     # 60 of N=60
    B = c(4, 0, 0,   1, 42, 3,   0, 2, 5)))    # 57 of N=58
big_n <- c(A = 60L, B = 58L)
shift_cells <- function(x) {
  m <- matrix(x, 3, byrow = TRUE)
  m <- cbind(m, rowSums(m))
  m <- rbind(m, colSums(m))
  ifelse(m == 0, "0", sprintf("%d (%.1f%%)", m, 100 * m / m[4, 4]))
}
cats <- c("Low", "Normal", "High", "Total")
lb <- do.call(rbind, lapply(names(lb_counts), function(p) {
  cells <- cbind(shift_cells(lb_counts[[p]]$A), shift_cells(lb_counts[[p]]$B))
  colnames(cells) <- paste0(rep(c("A_", "B_"), each = 4), cats)
  data.frame(PARAM = p, Baseline = cats, cells, stringsAsFactors = FALSE)
}))
lb_pages <- as_rtftables(lb, page_by = "PARAM", drop_cols = "PARAM",
                         cell_format = c(list(NULL, NULL),
                                         rep(list("count_paren_bare"), 8)),
                         border = "tfl") |>
  set_col_header(
    list(col_cell(c("A_Low", "A_Total"), sprintf("Drug A\nN=%d", big_n[["A"]])),
         col_cell(c("B_Low", "B_Total"), sprintf("Drug B\nN=%d", big_n[["B"]]))),
    list(col_cell(c("A_Low", "A_High"), "Worst Post-baseline"),
         col_cell(c("B_Low", "B_High"), "Worst Post-baseline")),
    c("Baseline", cats, cats))
lb_doc <- rtf_document(page = rtf_page(orientation = "landscape")) |>
  rtf_section(header = rtf_header(rows = list(c(l = "Parameter: {PARAM}")))) |>
  rtf_tables(lb_pages,
    titles = list(c("Table 14.3.4.1",
                    "Shift from Baseline to Worst Post-baseline Category",
                    "<Safety Analysis Set>"))) |>
  rtf_footnotes(c(
    "Low / Normal / High: the site's reference range categories.",
    paste("Percentages use the subjects in the arm with a baseline and at",
          "least one post-baseline value (the Total row's Total).")),
    border = rtf_border(top = TRUE))
generate_rtfreport(lb_doc, out("lb"), overwrite = TRUE)
cat("wrote", out_dir, "\n")
