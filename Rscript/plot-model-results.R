# Reproduce the 2020–2021 model comparison and tuning charts with base R.
# Run from the project root: Rscript Rscript/plot-model-results.R

read_tuning <- function(file, model) {
  rows <- read.csv(file.path("figures", file), stringsAsFactors = FALSE)
  rows <- rows[rows$scenario == "main", ]
  rows$model <- model
  rows$selected <- tolower(rows$selected) == "true"
  stopifnot(nrow(rows) > 0, sum(rows$selected) == 1L)
  rows
}

lasso <- read_tuning("lasso_tuning.csv", "Lasso")
forest <- read_tuning("random_forest_tuning.csv", "Random forest")
baseline <- read.csv("figures/baseline_results.csv", stringsAsFactors = FALSE)
baseline <- baseline[baseline$setting == "time split: tune 2020-21", ]
stopifnot(nrow(baseline) == 1L)
stopifnot(all(c(lasso$events, forest$events) == baseline$events))
stopifnot(all(c(lasso$positives, forest$positives) == baseline$positives))

metrics <- c("recall_top5", "pr_auc", "precision_top5")
metric_titles <- c("High-loss events found", "Average precision", "Hits in the shortlist")
metric_notes <- c("Recall among the top 5%", "Across all score thresholds", "Precision among the top 5%")
comparison <- rbind(
  baseline[, metrics],
  lasso[lasso$selected, metrics],
  forest[forest$selected, metrics]
)
model_names <- c("Event-type baseline", "Lasso logistic regression", "Random forest")
palette <- c("#65758B", "#1D6E9B", "#007D68")
ink <- "#142839"
muted <- "#4D6174"
percent <- function(x) sprintf("%.1f%%", x * 100)
comparison_ticks <- pretty(c(0, as.matrix(comparison)), n = 5)

png("figures/model-tuning-comparison.png", width = 1740, height = 660, res = 150)
par(mfrow = c(1, 3), mar = c(3.6, 1.5, 3.4, 1.5), oma = c(1, 1, 5, 1),
    family = "sans", fg = ink, col.axis = muted, cex.axis = 0.8)
for (i in seq_along(metrics)) {
  values <- comparison[[metrics[i]]]
  plot(NA, xlim = c(0, max(comparison_ticks) + 0.04), ylim = c(0.55, 3.65), yaxs = "i",
       xaxs = "i", axes = FALSE, xlab = "", ylab = "")
  abline(v = comparison_ticks, col = "#DCE6ED")
  y <- 3:1
  rect(0, y - 0.18, values, y + 0.12, col = palette, border = NA)
  text(0, y + 0.31, model_names, adj = 0, col = ink, cex = 0.84)
  text(values + 0.017, y - 0.03, percent(values), adj = 0, col = ink, cex = 0.85)
  axis(1, at = comparison_ticks, labels = paste0(round(100 * comparison_ticks), "%"),
       col = "#A5B7C5", lwd.ticks = 0, padj = -0.4)
  title(main = metric_titles[i], adj = 0, line = 1.8, col.main = ink, cex.main = 1.04)
  mtext(metric_notes[i], side = 3, adj = 0, line = 0.6, col = muted, cex = 0.83)
}
mtext("Storm damage | Model comparison on the tuning set", side = 3,
      outer = TRUE, adj = 0, line = 3.1, font = 2, col = ink, cex = 1.3)
mtext(sprintf("2020-2021  |  %s events with known loss  |  %s high-loss events",
              format(baseline$events, big.mark = ","), format(baseline$positives, big.mark = ",")),
      side = 3, outer = TRUE, adj = 0, line = 1.8, col = muted, cex = 0.88)
dev.off()

lasso$label <- sub('.*"C": ([^}]+).*', "C = \\1", lasso$parameters)
forest$label <- sub('.*"max_depth": ([0-9]+), "min_samples_leaf": ([0-9]+).*',
                    "Depth \\1 / Leaf \\2", forest$parameters)
stopifnot(all(startsWith(lasso$label, "C = ")), all(startsWith(forest$label, "Depth ")))
candidate_ticks <- pretty(c(lasso$recall_top5, forest$recall_top5, baseline$recall_top5), n = 5)

png("figures/model-tuning-candidates.png", width = 1740, height = 720, res = 150)
par(mfrow = c(1, 2), mar = c(4.2, 9, 2.5, 2), oma = c(1, 1, 5, 1),
    family = "sans", fg = ink, col.axis = muted, cex.axis = 0.85)
for (rows in list(lasso, forest)) {
  y <- rev(seq_len(nrow(rows)))
  plot(NA, xlim = range(candidate_ticks) + c(-0.01, 0.03),
       ylim = c(0.5, length(y) + 0.5), axes = FALSE,
       xlab = "Recall among the top 5%", ylab = "",
       main = rows$model[1], col.main = ink)
  abline(h = y, col = "#E3EAF0")
  abline(v = baseline$recall_top5, col = palette[1], lty = 2, lwd = 1.5)
  points(rows$recall_top5, y, pch = ifelse(rows$selected, 18, 16),
         col = ifelse(rows$selected, palette[3], palette[2]), cex = 1.4)
  text(rows$recall_top5, y, percent(rows$recall_top5), pos = 3, offset = 0.6, cex = 0.85)
  axis(1, at = candidate_ticks, labels = paste0(round(100 * candidate_ticks), "%"),
       col = "#A5B7C5")
  axis(2, at = y, labels = rows$label, las = 1, tick = FALSE)
}
mtext("Hyperparameter candidates | 2020-2021 tuning set", side = 3,
      outer = TRUE, adj = 0, line = 3.1, font = 2, col = ink, cex = 1.3)
mtext("Diamond = selected candidate  |  Dashed line = event-type baseline",
      side = 3, outer = TRUE, adj = 0, line = 1.8, col = muted, cex = 0.88)
dev.off()
