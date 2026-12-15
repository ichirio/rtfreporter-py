# The review samples' R side, for the port's differential test
# (tests/test_samples_vs_r.py).  Each is the R page's own code, so the Python
# docs that mirror it write the same bytes:
#
#   qs_dm     the README / home-page demographics table (ARD made with cards)
#             -- docs/index.md, Quickstart
#   ls_report "The whole report" of the Listings article
#             -- docs/listings.md, "The whole report"
#   l_sae     the Gallery's "Listing of severe adverse events", here from a
#             small invented data frame and `as_rtftables(listing = )` (the
#             Python port has no table_plan) -- docs/getting-started.md
#   fg_change the Figures article's first figure page, with the plot read
#             from tests/xcheck_golden/samples/fg_change.png (written by
#             matplotlib; ggplot2 and matplotlib never draw the same pixels)
#             -- docs/figures.md, "A plot object goes straight in"
#
# {DATETIME} is fixed with options(rtfreporter.render_time = ), and the
# program paths are the Python programs' (`t_dm.py`, not `t_dm.R`): the only
# changes made to the R pages' code.
#
# Usage (from the repo root, with the R release checked out beside it):
#   Rscript data-raw/xcheck/samples_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/samples/.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  # no devtools: the installed package (`R CMD INSTALL <pkg>` first)
  suppressMessages(library(rtfreporter))
}
suppressMessages(library(cards))

options(rtfreporter.render_time = as.POSIXct("2026-12-17 09:00:00", tz = "UTC"))
out_dir <- file.path(getwd(), "tests", "xcheck_golden", "samples")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)
out <- function(id) file.path(out_dir, paste0(id, ".rtf"))

# 1. qs_dm -- the README's code, as it stands
adsl <- ADSL
adsl$ARM <- factor(adsl$ARM, c("Placebo", "Xanomeline Low Dose", "Xanomeline High Dose"))
ard <- ard_stack(adsl, .by = ARM,
                 ard_summary(variables = AGE),
                 ard_tabulate(variables = SEX))
plan <- ard |>
  normalize_ard() |>
  table_plan(cols = "ARM", rows = c(group = "variable")) |>
  plan_cells(continuous  = c("Mean (SD)" = "{mean:.1f} ({sd:.2f})",
                             "Median"    = "{median:.1f}",
                             "Min, Max"  = "{min:.0f}, {max:.0f}"),
             categorical = "{n:.0f} ({p:.1f%}%)", notes = FALSE) |>
  plan_labels(c(AGE = "Age (years)", SEX = "Sex, n (%)")) |>
  plan_stub() |>
  plan_col_header(values = list(n = TRUE), rtf_col_header(c("", "{col}\n(N={n})")))
report <- rtf_document(
  program = "/studies/XYZ-001/programs/tfl/t_dm.py",
  tokens  = list(STUDY = "XYZ-001")) |>
  rtf_section(
    header = rtf_header(list(
      c(l = "Ichirio Pharma",                      r = "DRAFT"),
      c(l = "Protocol: {STUDY} (CDISC pilot data)", r = "Page {PAGE} of {TOTAL_PAGES}"),
      c(c = ""),
      c(c = "Table 14.1.1"),
      c(c = "Demographic Characteristics"),
      c(c = "<Safety Analysis Set>"))),
    footer = rtf_footer(list(
      c(l = "N = number of subjects in the analysis set; percentages are based on N."),
      c(l = "SD = standard deviation."),
      c(l = "{PROGRAM_FULL}    Generated on: {DATETIME}")))) |>
  rtf_tables(plan)
generate_rtfreport(report, out("qs_dm"), overwrite = TRUE)

