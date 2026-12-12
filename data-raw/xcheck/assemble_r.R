# Assemble two deliverables with the R package, for the port's differential
# test of assemble_rtf() (tests/test_assemble_vs_r.py).
#
# Usage (from the repo root, with the R release checked out beside it):
#   Rscript data-raw/xcheck/assemble_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/assemble/*.rtf.

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  # no devtools: the installed package (`R CMD INSTALL <pkg>` first)
  suppressMessages(library(rtfreporter))
}

out_dir <- file.path(getwd(), "tests", "xcheck_golden", "assemble")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)
work <- tempfile("asm"); dir.create(work)

# Each deliverable reserves the book's page number in its footer.
one <- function(id, rows) {
  df <- data.frame(Item = paste0(id, "-", seq_len(rows)), N = as.character(seq_len(rows)))
  doc <- rtf_document() |>
    rtf_tables(as_rtftables(df)) |>
    rtf_titles(list(paste("Table", id))) |>
    rtf_section(page = 1, secinfo = list(
      header = rtf_header(rows = list(c(l = "Study X", r = "Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"))),
      footer = rtf_footer(rows = list(c(c = "{BOOK_PAGE}")))))
  path <- file.path(work, paste0(id, ".rtf"))
  generate_rtfreport(doc, path)
  path
}
inputs <- c(one("T1", 3), one("T2", 2))

assemble_rtf(inputs, file.path(out_dir, "book_page.rtf"), overwrite = TRUE,
             book_page = "Book page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}")
assemble_rtf(inputs, file.path(out_dir, "book_page_none.rtf"), overwrite = TRUE)
# The table of contents as a table, its files standing in for input_files
# (0.8.2.9014).
toc <- data.frame(file = inputs, heading = c("EFFICACY", NA),
                  label = c("Table T1  First", "Table T2  Second"), level = c(2L, 1L))
assemble_rtf(toc = toc, output_file = file.path(out_dir, "toc_table.rtf"),
             overwrite = TRUE)
# --- The table of contents' own layout (0.9.0: toc_style, a TOC of more than
# one page, the hanging indent, a title with a line break and a token) ------
mini <- function(id, title = paste("Table", id)) {
  df <- data.frame(Item = id, N = "1")
  doc <- rtf_document() |>
    rtf_tables(as_rtftables(df)) |>
    rtf_titles(list(title))
  path <- file.path(work, paste0(id, ".rtf"))
  generate_rtfreport(doc, path)
  path
}
m1 <- mini("M1"); m2 <- mini("M2")

# 1. a TOC longer than one page: 45 entries (a heading on every ninth) over
#    two TOC pages, so the inputs start on page 3
many_files <- rep(c(m1, m2), length.out = 45L)
many <- lapply(seq_along(many_files), function(i) {
  list(heading = if ((i - 1L) %% 9L == 0L) paste("GROUP", (i - 1L) %/% 9L + 1L) else NA_character_,
       label = sprintf("Table 14.%d.1  Entry number %d", i, i))
})
many_toc <- data.frame(
  file    = many_files,
  heading = vapply(many, function(x) x$heading, ""),
  label   = vapply(many, function(x) x$label, ""),
  level   = 2L)
assemble_rtf(toc = many_toc, output_file = file.path(out_dir, "toc_pages.rtf"),
             overwrite = TRUE, cover = list(title = "Study X"))

# 2. a custom toc_style: title 12 pt not bold, headings 12 pt, entries 9 pt,
#    a 12 pt gap, 600 twips an indent level
styled <- data.frame(
  file    = c(m1, m2),
  heading = c("EFFICACY", NA),
  label   = c("Table M1  First", "Table M2  Second"),
  level   = c(2L, 3L))
assemble_rtf(toc = styled, output_file = file.path(out_dir, "toc_style.rtf"),
             overwrite = TRUE,
             toc_style = list(title = list(size = 12, bold = FALSE),
                              heading = list(size = 12),
                              entry = list(size = 9, bold = TRUE),
                              gap = list(size = 12), indent = 600))

# 3. wrapped entries with a hanging indent: TRUE (the title lined up after
#    its number, the number read from the file's title by toc = "auto"), and
#    a number of twips (the label whole)
long <- paste(rep("Summary of treatment-emergent adverse events by system organ class",
                  3L), collapse = ", ")
h1 <- mini("H1", title = c("Table 14.1.1", long))
h2 <- mini("H2", title = c("Table 14.2.10", "A short title"))
assemble_rtf(c(h1, h2), file.path(out_dir, "toc_hanging.rtf"), overwrite = TRUE,
             toc = "auto", toc_style = list(entry = list(hanging = TRUE)))
assemble_rtf(c(h1, h2), file.path(out_dir, "toc_hanging_twips.rtf"), overwrite = TRUE,
             toc = "auto", toc_style = list(entry = list(hanging = 360)))
assemble_rtf(c(h1, h2), file.path(out_dir, "toc_auto.rtf"), overwrite = TRUE,
             toc = "auto")

# 4. a title with a line break and tokens (the session's own, a fixed time),
#    centred; and left-aligned as a header cell is
old <- options(rtfreporter.tokens = list(STUDY = "ABC-123"),
               rtfreporter.render_time = as.POSIXct("2026-03-04 05:06:07"))
assemble_rtf(c(m1, m2), file.path(out_dir, "toc_title.rtf"), overwrite = TRUE,
             toc = c("First", "Second"),
             toc_title = "Contents of {STUDY}\nas of {DATETIME:%d%b%Y}")
assemble_rtf(c(m1, m2), file.path(out_dir, "toc_title_left.rtf"), overwrite = TRUE,
             toc = c("First", "Second"), toc_title = c(l = "Contents of {STUDY}"))
options(old)
cat("wrote", out_dir, "\n")
