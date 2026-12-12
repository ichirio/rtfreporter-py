# R reference for the Python ARD builders (tests/test_ard_vs_r.py).
#
# Reads data-raw/ard_oracle/cases.json (small inline data sets), runs the
# cards reference for each case and writes tests/ard_golden/<case>.json with
# the cards and R versions.  For the summary operation the reference is
#   cards::ard_stack(data, cards::ard_summary(variables = ...),
#                    .by = <by>, .total_n = TRUE, .overall = FALSE)
# which also gives the header-N rows.
#
# Usage (repo root):
#   R_LIBS=<libs with cards 0.9.0> Rscript data-raw/ard_oracle/ard_oracle_r.R

suppressMessages({library(cards); library(jsonlite)})
cases <- fromJSON("data-raw/ard_oracle/cases.json", simplifyVector = FALSE)
out_dir <- file.path("tests", "ard_golden")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)

col <- function(v) {
  v <- lapply(v, function(e) if (is.null(e)) NA else e)
  unlist(v)
}
one <- function(x) if (is.null(x) || length(x) == 0L) NA else x[[1L]]

for (nm in names(cases)) {
  cs <- cases[[nm]]
  d <- as.data.frame(lapply(cs$data, col), stringsAsFactors = FALSE)
  if (!is.null(cs$levels)) {
    for (k in names(cs$levels)) d[[k]] <- factor(d[[k]], levels = unlist(cs$levels[[k]]))
  }
  res <- suppressMessages(ard_stack(
    d, ard_summary(variables = all_of(unlist(cs$variables))),
    .by = all_of(cs$by), .total_n = TRUE, .overall = FALSE))
  res <- as.data.frame(res)
  rows <- lapply(seq_len(nrow(res)), function(i) {
    list(group1 = one(res$group1[[i]]), group1_level = one(res$group1_level[[i]]),
         variable = res$variable[[i]], variable_level = one(res$variable_level[[i]]),
         context = res$context[[i]], stat_name = res$stat_name[[i]],
         stat_label = res$stat_label[[i]], stat = one(res$stat[[i]]),
         stat_class = class(res$stat[[i]])[1L])
  })
  doc <- list(case = nm, cards_version = as.character(packageVersion("cards")),
              r_version = R.version.string, rows = rows)
  write_json(doc, file.path(out_dir, paste0(nm, ".json")), auto_unbox = TRUE,
             digits = NA, na = "null", null = "null", pretty = TRUE)
  cat("wrote", nm, nrow(res), "rows\n")
}
