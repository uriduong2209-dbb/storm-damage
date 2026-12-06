# Fast validation script: defaults to 2% of data with 5 forest trees.
# Set STORM_SAMPLE_FRACTION=0.10 for 10 percent validation or =1 for full data.
# Run from the project root: Rscript Rscript/plot-model-results.R

suppressPackageStartupMessages({
  library(arrow)
  library(Matrix)
  library(glmnet)
  library(ranger)
})

required_packages <- c("arrow", "Matrix", "glmnet", "ranger", "jsonlite")
missing_packages <- required_packages[!vapply(required_packages, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing_packages) > 0) {
  stop(sprintf("Missing required R packages: %s. Install with install.packages(c(%s)).",
               paste(missing_packages, collapse = ", "),
               paste(sprintf('"%s"', missing_packages), collapse = ", ")))
}

set.seed(2026)
options(stringsAsFactors = FALSE)

SCRIPT_PATH <- NULL

# RStudio: use the path of the file currently being sourced/run.
if (requireNamespace("rstudioapi", quietly = TRUE) && rstudioapi::isAvailable()) {
  context <- tryCatch(rstudioapi::getSourceEditorContext(), error = function(e) NULL)
  if (is.null(context) || !nzchar(context$path) || !file.exists(context$path)) {
    context <- tryCatch(rstudioapi::getActiveDocumentContext(), error = function(e) NULL)
  }
  if (!is.null(context) && nzchar(context$path) && file.exists(context$path)) {
    SCRIPT_PATH <- normalizePath(context$path, mustWork = TRUE)
  }
}

# Rscript: use the --file= argument.
if (is.null(SCRIPT_PATH)) {
  script_args <- commandArgs(trailingOnly = FALSE)
  script_file_arg <- grep("^--file=", script_args, value = TRUE)
  if (length(script_file_arg) > 0) {
    candidate <- sub("^--file=", "", script_file_arg[[1]])
    if (file.exists(candidate)) {
      SCRIPT_PATH <- normalizePath(candidate, mustWork = TRUE)
    }
  }
}

# source(): use the file path stored in the source frame.
if (is.null(SCRIPT_PATH)) {
  for (frame_index in rev(seq_along(sys.frames()))) {
    ofile <- sys.frame(frame_index)$ofile
    if (!is.null(ofile) && file.exists(ofile)) {
      SCRIPT_PATH <- normalizePath(ofile, mustWork = TRUE)
      break
    }
  }
}

if (is.null(SCRIPT_PATH)) {
  stop("Unable to determine the current R script path. Save and run this file from RStudio.")
}

SCRIPT_DIR <- dirname(SCRIPT_PATH)
ROOT <- normalizePath(file.path(SCRIPT_DIR, ".."), mustWork = TRUE)
DATA <- file.path(ROOT, "data_processed")
FIG <- file.path(ROOT, "figures")
dir.create(FIG, recursive = TRUE, showWarnings = FALSE)

cat(sprintf("R script: %s\nProject root: %s\n", SCRIPT_PATH, ROOT), flush = TRUE)

categorical <- c("event_type", "region", "season")
numeric <- c("begin_hour", "duration_hours", "magnitude", "log_pop_county", "log_pop_state")
lasso_grid <- c(0.001, 0.01, 0.1, 1.0)
rf_grid <- list(
  list(max_depth = 12, min_samples_leaf = 50),
  list(max_depth = 18, min_samples_leaf = 25),
  list(max_depth = 24, min_samples_leaf = 10)
)

read_events <- function() {
  ev <- read_parquet(file.path(DATA, "events.parquet"))
  ev$tor_f_scale <- as.character(ev$tor_f_scale)
  ev$tor_f_scale[is.na(ev$tor_f_scale)] <- "not_recorded"
  ev <- stratified_sample(ev, sample_fraction)
  cat(sprintf("R data mode: %s (%s rows)\n",
              if (validation_mode) paste0(100 * sample_fraction, "% validation sample") else "100% full data",
              format(nrow(ev), big.mark = ",")), flush = TRUE)
  ev
}

