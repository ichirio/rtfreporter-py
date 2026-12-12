# Record what the R package's fmt_count_pct() returns, for the Python port's
# differential test (tests/test_count_pct_vs_r.py): the rounding and the
# width branches.
#
# Usage (from the repo root, with the R release checked out beside it):
#   Rscript data-raw/xcheck/count_pct_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/count_pct.json.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}

# percents on both sides of every rounding edge and width boundary
pct <- c(0, 0.04, 0.05, 0.95, 5, 6.25, 6.35, 9.95, 9.96, 10, 12.25, 50, 99.94,
         99.95, 99.96, 100, 100.5, 150, 1/16 * 100, 33.333, NA, Inf, NaN)
n   <- length(pct)
cnt <- c(1, 0, 5, 14, 30, 100, 7, 2, 1, 3, 9, 14, 30, 30, 30, 8, 8, 8, 4, 6,
         NA, 12, 0)
stopifnot(length(cnt) == n)

cases <- list()
for (rounding in c("r", "sas")) {
  for (pct_sign in c(FALSE, TRUE)) {
    cases[[length(cases) + 1L]] <- list(
      args = list(pct_unit = "percent", pct_sign = pct_sign,
                  rounding = rounding, na = "-"),
      out = as.list(fmt_count_pct(cnt, pct, pct_unit = "percent",
                                  pct_sign = pct_sign, rounding = rounding,
                                  na = "-")))
  }
}
ok <- !is.na(pct) & pct <= 100
fr <- pct[ok] / 100
cf <- cnt[ok]
cases[[length(cases) + 1L]] <- list(
  args = list(pct_unit = "fraction", nbsp = " "),
  out = as.list(fmt_count_pct(cf, fr, nbsp = " ")))

num <- function(v) lapply(v, function(z) if (is.na(z) && !is.nan(z)) NULL else
  if (is.nan(z)) "NaN" else if (is.infinite(z)) (if (z > 0) "Inf" else "-Inf") else z)
out <- list(count = num(cnt), pct = num(pct), cases = cases,
            n_fraction = length(cf))
path <- file.path(getwd(), "tests", "xcheck_golden", "count_pct.json")
jsonlite::write_json(out, path, auto_unbox = TRUE, digits = NA, null = "null",
                     na = "null", pretty = TRUE)
cat("wrote", path, "\n")
