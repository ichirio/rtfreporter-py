# The R side of tests/test_final_choices_vs_r.py: the five choices that were
# provisional (style_body(rows = function), read_meta "labels", combine_sections()
# with named and unnamed groups, an .xlsx spec, gt_group pages), written by R.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/final_choices_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/final_choices/.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}
out_dir <- file.path(getwd(), "tests", "xcheck_golden", "final_choices")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)
put <- function(doc, id) {
  f <- file.path(out_dir, paste0(id, ".rtf"))
  suppressMessages(generate_rtfreport(doc, f, overwrite = TRUE))
  f
}

dm <- data.frame(Statistic = c("n", "Mean", "SD", "Median"),
                 Value = c("60", "54.2", "11.3", "55.0"), stringsAsFactors = FALSE)

# 1. style_body(rows = function(data)): one call with the whole frame
put(rtf_document() |>
      rtf_tables(style_body(rtftable(dm), rows = function(d) d$Statistic == "Mean",
                            bold = TRUE)),
    "style_body_frame_fn")
# ... a function that needs the whole frame: the row of the largest value
put(rtf_document() |>
      rtf_tables(style_body(rtftable(dm), rows = function(d) {
        v <- suppressWarnings(as.numeric(d$Value)); !is.na(v) & v == max(v, na.rm = TRUE)
      }, italic = TRUE)),
    "style_body_frame_max")

# 2. read_meta "labels": a column's label attribute heads it
lb <- data.frame(AGE = c("54", "61"), SEX = c("F", "M"), stringsAsFactors = FALSE)
attr(lb$AGE, "label") <- "Age (years)"
put(rtf_document() |> rtf_tables(as_rtftables(lb)), "labels_read")
put(rtf_document() |> rtf_tables(as_rtftables(lb, read_meta = FALSE)), "labels_off")

# 3. combine_sections(a, "B" = b, c): named and unnamed groups in R's order
a  <- as_rtftables(dm)
b  <- as_rtftables(dm, split = "rows", split_rows = 2L)
cc <- as_rtftables(dm)
hdr <- rtf_header(rows = list(c(l = "Study XYZ-001 (fictional)")))
secdoc <- function(pages) {
  rtf_document() |> rtf_section(secinfo = list(header = hdr)) |>
    rtf_tables(pages, auto_section = TRUE)
}
put(secdoc(combine_sections(a, "Adverse Events" = b, cc)), "combine_mixed")
put(secdoc(combine_sections(Demographics = a, Labs = b)), "combine_named")
# ... with a running footer, which every auto section keeps
put(rtf_document() |>
      rtf_section(secinfo = list(header = hdr, footer = rtf_footer(c(l = "Program: t.R")))) |>
      rtf_tables(combine_sections(a, "Adverse Events" = b, cc), auto_section = TRUE),
    "combine_mixed_footer")

# 6. an .xlsx spec: assemble_folder() writes it, assemble_rtf(toc = ) reads it
sd <- file.path(out_dir, "spec_inputs")
dir.create(sd, showWarnings = FALSE)
mk <- function(f, num, title) {
  doc <- rtf_document() |>
    rtf_section(secinfo = list(header = rtf_header(rows = list(c(c = paste("Table", num)))))) |>
    rtf_tables(rtftable(dm), titles = list(c(paste("Table", num), title)))
  generate_rtfreport(doc, file.path(sd, f), overwrite = TRUE)
}
mk("t1.rtf", "14.1.1", "Demographics")
mk("t2.rtf", "14.2.1", "Vital Signs")
# (from inside the folder, so the sheet holds relative paths, not this machine's)
old_wd <- setwd(sd)
spec <- assemble_folder(".", spec_file = file.path("..", "spec.xlsx"))
utils::write.csv(spec, file.path("..", "spec_r.csv"), row.names = FALSE)
setwd(old_wd)

# 9. a gt_group (Python: a list of great_tables GT objects) is one table's pages
if (requireNamespace("gt", quietly = TRUE)) {
  g1 <- gt::tab_header(gt::gt(dm), title = "Table 1")
  g2 <- gt::tab_header(gt::gt(dm), title = "Table 2")
  put(rtf_document() |> rtf_tables(gt::gt_group(g1, g2)), "gt_group_pages")
}
cat("wrote", out_dir, "\n")