recall_at_top <- function(y, score, frac = 0.05) {
  y <- as.numeric(y)
  n <- length(y)
  k <- ceiling(frac * n)
  tie <- runif(n)
  order_index <- order(-score, tie)
  sum(y[order_index][seq_len(k)]) / sum(y)
}

precision_at_top <- function(y, score, frac = 0.05) {
  y <- as.numeric(y)
  k <- ceiling(frac * length(y))
  tie <- runif(nrow(as.data.frame(y)))
  order_index <- order(-score, tie)
  mean(y[order_index][seq_len(k)])
}

average_precision <- function(y, score) {
  y <- as.numeric(y)
  order_index <- order(-score, seq_along(score))
  y <- y[order_index]
  tp <- cumsum(y)
  rank <- seq_along(y)
  precision <- tp / rank
  sum(precision[y == 1]) / sum(y)
}

roc_auc <- function(y, score) {
  y <- as.numeric(y)
  pos <- score[y == 1]
  neg <- score[y == 0]
  if (!length(pos) || !length(neg)) return(NA_real_)
  mean(outer(pos, neg, `>`)) + 0.5 * mean(outer(pos, neg, `==`))
}

all_metrics <- function(y, score) {
  y <- as.numeric(y)
  list(
    events = length(y), positives = sum(y), prevalence = mean(y),
    pr_auc = average_precision(y, score), roc_auc = roc_auc(y, score),
    recall_top5 = recall_at_top(y, score), precision_top5 = precision_at_top(y, score),
    brier = mean((score - y)^2)
  )
}

impute_and_scale_lasso <- function(train, frame) {
  out <- frame
  medians <- vapply(numeric, function(name) {
    median(as.numeric(train[[name]]), na.rm = TRUE)
  }, numeric(1))
  means <- medians
  sds <- vapply(numeric, function(name) {
    value <- as.numeric(train[[name]])
    value[is.na(value)] <- medians[[name]]
    sd(value)
  }, numeric(1))
  sds[!is.finite(sds) | sds == 0] <- 1

  for (name in numeric) {
    original <- as.numeric(out[[name]])
    missing <- is.na(original)
    original[missing] <- medians[[name]]
    out[[paste0(name, "__missing")]] <- as.numeric(missing)
    out[[name]] <- (original - means[[name]]) / sds[[name]]
  }
  list(frame = out, medians = medians, means = means, sds = sds)
}

