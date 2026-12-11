# Snapshot every R export's formals (names and deparsed defaults) to
# data-raw/r_api/r_formals.json, for tests/test_r_formals_parity.py.
#   Rscript data-raw/r_api/r_formals.R            # the installed rtfreporter
suppressMessages(library(rtfreporter))
ns <- getNamespaceExports("rtfreporter")
ns <- sort(ns[vapply(ns, function(n) is.function(getExportedValue("rtfreporter", n)), NA)])
dep <- function(x) {
  if (identical(x, quote(expr = ))) return(NULL)
  paste(deparse(x, width.cutoff = 500L), collapse = " ")
}
out <- lapply(ns, function(n) {
  f <- formals(getExportedValue("rtfreporter", n))
  lapply(names(f), function(a) list(name = a, default = dep(f[[a]])))
})
names(out) <- ns
meta <- list(package = "rtfreporter", version = as.character(packageVersion("rtfreporter")))
jsonlite::write_json(list(meta = meta, formals = out),
                     file.path("data-raw", "r_api", "r_formals.json"),
                     auto_unbox = TRUE, null = "null", pretty = TRUE)
cat("wrote", length(ns), "functions from rtfreporter", meta$version, "\n")
