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

# 4. LB -- laboratory shift, one parameter per page, named at its top.
lb <- data.frame(
  PARAM    = rep(c("Alanine Aminotransferase (U/L)",
                   "Aspartate Aminotransferase (U/L)"), each = 3),
  Baseline = rep(c("Low", "Normal", "High"), 2),
  A_Low    = c("3", "1", "0",  "2", "0", "0"),
  A_Normal = c("2", "45", "2", "3", "47", "1"),
  A_High   = c("0", "3", "4",  "0", "2", "5"),
  B_Low    = c("2", "2", "0",  "4", "1", "0"),
  B_Normal = c("1", "44", "3", "0", "43", "2"),
  B_High   = c("0", "2", "4",  "0", "3", "5"),
  stringsAsFactors = FALSE
)
big_n <- c(A = 60L, B = 58L)
lb_pages <- as_rtftables(lb, page_by = "PARAM", drop_cols = "PARAM",
                         border = "tfl") |>
  set_col_header(
    list(col_cell(c("A_Low", "A_High"), sprintf("Drug A\nN=%d", big_n[["A"]])),
         col_cell(c("B_Low", "B_High"), sprintf("Drug B\nN=%d", big_n[["B"]]))),
    c("Baseline", rep(c("Low", "Normal", "High"), 2)))
lb_doc <- rtf_document(page = rtf_page(orientation = "landscape")) |>
  rtf_section(header = rtf_header(rows = list(c(l = "Parameter: {PARAM}")))) |>
  rtf_tables(lb_pages,
    titles = list(c("Table 14.3.4.1",
                    "Shift from Baseline to Worst Post-baseline Category",
                    "<Safety Analysis Set>"))) |>
  rtf_footnotes("Low / Normal / High: the site's reference range categories.",
                border = rtf_border(top = TRUE))
generate_rtfreport(lb_doc, out("lb"), overwrite = TRUE)
cat("wrote", out_dir, "\n")
