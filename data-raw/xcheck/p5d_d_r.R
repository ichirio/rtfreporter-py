# The R side of P5d batch d (the test-validation-*.R files): the values the
# ported tests (tests/test_r_validation_*.py) take from R where the R test does
# not spell them out.  Each part is a script in data-raw/xcheck/p5d_d/; this
# one runs them all, so a rerun on another R commit is one command.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/p5d_d_r.R [path/to/rtfreporter]
#     with a path: devtools::load_all() of that source tree (e.g. a checkout
#     of the commit); without: the installed rtfreporter (R_LIBS decides).
#
# Writes tests/xcheck_golden/p5d/d/<part>/.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else ""
if (nzchar(pkg) && requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}

parts <- sort(list.files(file.path("data-raw", "xcheck", "p5d_d"), pattern = "[.]R$",
                         full.names = TRUE))
for (f in parts) {
  message("p5d_d: ", f)
  sys.source(f, envir = new.env(parent = globalenv()))
}
