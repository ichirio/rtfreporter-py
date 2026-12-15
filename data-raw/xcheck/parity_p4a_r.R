# The R side of P4a of the parity plan, for tests/test_parity_p4a_vs_r.py:
#
#   * a named list of pages in rtf_tables(), with auto_title / auto_section;
#   * the {PAGE_HEADING} title row: filled by auto_title, dropped on a page
#     with no name, kept by a later rtf_titles(); its two errors;
#   * rtf_section() with a page vector (several sections at once);
#   * the options page.header_dist_in / page.footer_dist_in, title_width and
#     footnote_width;
#   * a character vector of titles: one block for every page.
#
# Usage (from the repo root):
#   Rscript data-raw/xcheck/parity_p4a_r.R [path/to/rtfreporter]
#
# Writes tests/xcheck_golden/parity_p4a/ (*.rtf and errors.json).

args <- commandArgs(trailingOnly = TRUE)
pkg  <- if (length(args) >= 1) args[[1]] else "C:/Yrepo/rtfreporter"
if (requireNamespace("devtools", quietly = TRUE) && dir.exists(pkg)) {
  suppressMessages(devtools::load_all(pkg, quiet = TRUE))
} else {
  suppressMessages(library(rtfreporter))
}

out_dir <- file.path(getwd(), "tests", "xcheck_golden", "parity_p4a")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)
out <- function(doc, id) {
  generate_rtfreport(doc, file.path(out_dir, paste0(id, ".rtf")), overwrite = TRUE)
}
err <- function(expr) tryCatch({ force(expr); NULL },
                               error = function(e) conditionMessage(e))

t1 <- rtftable(data.frame(Visit = c("Week 1", "Week 2"), Mean = c("1.2", "3.4")))
t2 <- rtftable(data.frame(Visit = c("Week 1", "Week 2"), Mean = c("0.8", "2.9")))
hdr <- rtf_header(list(c(l = "Study XYZ", r = "Page {PAGE} of {TOTAL_PAGES}")))

# 1. a named list of pages
out(rtf_document() |> rtf_tables(list(`Drug A` = t1, `Drug B` = t2), auto_title = TRUE,
                                 titles = list(c("Table 14.2.1", "Mean by Visit"))),
    "named_auto_title")
out(rtf_document() |> rtf_section(header = hdr) |>
      rtf_tables(list(`Drug A` = t1, `Drug B` = t2), auto_section = TRUE),
    "named_auto_section")

# 2. {PAGE_HEADING}
ph <- list(c("Table 14.2.1"), list(text = "{PAGE_HEADING}", align = "left", bold = FALSE),
           "<Safety Analysis Set>")
out(rtf_document() |> rtf_tables(list(`Drug A` = t1, `Drug B` = t2), auto_title = TRUE,
                                 titles = list(ph)),
    "page_heading_named")
out(rtf_document() |> rtf_tables(list(t1, t2), titles = list(ph)),
    "page_heading_unnamed")
out(rtf_document() |> rtf_tables(list(`Drug A` = t1, `Drug B` = t2), auto_title = TRUE) |>
      rtf_titles(list(ph)),
    "page_heading_rtf_titles")

# 3. several sections at once
h1 <- rtf_header(list(c(l = "Part 1")))
h2 <- rtf_header(list(c(l = "Part 2")))
out(rtf_document() |> rtf_tables(list(t1, t2)) |>
      rtf_section(page = c(1, 2), secinfo = list(list(header = h1), list(header = h2))),
    "section_vector")

# 4. the option keys
local({
  old <- options(rtfreporter.page.header_dist_in = 0.3,
                 rtfreporter.page.footer_dist_in = 0.4,
                 rtfreporter.title_width = "page",
                 rtfreporter.footnote_width = 0.5)
  on.exit(options(old))
  out(rtf_document() |> rtf_section(header = hdr) |>
        rtf_tables(t1, titles = list("Table 1"), footnotes = list("A note.")),
      "options_widths_dist")
})

# 5. a character vector of titles: one block for every page
out(rtf_document() |> rtf_tables(list(t1, t2)) |>
      rtf_titles(c("Table 14.2.1", "Mean by Visit")),
    "titles_vector")

errors <- list(
  page_heading_twice = err(rtf_document() |> rtf_tables(t1,
    titles = list(c("{PAGE_HEADING}", "{PAGE_HEADING}")))),
  page_heading_with_text = err(rtf_document() |> rtf_tables(t1,
    titles = list(c("Table {PAGE_HEADING}")))),
  page_heading_titles_twice = err(rtf_document() |> rtf_tables(t1) |>
    rtf_titles(list(c("{PAGE_HEADING}", "{PAGE_HEADING}"))))
)
writeLines(jsonlite::toJSON(errors, auto_unbox = TRUE, null = "null", pretty = TRUE),
           file.path(out_dir, "errors.json"))
cat("wrote", out_dir, "\n")
