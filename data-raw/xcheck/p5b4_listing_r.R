# The R side of P5b batch 4 of the parity plan: the listing files
# (listing-col-features, listing-fit) that Python covered only thinly, ported to
# tests/test_r_*.py.  The documents those tests build are written here by R,
# so the Python tests compare their output byte for byte; values R computes
# are written as JSON.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/p5b4_listing_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/p5/<test file>/.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}
`%||%` <- function(a, b) if (is.null(a)) b else a

root <- file.path(getwd(), "tests", "xcheck_golden", "p5")
dir_of <- function(name) {
  d <- file.path(root, name)
  dir.create(d, showWarnings = FALSE, recursive = TRUE)
  d
}
put <- function(name, id, doc) {
  if (!inherits(doc, "rtf_document")) doc <- rtf_tables(rtf_document(), doc)
  f <- file.path(dir_of(name), paste0(id, ".rtf"))
  suppressMessages(generate_rtfreport(doc, f, overwrite = TRUE))
  invisible(f)
}
put_json <- function(name, id, x) {
  writeLines(jsonlite::toJSON(x, auto_unbox = TRUE, pretty = TRUE, null = "null",
                              digits = NA),
             file.path(dir_of(name), paste0(id, ".json")), useBytes = TRUE)
}
# each page's body as a list of rows (character), for a page list
page_rows <- function(p) lapply(p, function(t) {
  d <- t$data
  lapply(seq_len(nrow(d)), function(i) vapply(d[i, , drop = FALSE], function(v) {
    v <- as.character(v); if (is.na(v)) "" else v }, ""))
})

# a page list's pages, each column as a vector ("" for NA)
cols_of <- function(p) lapply(p, function(t) {
  d <- as.data.frame(t$data, stringsAsFactors = FALSE)
  lapply(d, function(v) { v <- as.character(v); v[is.na(v)] <- ""; v })
})

# ---- listing-col-features ----------------------------------------------------
local({
  nm <- "listing_col_features"
  adsl <- function() {
    d <- data.frame(
      USUBJID = c("01-701-1015", "01-701-1015", "01-701-1023"),
      AGE = c("40", "40", "63"), SEX = c("F", "F", "M"),
      AEDECOD = c("HYPERGLYCAEMIA", "UPPER RESPIRATORY TRACT INFECTION", "SKIN ULCER"),
      VISIT = c("SCREENING", "WEEK 4", "SCREENING"), stringsAsFactors = FALSE)
    attr(d$USUBJID, "label") <- "Unique Subject Identifier"
    attr(d$AGE, "label") <- "Age"
    attr(d$SEX, "label") <- "Sex"
    attr(d$AEDECOD, "label") <- "Preferred Term"
    d
  }
  lab1 <- function(spec, data = adsl(), j = 1L)
    attr(build_listing(data, spec), "rtf_listing", exact = TRUE)$cols[[j]]$label
  out <- list()
  out$usubjid_w8 <- lab1(listing_spec(list(listing_col("USUBJID", width = 8))))
  spec <- listing_spec(list(listing_col("USUBJID", width = 12, collapse_repeats = TRUE),
                            listing_col("AEDECOD", width = 16)))
  b <- build_listing(adsl(), spec)
  out$carried <- list(USUBJID = b$USUBJID, AEDECOD = b$AEDECOD, rec = b$.rtf_record)
  out$carried_pages <- cols_of(as_rtftables(adsl(), listing = spec))
  wk <- data.frame(TRT = c("Placebo", "Xanomeline High Dose", "Xanomeline High Dose"),
                   SUBJ = c("S-1", "S-2", "S-3"), TERM = c("A", "B", "C"),
                   stringsAsFactors = FALSE)
  wspec <- function(trt_width = 12, blank_row = TRUE)
    listing_spec(list(listing_col("TRT", width = trt_width, collapse_repeats = TRUE),
                      listing_col("SUBJ", width = 8, collapse_repeats = TRUE),
                      listing_col("TERM", width = 8)), blank_row = blank_row)
  out$no_wrap <- cols_of(as_rtftables(wk, listing = wspec(22)))
  wk2 <- wk; wk2$SUBJ[3L] <- "S-2"
  out$no_blank <- cols_of(as_rtftables(wk2, listing = wspec(22, FALSE)))
  d9 <- data.frame(TRT = "Xanomeline High Dose", SUBJ = "S-9",
                   TERM = "a long term that wraps over several lines", stringsAsFactors = FALSE)
  out$continued <- cols_of(as_rtftables(d9, listing = wspec(), max_rows = 3, split = "rows",
                                        split_rows = 3L))
  d41 <- data.frame(SOC = rep("Infections and disorders", 4),
                    TERM = c("a b c d e f g h", "a b c d e f g h", "a b c d", "a"),
                    SUBJ = paste0("S", 1:4), stringsAsFactors = FALSE)
  s41 <- listing_spec(list(listing_col("SOC", width = 12, collapse_repeats = TRUE),
                           listing_col("TERM", width = 4), listing_col("SUBJ", width = 4)))
  out$first_rows <- cols_of(as_rtftables(d41, listing = s41, max_rows = 40, first_rows = 7))
  out$own_collapse <- cols_of(as_rtftables(adsl(), listing = spec,
                                           collapse_repeats = "AEDECOD"))
  out$immuno <- lab1(listing_spec(list(listing_col("AEDECOD", width = 8,
                                                   label = "Immunohistochemistry"))))
  out$wrap_immuno <- listing_wrap("Immunohistochemistry", 8)
  put(nm, "derived_header", as_rtftables(adsl(), listing = listing_spec(list(
    listing_col("AEDECOD", width = 20), listing_col("VISIT", width = 12)))))
  put_json(nm, "values", out)
})

