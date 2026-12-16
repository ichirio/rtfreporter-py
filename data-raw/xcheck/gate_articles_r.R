# The R side of the parity gate's articles (PARITY_GATE.md): every RTF the R
# package's articles write, for tests/test_gate_articles_vs_r.py.
#
# Each article is knitted (knitr only) as the R site's data-raw/gen_article_shots.R
# renders it: with RTFREPORTER_ARTICLE_OUT set, so its hidden .keep() writes
# the RTF of each table it shows, in a working folder of its own, so a chunk's
# own generate_rtfreport() file is kept too.  {DATETIME} is pinned.  The
# assembling article writes to tempfile(); its two books (and their two
# inputs) are taken from the variables that name them.  Data an article makes
# from R's (seeded) random numbers is kept as CSV for Python.
#
# Usage (from this repo's root, with the R package installed from <src>):
#   Rscript data-raw/xcheck/gate_articles_r.R <path/to/rtfreporter at the commit> [article ...]
#
# Writes tests/xcheck_golden/gate/articles/<article>/<report>.rtf

args <- commandArgs(trailingOnly = TRUE)
src <- normalizePath(args[[1]])
arts <- args[-1]
if (!length(arts)) {
  arts <- c(file.path("articles", c(
              "headers-footers", "pagination", "borders", "figures", "listings",
              "importing-tables", "page-setup", "section-splitting", "adding-content",
              "output", "several-contents", "assembling", "gallery")),
            "rtfreporter-quickstart", "from-gt", "rtfreporter")
}
# reports a page writes that the gate does not compare (ARD / table_plan, or an
# R-only table source): PARITY_GATE.md gives each its reason
skip <- c("rtfreporter/t_dm", "several-contents/a_table_table",
          "several-contents/b_table_figure", "several-contents/c_listing",
          "importing-tables/im_flextable", "importing-tables/im_gtsummary",
          "importing-tables/im_huxtable", "from-gt/gt_summary",
          "gallery/t_dm", "gallery/t_ae", "gallery/t_vs", "gallery/l_sae")
root <- file.path(getwd(), "tests", "xcheck_golden", "gate", "articles")
dir.create(root, showWarnings = FALSE, recursive = TRUE)
root <- normalizePath(root)
suppressMessages(library(rtfreporter))

for (a in arts) {
  name <- basename(a)
  work <- tempfile(paste0("gate-", name, "-"))
  dir.create(work)
  work <- normalizePath(work)
  Sys.setenv(RTFREPORTER_ARTICLE_OUT = work)
  options(rtfreporter.render_time = as.POSIXct("2026-12-17 09:00:00", tz = "UTC"))
  env <- new.env(parent = globalenv())
  owd <- setwd(work)
  knitr::knit(file.path(src, "vignettes", paste0(a, ".Rmd")),
              output = file.path(work, "page.md"), quiet = TRUE, envir = env)
  setwd(owd)
  if (name == "assembling") {
    file.copy(env$pkg,  file.path(work, "asm_auto.rtf"))
    file.copy(env$pkg2, file.path(work, "asm_manual.rtf"))
    file.copy(env$f1, file.path(work, "asm_input_1.rtf"))
    file.copy(env$f2, file.path(work, "asm_input_2.rtf"))
  }
  # data an article makes with R's random numbers (seeded): kept for Python
  # and the CDISC pilot columns a chunk summarises (cards::ADSL; Python has not cards)
  csv_of <- list("section-splitting" = c(lab_body = "lab_body.csv"),
                 figures = c(alt_tbl = "alt_tbl.csv"),
                 rtfreporter = c(adsl = "adsl.csv"))[[name]]
  if (name == "rtfreporter") env$adsl <- env$adsl[c("ARM", "AGE")]
  for (v in names(csv_of))
    utils::write.csv(env[[v]], file.path(work, csv_of[[v]]), row.names = FALSE,
                     fileEncoding = "UTF-8")
  if (name == "assembling") {
    # the inputs' names (R's tempfile()) name the books' bookmarks
    writeLines(basename(c(env$f1, env$f2)), file.path(work, "asm_input_names.txt"))
    csv_of <- c(csv_of, names = "asm_input_names.txt")
  }
  rtfs <- list.files(work, "[.]rtf$")
  keep <- rtfs[!paste0(name, "/", sub("[.]rtf$", "", rtfs)) %in% skip]
  dest <- file.path(root, name)
  unlink(dest, recursive = TRUE)
  dir.create(dest)
  file.copy(file.path(work, c(keep, unname(csv_of))), dest)
  cat(sprintf("%s: %d RTF kept (%s)\n", a, length(keep), paste(keep, collapse = " ")))
}