# 2. ls_report -- the Listings article's data, spec and report
#    (vignettes/articles/listings.Rmd at 83c8ca9, rtfreporter#1191 / #1193)
adsl <- data.frame(
  USUBJID  = c("XYZ01-204-1015", "XYZ01-204-1023", "XYZ01-205-100028",
               "XYZ01-206-1034", "XYZ01-206-1045"),
  PRIMDIAG = c("NON-SMALL CELL LUNG CANCER", "NON-SMALL CELL LUNG CANCER",
               "SMALL CELL LUNG CANCER", "NON-SMALL CELL LUNG CANCER",
               "SMALL CELL LUNG CANCER"),
  TUMLOC   = c("UPPER LOBE", NA, "LOWER LOBE", "UPPER LOBE", NA),
  HISTTYP  = c("ADENOCARCINOMA", "SQUAMOUS CELL CARCINOMA",
               "SMALL CELL CARCINOMA", "ADENOCARCINOMA",
               "SMALL CELL CARCINOMA"),
  STAGEDX  = c("IIIA", "IV", "IIIB", "IV", "IV"),
  HISTGR   = c("GRADE 2", "GRADE 3", "NOT ASSESSED", "GRADE 1",
               "NOT ASSESSED"),
  PRIORRT  = c("Y", "N", "Y", "N", "Y"),
  BRESP1L  = c("PARTIAL RESPONSE", "PROGRESSIVE DISEASE", "COMPLETE RESPONSE",
               "STABLE DISEASE", "PARTIAL RESPONSE"),
  BRESPLL  = c("STABLE DISEASE", "PROGRESSIVE DISEASE", "PARTIAL RESPONSE",
               "PROGRESSIVE DISEASE", "PROGRESSIVE DISEASE"),
  ECOGBL   = c("0", "1", "1", "0", "2"),
  stringsAsFactors = FALSE
)
spec <- listing_spec(list(
  listing_col("USUBJID", width = 15, label = "Unique\nSubject ID"),
  listing_col(c("PRIMDIAG", "TUMLOC", "HISTTYP"), width = 22,
              label = "Primary Diagnosis/\nTumour Location/\nHistology"),
  listing_col("STAGEDX", label = "Stage at\nInitial\nDiagnosis"),
  listing_col(c("HISTGR", "PRIORRT"), width = 18,
              label = "Histologic Grade/\nPrior Radiation\nTherapy"),
  listing_col(c("BRESP1L", "BRESPLL"), width = 20,
              label = "Best Response to\nthe 1st Line/\nthe Last Line"),
  listing_col("ECOGBL", label = "ECOG\nPerformance\nat Baseline")
))
pages <- as_rtftables(adsl, listing = spec, max_rows = 30)
doc <- rtf_document(
  page = list(orientation = "landscape", paper_size = "A4",
              margin_top_in = 0.5, margin_bottom_in = 0.5,
              margin_left_in = 0.5, margin_right_in = 0.5),
  style = rtf_style(font_size_half_points = 16L)
) |>
  rtf_section(
    header = rtf_header(list(
      c("Listing 16.2.4.2"),
      c("Baseline Disease Characteristics and Prior Therapy"),
      c("<Safety Analysis Set>")
    )),
    footer = rtf_footer(list(
      c(l = "Best response: to the first and to the last line of prior systemic therapy."),
      c(l = "ECOG: Eastern Cooperative Oncology Group.")
    ))) |>
  rtf_tables(pages)
generate_rtfreport(doc, out("ls_report"), overwrite = TRUE)