lasso_matrix <- function(train, frame, fit_levels, lasso = TRUE, use_region = TRUE) {
  categories <- categorical[categorical != "region" | use_region]
  if (lasso && use_region) categories <- c(categories, "event_type_region")

  category_frame <- frame
  category_frame$event_type_region <- paste0(category_frame$event_type, " / ", category_frame$region)
  for (name in c("event_type", "region", "season", "event_type_region")) {
    if (name %in% categories) {
      values <- as.character(category_frame[[name]])
      values[is.na(values) | grepl("^NA( / |$)", values)] <- "missing"
      values[!values %in% c(fit_levels[[name]], "missing")] <- "missing"
      category_frame[[name]] <- factor(values, levels = c(fit_levels[[name]], "missing"))
    }
  }

  if (lasso) {
    transform <- impute_and_scale_lasso(train, category_frame)
    category_frame <- transform$frame
  }

  category_formula <- as.formula(paste("~ 0 +", paste(categories, collapse = " + ")))
  category_matrix <- sparse.model.matrix(category_formula, data = category_frame)

  numeric_values <- matrix(0, nrow = nrow(category_frame), ncol = length(numeric) * 2)
  numeric_names <- character(length(numeric) * 2)
  for (i in seq_along(numeric)) {
    name <- numeric[i]
    if (!name %in% names(category_frame)) next
    numeric_values[, 2 * i - 1] <- as.numeric(category_frame[[name]])
    numeric_names[2 * i - 1] <- paste0("numeric__", name)
    missing_name <- paste0(name, "__missing")
    if (missing_name %in% names(category_frame)) {
      numeric_values[, 2 * i] <- as.numeric(category_frame[[missing_name]])
      numeric_names[2 * i] <- paste0("numeric__missingindicator_", name)
    } else {
      numeric_names[2 * i] <- paste0("numeric__missingindicator_", name)
    }
  }
  numeric_matrix <- Matrix(numeric_values, sparse = TRUE)
  colnames(numeric_matrix) <- numeric_names

  matrix <- cbind(category_matrix, numeric_matrix)
  names <- c(colnames(category_matrix), colnames(numeric_matrix))

  if (lasso) {
    magnitude_index <- match("numeric__magnitude", names)
    if (!is.na(magnitude_index)) {
      magnitude <- matrix[, magnitude_index]
      interaction_index <- grep("^(event_type_|region_|event_type_region_|event_type|region)", colnames(category_matrix))
      if (length(interaction_index)) {
        interaction_matrix <- matrix[, interaction_index, drop = FALSE]
        interactions <- Diagonal(n = nrow(interaction_matrix), x = as.numeric(magnitude)) %*% interaction_matrix
        matrix <- cbind(matrix, interactions)
        names <- c(names, paste0(colnames(category_matrix)[interaction_index], " x magnitude"))
      }
    }
  }
  colnames(matrix) <- names
  matrix
}

fit_levels <- function(frame) {
  list(
    event_type = sort(unique(as.character(frame$event_type))),
    region = sort(unique(as.character(frame$region))),
    season = sort(unique(as.character(frame$season))),
    event_type_region = sort(unique(paste0(frame$event_type, " / ", frame$region)))
  )
}

prepare_rf_frame <- function(frame, medians, include_ef = FALSE, use_region = TRUE) {
  out <- frame
  out$event_type <- as.character(out$event_type)
  out$region <- as.character(out$region)
  out$season <- as.character(out$season)
  for (name in numeric) {
    value <- as.numeric(out[[name]])
    out[[paste0(name, "__missing")]] <- as.numeric(is.na(value))
    value[is.na(value)] <- medians[[name]]
    out[[name]] <- value
  }
  if (!use_region) out$region <- NULL
  keep <- c("label", "event_type", if (use_region) "region" else NULL, "season",
            numeric, paste0(numeric, "__missing"))
  if (include_ef) {
    out$tor_f_scale <- as.character(out$tor_f_scale)
    out$tor_f_scale[is.na(out$tor_f_scale)] <- "not_recorded"
    keep <- c(keep, "tor_f_scale")
  }
  out[, keep, drop = FALSE]
}

train_medians <- function(train) {
  setNames(vapply(numeric, function(name) median(as.numeric(train[[name]]), na.rm = TRUE), numeric(1)), numeric)
}

