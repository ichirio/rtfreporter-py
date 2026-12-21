# P5d batch d, part "doc": the R goldens of tests/test_r_validation_scenarios.py.
# Run from the repo root with rtfreporter loaded:
#   Rscript data-raw/xcheck/p5d_d/doc.R
# Writes tests/xcheck_golden/p5d/d/doc/{dot.png,figure.rtf}.
#
# figure.rtf is R's validation scenario FT-IX023 (tests/testthat/
# helper-validation-scenarios.R .val_figure_doc()): a figure page from a PNG
# file, the 1x1 PNG R's fixtures/validation/dot.png holds, written by hand.
library(rtfreporter)

out <- file.path("tests", "xcheck_golden", "p5d", "d", "doc")
dir.create(out, recursive = TRUE, showWarnings = FALSE)
hex <- paste0("89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de",
              "0000000c49444154089963f8ffffff3f0005fe02fedccc59e70000000049454e44ae426082")
png <- file.path(out, "dot.png")
writeBin(as.raw(strtoi(substring(hex, seq(1, nchar(hex), 2), seq(2, nchar(hex), 2)), 16L)), png)

doc <- rtf_document() |>
  rtf_section(page = 1, secinfo = list(
    header = rtf_header(rows = list(c(l = "STUDY-01", r = "Page {PAGE}"))),
    footer = rtf_footer(rows = list(c(l = "Listing 16.2.1 / Table 14.1.1"))))) |>
  rtf_figures(list(rtfplot(png, width_twips = 4320L, height_twips = 2880L)),
              titles = c("Figure 14.2.1", "A dot"),
              footnotes = "Source: fixtures/validation/dot.png")
f <- tempfile(fileext = ".rtf")
suppressMessages(generate_rtfreport(doc, f, overwrite = TRUE))
writeLines(readLines(f, warn = FALSE), file.path(out, "figure.rtf"), useBytes = TRUE)
