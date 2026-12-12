# R reference for the Python ARD builders (tests/test_ard_vs_r.py).
#
# Reads data-raw/ard_oracle/cases.json (small inline data sets), runs the
# cards reference for each case and writes tests/ard_golden/<case>.json with
# the cards and R versions.  For the summary operation the reference is
#   cards::ard_stack(data, cards::ard_summary(variables = ...),
#                    .by = <by>, .total_n = TRUE, .overall = FALSE)
# which also gives the header-N rows.  The count operation uses
# cards::ard_tabulate() (cards::ard_tabulate_value() when `values` is given)
# in an ard_stack() call of its own, in the order of `operations`.  ard_stack()
# removes the rows with a missing `by` value before it counts, so a level that
# occurs only in such rows is not a level.
#
# A case with `ard_denominator` takes its header-N rows (the `by` variable's n / N / p
# and ..ard_total_n..) from the population frame, ard_stack(adsl, .by =, .total_n = TRUE),
# and its counts use that frame as the denominator, as ard(..., denominator=ADSL).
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
  # `operations` (new cases) is an ordered list of summary / count calls; the
  # older cases give `variables` and mean one summary call.
  ops <- cs$operations
  if (is.null(ops)) ops <- list(list(type = "summary", variables = cs$variables))
  calls <- lapply(ops, function(op) {
    v <- call("all_of", unlist(op$variables))
    if (op$type == "summary") return(call("ard_summary", variables = v))
    if (length(op$values) > 0L) {
      return(call("ard_tabulate_value", variables = v,
                  value = lapply(op$values, function(e) e[[1L]])))
    }
    den <- if (is.null(op$denominator)) "column" else op$denominator
    # `ard_denominator`: Count inherits the population given to ard()
    if (isTRUE(cs$ard_denominator) && is.null(op$denominator)) den <- "frame"
    if (den == "frame") den <- as.data.frame(lapply(cs$denominator_frame, col))
    call("ard_tabulate", variables = v, denominator = den)
  })
  # one ard_stack() call per operation, so the rows keep the order of
  # `operations` (a single ard_stack() call interleaves the operations within
  # each group); the header-N rows (the `by` variable and the total) come once, after the body.
  parts <- lapply(calls, function(cl) {
    as.data.frame(suppressMessages(eval(as.call(c(
      list(quote(ard_stack), quote(d)), list(cl),
      list(.by = call("all_of", cs$by), .total_n = TRUE, .overall = FALSE))))))
  })
  is_header <- function(x) x$variable %in% c(cs$by, "..ard_total_n..")
  body <- do.call(rbind, lapply(parts, function(x) x[!is_header(x), , drop = FALSE]))
  hdr <- parts[[1L]][is_header(parts[[1L]]), , drop = FALSE]
  if (isTRUE(cs$ard_denominator)) {
    # the header N (BIGN) comes from the population (ADSL), one row per subject
    pop <- as.data.frame(lapply(cs$denominator_frame, col), stringsAsFactors = FALSE)
    pop[[cs$by]] <- factor(pop[[cs$by]], levels = unlist(cs$levels[[cs$by]]))
    ph <- as.data.frame(suppressMessages(ard_stack(
      pop, ard_tabulate(variables = all_of(cs$subject)),
      .by = all_of(cs$by), .total_n = TRUE, .overall = FALSE)))
    hdr <- ph[is_header(ph), , drop = FALSE]
  }
  res <- rbind(body, hdr)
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
