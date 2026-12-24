# Independent check: re-score the synthetic data with the R package PROscorerTools
# and compare every score with the Python output.
#
#   install.packages("PROscorerTools")
#   Rscript r/cross_check.R            # run from the repository root, after src.run

library(PROscorerTools)

raw <- read.csv("data/synthetic/raw.csv")
py  <- read.csv("reports/scores.csv")
stopifnot(identical(raw$child_id, py$child_id))

# Scale definitions are typed out again here on purpose, so that a mistake in
# src/scales.py would show up as a mismatch.
subscales <- list(
  ESC_Interaction   = list(prefix = "ESC", items = 1:6,  rev = 3,        range = c(0, 3), max_missing = 2),
  ESC_Communication = list(prefix = "ESC", items = 7:12, rev = c(8, 11), range = c(0, 3), max_missing = 2),
  EDB_Routine       = list(prefix = "EDB", items = 1:5,  rev = 2,        range = c(1, 5), max_missing = 1),
  EDB_Regulation    = list(prefix = "EDB", items = 6:10, rev = 7,        range = c(1, 5), max_missing = 1)
)

score_one <- function(s) {
  items <- raw[paste0(s$prefix, "_", s$items)]
  # impossible values count as missing, as in the Python version
  items[] <- lapply(items, function(x) ifelse(x %in% s$range[1]:s$range[2], x, NA))
  scoreScale(items,
             revitems = paste0(s$prefix, "_", s$rev),
             minmax   = s$range,
             okmiss   = (s$max_missing + 0.5) / length(s$items),  # halfway, avoids rounding ties
             type     = "sum")[[1]]
}

r <- as.data.frame(lapply(subscales, score_one))
r$ESC_Total <- r$ESC_Interaction + r$ESC_Communication
r$EDB_Total <- r$EDB_Routine + r$EDB_Regulation

ok <- TRUE
for (col in names(r)) {
  same_missing <- all(is.na(r[[col]]) == is.na(py[[col]]))
  max_diff <- max(abs(r[[col]] - py[[col]]), na.rm = TRUE)
  # Python rounds subscales to 2 decimals, so allow 0.005 per subscale
  pass <- same_missing && max_diff <= 0.0101
  ok <- ok && pass
  cat(sprintf("%-18s n=%d  missing agree=%s  max diff=%.4f  %s\n",
              col, sum(!is.na(r[[col]])), same_missing, max_diff, if (pass) "OK" else "MISMATCH"))
}
if (!ok) quit(status = 1)
cat("All scores agree between Python and R.\n")
