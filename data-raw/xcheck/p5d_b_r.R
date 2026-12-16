# The R side of P5d batch b of the parity plan: the R test files
# test-tm-gaps-g4.R, test-tm-gaps-g5.R, test-coverage-edges.R,
# test-coverage-fillins.R and test-coverage-pre-cran.R, ported to
# tests/test_r_tm_gaps_g4*.py, test_r_tm_gaps_g5.py, test_r_coverage_edges.py
# and test_r_coverage_fillins_pre_cran.py.  What R computes for those tests
# (documents, values, messages) is written here by R.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/p5d_b_r.R <R library dir | rtfreporter source dir> [part ...]
#
# A library dir holding an installed rtfreporter is loaded with library();
# a source checkout with devtools::load_all().  The parts are the files in
# data-raw/xcheck/p5d_b/ (all of them when none is named).
# Writes tests/xcheck_golden/p5d/b/<part>/.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
parts <- args[-1]
if (dir.exists(file.path(pkg, "rtfreporter"))) {
  suppressMessages(library(rtfreporter, lib.loc = pkg))
} else if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}
`%||%` <- function(a, b) if (is.null(a)) b else a
# R-internal helpers some blocks need, as the R tests reach them
rr_internal <- function(name) get(name, envir = asNamespace("rtfreporter"))

root <- file.path(getwd(), "tests", "xcheck_golden", "p5d", "b")
dir_of <- function(name) {
  d <- file.path(root, name)
  dir.create(d, showWarnings = FALSE, recursive = TRUE)
  d
}
# a document (or a table / page list, put on a default document) as RTF
put <- function(name, id, doc) {
  if (!inherits(doc, "rtf_document")) doc <- rtf_tables(rtf_document(), doc)
  f <- file.path(dir_of(name), paste0(id, ".rtf"))
  suppressMessages(generate_rtfreport(doc, f, overwrite = TRUE))
  invisible(f)
}
put_json <- function(name, id, x) {
  writeLines(jsonlite::toJSON(x, auto_unbox = TRUE, pretty = TRUE, null = "null",
                              na = "null", digits = NA),
             file.path(dir_of(name), paste0(id, ".json")), useBytes = TRUE)
}
put_text <- function(name, id, lines) {
  writeLines(enc2utf8(lines), file.path(dir_of(name), paste0(id, ".txt")), useBytes = TRUE)
}
# the message of an error (NULL when there is none)
err_msg <- function(expr) tryCatch({ force(expr); NULL },
                                   error = function(e) conditionMessage(e))
# the printed lines of x
printed <- function(x) utils::capture.output(print(x))
# each page's body as a list of rows (character, NA as "")
page_rows <- function(p) lapply(p, function(t) {
  d <- t$data
  lapply(seq_len(nrow(d)), function(i) vapply(d[i, , drop = FALSE], function(v) {
    v <- as.character(v); if (is.na(v)) "" else v }, ""))
})

here <- file.path(getwd(), "data-raw", "xcheck", "p5d_b")
files <- sort(list.files(here, pattern = "[.]R$", full.names = TRUE))
if (length(parts)) files <- files[sub("[.]R$", "", basename(files)) %in% parts]
for (f in files) {
  message("p5d_b: ", basename(f))
  sys.source(f, envir = new.env(parent = globalenv()))
}