fit_score_lasso <- function(scenario, train, tune, score, candidates) {
  use_region <- scenario != "west_holdout"
  train <- train
  train$event_type_region <- paste0(train$event_type, " / ", train$region)
  tune$event_type_region <- paste0(tune$event_type, " / ", tune$region)
  score$event_type_region <- paste0(score$event_type, " / ", score$region)
  levels <- fit_levels(train)

  x_train <- lasso_matrix(train, train, levels, lasso = TRUE, use_region = use_region)
  x_tune <- lasso_matrix(train, tune, levels, lasso = TRUE, use_region = use_region)
  y_train <- as.numeric(train$label)
  y_tune <- as.numeric(tune$label)

  tuning <- list()
  best_key <- c(-1, -1)
  best_model <- NULL
  best_params <- NULL
  lambda_scale <- 1 / nrow(train)
  for (C in candidates) {
    cat(sprintf("R lasso %s: C=%s\n", scenario, C), flush = TRUE)
    lambda <- lambda_scale / C
    model <- glmnet(x_train, y_train, family = "binomial", alpha = 1,
                    lambda = lambda, standardize = FALSE)
    probability <- as.numeric(predict(model, x_tune, s = lambda, type = "response"))
    metrics <- all_metrics(y_tune, probability)
    parameters <- jsonlite::toJSON(list(C = C), auto_unbox = TRUE)
    row <- c(list(scenario = scenario, parameters = parameters), metrics)
    tuning[[length(tuning) + 1]] <- row
    key <- c(metrics$recall_top5, metrics$pr_auc)
    if (key[1] > best_key[1] || (key[1] == best_key[1] && key[2] > best_key[2])) {
      best_key <- key
      best_model <- model
      best_params <- C
    }
  }

  tuning_df <- do.call(rbind.data.frame, tuning)
  tuning_df$selected <- tuning_df$parameters == jsonlite::toJSON(list(C = best_params), auto_unbox = TRUE)

  x_score <- lasso_matrix(train, score, levels, lasso = TRUE, use_region = use_region)
  lambda <- lambda_scale / best_params
  probability <- as.numeric(predict(best_model, x_score, s = lambda, type = "response"))
  scores <- score[, c("event_id", "split", "region")]
  scores$scenario <- scenario
  scores$score <- probability
  list(tuning = tuning_df, scores = scores, selected = best_params)
}

fit_score_rf <- function(scenario, train, tune, score, candidates) {
  include_ef <- scenario == "with_ef"
  use_region <- scenario != "west_holdout"
  medians <- train_medians(train)
  train_rf <- prepare_rf_frame(train, medians, include_ef, use_region)
  tune_rf <- prepare_rf_frame(tune, medians, include_ef, use_region)
  score_rf <- prepare_rf_frame(score, medians, include_ef, use_region)

  tuning <- list()
  best_key <- c(-1, -1)
  best_model <- NULL
  best_params <- NULL
  for (params in candidates) {
    num_trees <- if (validation_mode) 5 else 100
    cat(sprintf("R forest %s: max_depth=%s, min_samples_leaf=%s, trees=%s\n",
                scenario, params$max_depth, params$min_samples_leaf, num_trees), flush = TRUE)
    model <- ranger::ranger(label ~ ., data = train_rf,
      probability = TRUE, num.trees = num_trees, seed = 2026,
      num.threads = min(4, parallel::detectCores(logical = FALSE)),
      max.depth = params$max_depth, min.node.size = params$min_samples_leaf)
    probability <- predict(model, tune_rf)$predictions[, 2]
    metrics <- all_metrics(tune$label, probability)
    parameters <- jsonlite::toJSON(params, auto_unbox = TRUE)
    tuning[[length(tuning) + 1]] <- c(list(scenario = scenario, parameters = parameters), metrics)
    key <- c(metrics$recall_top5, metrics$pr_auc)
    if (key[1] > best_key[1] || (key[1] == best_key[1] && key[2] > best_key[2])) {
      best_key <- key
      best_model <- model
      best_params <- params
    }
  }

  tuning_df <- do.call(rbind.data.frame, tuning)
  selected_parameters <- jsonlite::toJSON(best_params, auto_unbox = TRUE)
  tuning_df$selected <- tuning_df$parameters == selected_parameters

  probability <- predict(best_model, score_rf)$predictions[, 2]
  scores <- score[, c("event_id", "split", "region")]
  scores$scenario <- scenario
  scores$score <- probability
  list(tuning = tuning_df, scores = scores, selected = best_params)
}

