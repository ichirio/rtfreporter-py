# The R side of the parity gate's samples and showcase (PARITY_GATE.md):
# every report of R's inst/rtf-examples/ and inst/rtf-examples/showcase/ that
# Python can make from the same input, written by R's own generator at one
# commit, for tests/test_gate_samples_vs_r.py.
#
#   watermark-example   data-raw/gen_watermark_example.R (its PK cells, drawn
#                       with R's random numbers, kept as CSV)
#   figure-example      data-raw/gen_figure_example.R (the PNG R draws is kept)
#   pk-concentration    data-raw/gen_pk_conc.R (its cells kept as CSV)
#   pharmaverse-assembled  data-raw/gen_tlg_catalog_rtf.R's assemble_rtf() of
#                       its two inputs, which are kept (they come from
#                       gtsummary and tern, which Python has not)
#   dm_tplyr, ae_tplyr  the showcase articles' Tplyr blocks: Tplyr's display
#                       frame (`disp`) is kept as JSON
#
# The other samples and showcase reports start from an R-only table object
# (tern / rtables, gtsummary, tfrmt, flextable, huxtable): see PARITY_GATE.md.
#
# Usage (from this repo's root, with the R package installed from <src>):
#   Rscript data-raw/xcheck/gate_samples_r.R <path/to/rtfreporter at the commit>
#
# Writes tests/xcheck_golden/gate/samples/.

args <- commandArgs(trailingOnly = TRUE)
src <- normalizePath(args[[1]])
out <- file.path(getwd(), "tests", "xcheck_golden", "gate", "samples")
dir.create(out, showWarnings = FALSE, recursive = TRUE)
out <- normalizePath(out)
suppressMessages(library(rtfreporter))
put_json <- function(x, file) {
  writeLines(jsonlite::toJSON(x, dataframe = "columns", auto_unbox = TRUE,
                              pretty = TRUE, digits = NA),
             file.path(out, file), useBytes = TRUE)
}
# run a generator from the R source tree, without its `source("data-raw/_load.R")`
# (the installed package is the commit's), in a scratch copy of inst/rtf-examples
run_gen <- function(script) {
  code <- readLines(file.path(src, "data-raw", script), warn = FALSE)
  code <- code[!grepl('^source\\("data-raw/_load.R"\\)', code)]
  code <- gsub('"inst/rtf-examples/', 'file.path(.gate_dir, "', code, fixed = TRUE)
  code <- gsub('(file.path\\(.gate_dir, "[^"]+")', "\\1)", code)
  code <- sub('out_dir <- file.path("inst", "rtf-examples")', "out_dir <- .gate_dir",
              code, fixed = TRUE)
  env <- new.env(parent = globalenv())
  env$.gate_dir <- tempfile("gate-")
  dir.create(env$.gate_dir)
  owd <- setwd(src)
  on.exit(setwd(owd))
  eval(parse(text = code, keep.source = FALSE), envir = env)
  env
}
take <- function(env, file, as = file) {
  stopifnot(file.copy(file.path(env$.gate_dir, file), file.path(out, as),
                      overwrite = TRUE))
}

# ---- watermark-example and figure-example: the R tests' helper -------------
local({
  owd <- setwd(src)
  on.exit(setwd(owd))
  source(file.path("tests", "testthat", "helper-word-checked-examples.R"), local = TRUE)
  cap <- NULL
  orig <- .wck_seeded
  .wck_seeded <- function(seed, code) { r <- orig(seed, code); cap <<- r; r }
  generate_rtfreport(.wck_watermark_doc(), file.path(out, "watermark-example.rtf"),
                     overwrite = TRUE)
  .wck_seeded <- orig
  utils::write.csv(cap, file.path(out, "watermark-example-cells.csv"),
                   row.names = FALSE, fileEncoding = "UTF-8")
  png <- file.path(out, "figure-example.png")
  .wck_figure_png(png)
  generate_rtfreport(.wck_figure_doc(png), file.path(out, "figure-example.rtf"),
                     overwrite = TRUE)
})
# the generators these helpers stand for write the same bytes
local({
  e <- run_gen("gen_watermark_example.R")
  stopifnot(identical(readBin(file.path(e$.gate_dir, "watermark-example.rtf"), "raw", 1e7),
                      readBin(file.path(out, "watermark-example.rtf"), "raw", 1e7)))
})

# ---- pk-concentration -------------------------------------------------------
local({
  e <- run_gen("gen_pk_conc.R")
  take(e, "pk-concentration.rtf")
  utils::write.csv(e$pk, file.path(out, "pk-concentration-cells.csv"),
                   row.names = FALSE, fileEncoding = "UTF-8")
})

# ---- pharmaverse-assembled ------------------------------------------------------
local({
  e <- run_gen("gen_tlg_catalog_rtf.R")
  take(e, "pharmaverse-demographic-gtsummary.rtf", "assembled-input-1.rtf")
  take(e, "pharmaverse-adverse-events-tern.rtf", "assembled-input-2.rtf")
  take(e, "pharmaverse-assembled.rtf")
})

# ---- showcase: the Tplyr blocks -------------------------------------------------
showcase <- function(rmd, report, json) {
  code <- knitr::purl(file.path(src, "vignettes", "articles", rmd),
                      output = tempfile(fileext = ".R"), quiet = TRUE, documentation = 0)
  dir <- tempfile("showcase-")
  dir.create(dir)
  owd <- setwd(dir)
  on.exit(setwd(owd))
  env <- new.env(parent = globalenv())
  suppressMessages(sys.source(code, envir = env))
  file.copy(file.path(dir, report), file.path(out, report), overwrite = TRUE)
  put_json(env$disp, json)
}
showcase("showcase-dm.Rmd", "dm_tplyr.rtf", "dm_tplyr-disp.json")
showcase("showcase-ae.Rmd", "ae_tplyr.rtf", "ae_tplyr-disp.json")
cat("wrote", length(list.files(out)), "files to", out, "\n")