# 3. l_sae -- the Gallery's severe AE listing, on invented records
sae <- data.frame(
  TRT01A   = c(rep("Placebo", 3), rep("Drug A", 5)),
  USUBJID  = c("XYZ-101-001", "XYZ-101-001", "XYZ-102-004",
               "XYZ-101-007", "XYZ-103-002", "XYZ-103-002", "XYZ-103-002",
               "XYZ-104-005"),
  AGE      = c(64L, 64L, 71L, 58L, 77L, 77L, 77L, 69L),
  SEX      = c("F", "F", "M", "M", "F", "F", "F", "M"),
  AEBODSYS = c("Cardiac disorders", "Nervous system disorders",
               "Gastrointestinal disorders", "Infections and infestations",
               "Cardiac disorders", "Vascular disorders",
               "General disorders and administration site conditions",
               "Respiratory, thoracic and mediastinal disorders"),
  AEDECOD  = c("Atrial fibrillation", "Syncope", "Vomiting", "Pneumonia",
               "Myocardial infarction", "Hypotension", "Fatigue", "Dyspnoea"),
  ASTDT    = c("2026-02-03", "2026-03-11", "2026-02-20", "2026-01-29",
               "2026-02-14", "2026-02-15", "2026-04-02", "2026-03-08"),
  AENDT    = c("2026-02-10", "2026-03-12", "Ongoing", "2026-02-12",
               "2026-02-28", "2026-02-16", "Ongoing", "2026-03-19"),
  AESER    = c("Y", "N", "N", "Y", "Y", "N", "N", "Y"),
  AEOUT    = c("RECOVERED/RESOLVED", "RECOVERED/RESOLVED",
               "NOT RECOVERED/NOT RESOLVED", "RECOVERED/RESOLVED",
               "RECOVERING/RESOLVING", "RECOVERED/RESOLVED",
               "NOT RECOVERED/NOT RESOLVED", "RECOVERED/RESOLVED"),
  stringsAsFactors = FALSE
)
sae_spec <- listing_spec(list(
  listing_col("TRT01A", width = 20, label = "Treatment", collapse_repeats = TRUE),
  listing_col("USUBJID", width = 12, label = "Subject", collapse_repeats = TRUE),
  listing_col(c("AGE", "SEX"), label = "Age/\nSex", layout = "flow"),
  listing_col(c("AEBODSYS", "AEDECOD"), width = 30,
              label = "System Organ Class/\nPreferred Term"),
  listing_col(c("ASTDT", "AENDT"), width = 11, label = "Start/\nEnd"),
  listing_col("AESER", label = "Serious"),
  listing_col("AEOUT", width = 16, label = "Outcome")))
doc <- rtf_document(
  program = "/studies/XYZ-001/programs/tfl/l_sae.py",
  tokens  = list(STUDY = "XYZ-001")) |>
  rtf_section(
    header = rtf_header(list(
      c(l = "Ichirio Pharma",          r = "DRAFT"),
      c(l = "Protocol: {STUDY}",       r = "Page {PAGE} of {TOTAL_PAGES}"),
      c(c = ""),
      c(c = "Listing 16.2.7.2"),
      c(c = "Severe Treatment-Emergent Adverse Events"),
      c(c = "<Safety Analysis Set>"))),
    footer = rtf_footer(list(
      c(l = "Severe treatment-emergent adverse events, by treatment and subject."),
      c(l = "Age in years at baseline. Ongoing = no end date recorded."),
      c(l = "{PROGRAM_FULL}    Generated on: {DATETIME}")))) |>
  rtf_tables(as_rtftables(sae, listing = sae_spec, max_rows = 30, border = "tfl"))
generate_rtfreport(doc, out("l_sae"), overwrite = TRUE)

# 4. fg_change -- the Figures article's first page, the plot as a PNG
doc <- rtf_document(
  program = "/studies/XYZ-001/programs/tfl/f_change.py",
  tokens  = list(STUDY = "XYZ-001")) |>
  rtf_section(
    header = rtf_header(list(
      c(l = "Ichirio Pharma",                      r = "DRAFT"),
      c(l = "Protocol: {STUDY}",                   r = "Page {PAGE} of {TOTAL_PAGES}"),
      c(c = ""),
      c(c = "Figure 14.2.1"),
      c(c = "Mean (SE) Change from Baseline in Symptom Score by Week"),
      c(c = "<Full Analysis Set>"))),
    footer = rtf_footer(list(
      c(l = "SE = standard error; the bars are the mean +/- 1 SE."),
      c(l = "{PROGRAM_FULL}    Generated on: {DATETIME}")))) |>
  rtf_figures(list(file.path(out_dir, "fg_change.png")))
generate_rtfreport(doc, out("fg_change"), overwrite = TRUE)
cat("wrote", out_dir, "\n")