fit_baseline_and_models <- function(kind) {
  ev <- read_events()
  known <- ev[!is.na(ev$high_damage), ]
  known$label <- as.integer(known$high_damage)
  zero <- ev
  zero$label <- as.integer(ifelse(is.na(zero$high_damage), 0, zero$high_damage))

  configs <- list(
    main = list(fitting = known, scoring = known),
    west_holdout = list(fitting = known[known$region != "West", ], scoring = known[known$region == "West", ]),
    with_ef = list(fitting = known, scoring = known),
    missing_as_zero = list(fitting = zero, scoring = zero)
  )

  tuning_all <- list()
  scores_all <- list()
  main_params <- NULL

  for (scenario in names(configs)) {
    fitting <- configs[[scenario]]$fitting
    scoring <- configs[[scenario]]$scoring
    train <- fitting[fitting$split == "train", ]
    tune <- fitting[fitting$split == "tune", ]
    score <- scoring[scoring$split %in% c("tune", "test"), ]

    if (scenario %in% c("main", "west_holdout")) {
      candidates <- if (kind == "lasso") as.list(lasso_grid) else rf_grid
    } else {
      candidates <- list(main_params)
    }

    if (kind == "lasso") {
      result <- fit_score_lasso(scenario, train, tune, score, candidates)
    } else {
      result <- fit_score_rf(scenario, train, tune, score, candidates)
    }
    tuning_all[[length(tuning_all) + 1]] <- result$tuning
    scores_all[[length(scores_all) + 1]] <- result$scores
    if (scenario == "main") main_params <- result$selected
  }

  tuning_df <- do.call(rbind, tuning_all)
  scores_df <- do.call(rbind, scores_all)
  list(tuning = tuning_df, scores = scores_df)
}

write_baseline <- function() {
  ev <- read_events()
  known <- ev[!is.na(ev$high_damage), ]
  train <- known[known$split == "train", ]
  rates <- aggregate(high_damage ~ event_type, data = train, FUN = mean)
  names(rates)[2] <- "rate"
  overall <- mean(train$high_damage)
  ev$baseline_score <- overall
  matched <- match(ev$event_type, rates$event_type)
  found <- !is.na(matched)
  ev$baseline_score[found] <- rates$rate[matched[found]]

  scores <- ev[, c("event_id", "split", "region", "baseline_score")]
  write_parquet(scores, file.path(DATA, paste0("baseline_scores", output_suffix, ".parquet")))
}

sample_fraction <- suppressWarnings(as.numeric(Sys.getenv("STORM_SAMPLE_FRACTION", "0.02")))
if (!is.finite(sample_fraction) || sample_fraction <= 0 || sample_fraction > 1) sample_fraction <- 1
validation_mode <- sample_fraction < 1
output_suffix <- if (validation_mode) "_validation" else "_R"

stratified_sample <- function(frame, fraction) {
  if (fraction >= 1) return(frame)
  set.seed(2026)
  frame$stratum <- paste(frame$split, frame$high_damage, sep = "__")
  kept <- logical(nrow(frame))
  for (stratum in unique(frame$stratum)) {
    index <- which(frame$stratum == stratum)
    n_keep <- max(1L, ceiling(length(index) * fraction))
    kept[sample(index, n_keep)] <- TRUE
  }
  frame$stratum <- NULL
  frame[kept, , drop = FALSE]
}

lasso <- fit_baseline_and_models("lasso")
write_parquet(lasso$scores, file.path(DATA, paste0("lasso_scores", output_suffix, ".parquet")))
write.csv(lasso$tuning, file.path(FIG, paste0("lasso_tuning", output_suffix, ".csv")), row.names = FALSE)

forest <- fit_baseline_and_models("random_forest")
write_parquet(forest$scores, file.path(DATA, paste0("random_forest_scores", output_suffix, ".parquet")))
write.csv(forest$tuning, file.path(FIG, paste0("random_forest_tuning", output_suffix, ".csv")), row.names = FALSE)

write_baseline()

# Rebuild the two tuning charts using R base graphics.
read_tuning <- function(file, model) {
  rows <- read.csv(file.path(FIG, file), stringsAsFactors = FALSE)
  rows <- rows[rows$scenario == "main", ]
  rows$model <- model
  rows$selected <- tolower(rows$selected) == "true"
  rows
}
lasso_tune <- read_tuning(paste0("lasso_tuning", output_suffix, ".csv"), "Lasso")
forest_tune <- read_tuning(paste0("random_forest_tuning", output_suffix, ".csv"), "Random forest")