# ---- listing-fit ----------------------------------------------------------------
local({
  nm <- "listing_fit"
  fit_adsl <- function() {
    d <- data.frame(
      USUBJID = sprintf("PILOT-20%d-10%02d", rep(4:6, each = 4), 1:12),
      DCDECOD = rep(c("COMPLETED", "DISCONTINUED", "ONGOING"), 4),
      AELOC = rep(c("UPPER", NA, "LOWER", NA), 3),
      AEDECOD = rep(c("HYPERGLYCAEMIA", "UPPER RESPIRATORY TRACT INFECTION"), 6),
      AETOXGR = rep(c("3", "4", "3", "2"), 3), stringsAsFactors = FALSE)
    attr(d$USUBJID, "label") <- "Unique Subject ID"
    attr(d$AETOXGR, "label") <- "Grade at Initial Diagnosis"
    d
  }
  plain <- function(...) listing_spec(list(listing_col("USUBJID"),
                                           listing_col(c("DCDECOD", "AELOC", "AEDECOD")),
                                           listing_col("AETOXGR")), ...)
  unl <- function() data.frame(
    USUBJID = c("01-701-1015", "01-701-1023"), DCDECOD = c("COMPLETED", "ONGOING"),
    AELOC = c("UPPER", NA), AEDECOD = c("HYPERGLYCAEMIA", "UPPER RESPIRATORY TRACT INFECTION"),
    stringsAsFactors = FALSE)
  labs <- c(USUBJID = "Unique Subject ID", DCDECOD = "Disposition",
            AELOC = "Location of the Event", AEDECOD = "Preferred Term")
  one <- function(f) {
    a <- attr(f, "rtf_listing_fit", exact = TRUE)
    list(width = vapply(f$cols, function(cl) as.integer(cl$width), 1L),
         rel_width = vapply(f$cols, function(cl) as.numeric(cl$rel_width), 1),
         label = vapply(f$cols, function(cl) cl$label %||% NA_character_, ""),
         total_width = a$total_width, demand = as.list(a$demand))
  }
  out <- list()
  out$w60 <- one(fit_listing_widths(fit_adsl(), plain(), total_width = 60))
  out$w60_nospacer <- one(fit_listing_widths(fit_adsl(), plain(spacer = FALSE), total_width = 60))
  out$w120 <- one(fit_listing_widths(fit_adsl(), plain(), total_width = 120))
  pg <- function(...) one(fit_listing_widths(fit_adsl(), plain(), page = rtf_page(...),
                                             font_size_half_points = 16L))
  out$a4_land <- pg(paper_size = "A4", orientation = "landscape",
                    margin_left_in = 0.5, margin_right_in = 0.5)
  out$a4_port <- pg(paper_size = "A4", orientation = "portrait",
                    margin_left_in = 0.5, margin_right_in = 0.5)
  out$a4_wide_margins <- pg(paper_size = "A4", orientation = "landscape",
                            margin_left_in = 2, margin_right_in = 2)
  out$font12 <- one(fit_listing_widths(fit_adsl(), plain(), page = rtf_page(paper_size = "A4"),
                                       font_size_half_points = 12L))
  out$font24 <- one(fit_listing_widths(fit_adsl(), plain(), page = rtf_page(paper_size = "A4"),
                                       font_size_half_points = 24L))
  dl <- fit_adsl(); dl$AETOXGR[1L] <- paste(rep("X", 200), collapse = "")
  out$long_q <- one(fit_listing_widths(dl, plain(), total_width = 120))
  out$long_max <- one(fit_listing_widths(dl, plain(), total_width = 120, probs = 1))
  out$min8 <- one(fit_listing_widths(fit_adsl(), plain(), total_width = 30, min_width = 8))
  out$fixed20 <- one(fit_listing_widths(fit_adsl(), listing_spec(list(
    listing_col("USUBJID", width = 20), listing_col(c("DCDECOD", "AELOC", "AEDECOD")),
    listing_col("AETOXGR"))), total_width = 60))
  out$w90 <- one(fit_listing_widths(fit_adsl(), plain(), total_width = 90))
  out$joined <- one(fit_listing_widths(unl(), listing_spec(list(
    listing_col(c("DCDECOD", "AELOC", "AEDECOD"), width = 22))), total_width = 22, labels = labs))
  out$joined_built <- attr(build_listing(unl(), fit_listing_widths(unl(), listing_spec(list(
    listing_col(c("DCDECOD", "AELOC", "AEDECOD"), width = 22))), total_width = 22,
    labels = labs)), "rtf_listing", exact = TRUE)$cols[[1L]]$label
  out$loc_floor <- one(fit_listing_widths(unl(), listing_spec(list(listing_col("AELOC"),
    listing_col("USUBJID")), spacer = FALSE), total_width = 30, labels = labs))
  d3 <- unl(); d3$AETOXGR <- c("3", "4")
  out$diagnosis <- one(fit_listing_widths(d3, listing_spec(list(listing_col("USUBJID"),
    listing_col(c("DCDECOD", "AELOC", "AEDECOD")), listing_col("AETOXGR"))),
    total_width = 60, labels = c(labs, AETOXGR = "Grade at Initial Diagnosis")))
  out$w45 <- one(fit_listing_widths(unl(), listing_spec(list(listing_col("USUBJID"),
    listing_col("AEDECOD"), listing_col("AELOC"))), total_width = 45, labels = labs))
  out$w40 <- one(fit_listing_widths(unl(), listing_spec(list(listing_col("USUBJID"),
    listing_col("AEDECOD"))), total_width = 40, labels = labs))
  out$w50 <- one(fit_listing_widths(unl(), listing_spec(list(listing_col("USUBJID"),
    listing_col(c("DCDECOD", "AELOC", "AEDECOD")))), total_width = 50, labels = labs))
  lh <- data.frame(SHORT = c("12.5", "36.2"), OTHER = c("aaaa", "bbbb"), stringsAsFactors = FALSE)
  llabs <- c(SHORT = "Time since Initial Diagnosis to Date of First Dose of Study Drug (months)",
             OTHER = "Other")
  hl <- function(h) fit_listing_widths(lh, listing_spec(list(listing_col("SHORT"),
    listing_col("OTHER")), spacer = FALSE), total_width = 60, labels = llabs, header_lines = h)
  out$hl <- lapply(list(Inf, 6, 4, 3), function(h) one(hl(h)))
  out$hl_built <- lapply(list(Inf, 4), function(h) attr(build_listing(lh, hl(h)), "rtf_listing",
                                                       exact = TRUE)$cols[[1L]]$label)
  cols <- list(listing_col("SHORT"), listing_col("OTHER"))
  out$gutter1 <- one(fit_listing_widths(lh, listing_spec(cols, spacer_rel_width = 1),
                                        total_width = 40, labels = llabs))
  out$gutter025 <- one(fit_listing_widths(lh, listing_spec(cols, spacer_rel_width = 0.25),
                                          total_width = 40, labels = llabs))
  fa4 <- fit_listing_widths(fit_adsl(), plain(),
    page = rtf_page(paper_size = "A4", orientation = "landscape",
                    margin_left_in = 0.5, margin_right_in = 0.5), font_size_half_points = 16L)
  out$e2e_rel <- as_rtftables(fit_adsl(), listing = fa4)[[1L]]$col_rel_width
  put(nm, "fitted_a4", as_rtftables(fit_adsl(), listing = fa4))
  for (bl in c("Beta\nline2", "Beta")) {
    d <- data.frame(A = c("aaa", "bbb"), B = c("cc", "dd"), stringsAsFactors = FALSE)
    attr(d$A, "label") <- "Alpha label words"
    attr(d$B, "label") <- bl
    f <- fit_listing_widths(d, listing_spec(list(listing_col(c("A", "B"), name = "AB"))),
                            total_width = 50)
    put(nm, paste0("by_hand_", if (grepl("\n", bl)) "break" else "plain"),
        as_rtftables(d, listing = f))
    out[[paste0("by_hand_width_", if (grepl("\n", bl)) "break" else "plain")]] <- f$cols[[1L]]$width
  }
  put_json(nm, "values", out)
})