baseline_tune <- read.csv(file.path(FIG, "baseline_results.csv"), stringsAsFactors = FALSE)
baseline_tune <- baseline_tune[baseline_tune$setting == "time split: tune 2020-21", ]
comparison_metrics <- rbind(
  c(baseline_tune$recall_top5, baseline_tune$pr_auc, baseline_tune$precision_top5),
  c(lasso_tune$recall_top5[lasso_tune$selected], lasso_tune$pr_auc[lasso_tune$selected], lasso_tune$precision_top5[lasso_tune$selected]),
  c(forest_tune$recall_top5[forest_tune$selected], forest_tune$pr_auc[forest_tune$selected], forest_tune$precision_top5[forest_tune$selected])
)
model_names <- c("Event-type baseline", "Lasso", "Random forest")
metric_names <- c("Recall at top 5%", "Average precision", "Precision at top 5%")
palette <- c("#65758B", "#1D6E9B", "#007D68")

png(file.path(FIG, paste0("model-tuning-comparison", output_suffix, ".png")), width = 1740, height = 660, res = 150)
par(mfrow = c(1, 3), mar = c(4, 4, 4, 1), oma = c(1, 1, 3, 1))
for (i in 1:3) {
  bp <- barplot(comparison_metrics[, i], names.arg = model_names, col = palette,
    ylim = c(0, max(comparison_metrics[, i]) * 1.25), main = metric_names[i], las = 2)
  text(bp, comparison_metrics[, i], sprintf("%.1f%%", comparison_metrics[, i] * 100), pos = 3)
}
mtext("Storm damage | R model tuning comparison", side = 3, outer = TRUE, line = 1)
dev.off()

lasso_tune$label <- sub('.*"C": ([^}]+).*', "C = \\1", lasso_tune$parameters)
forest_tune$label <- sub('.*"max_depth": ([0-9]+), "min_samples_leaf": ([0-9]+).*', "Depth \\1 / Leaf \\2", forest_tune$parameters)

png(file.path(FIG, paste0("model-tuning-candidates", output_suffix, ".png")), width = 1740, height = 720, res = 150)
par(mfrow = c(1, 2), mar = c(5, 11, 4, 2), oma = c(1, 1, 3, 1))
for (rows in list(lasso_tune, forest_tune)) {
  y <- rev(seq_len(nrow(rows)))
  plot(rows$recall_top5, y, xlim = c(0, max(rows$recall_top5, baseline_tune$recall_top5) * 1.15),
       ylim = c(0.5, nrow(rows) + 0.5), xaxt = "n", yaxt = "n", pch = 16,
       xlab = "Recall among the top 5%", ylab = "", main = rows$model[1], cex = 1.4)
  abline(v = baseline_tune$recall_top5, lty = 2)
  axis(1, at = pretty(c(0, max(rows$recall_top5, baseline_tune$recall_top5))),
       labels = paste0(round(100 * pretty(c(0, max(rows$recall_top5, baseline_tune$recall_top5)))), "%"))
  axis(2, at = y, labels = rows$label, las = 1, tick = FALSE)
  points(rows$recall_top5[rows$selected], y[rows$selected], pch = 18,
         col = "#007D68", cex = 2)
  text(rows$recall_top5, y, sprintf("%.1f%%", 100 * rows$recall_top5), pos = 3)
}
mtext("Hyperparameter candidates | 2020-2021 tuning set", side = 3, outer = TRUE, line = 1)
dev.off()

cat("R analysis complete.\n")
if (validation_mode) {
  cat("Wrote *_validation validation files in data_processed/ and figures/.\n")
} else {
  cat("Wrote lasso_scores_R.parquet and random_forest_scores_R.parquet.\n")
  cat("Wrote lasso_tuning_R.csv and random_forest_tuning_R.csv.\n")
}
