# Model training and tuning

How to reproduce the Lasso, random forest and CART from the approved proposal, and how their predictions are passed to the final evaluation.

## Training design

Each event is scored as if just after the storm ended (a retrospective check). Features: event type, region, season, start hour, duration, magnitude, and county and state population. Whether magnitude and population would be available at the time in a real deployment still needs to be stated when interpreting results.

| Model | Features and tuning |
|---|---|
| Lasso logistic regression | Numeric features imputed then standardised; adds event-type-by-region combinations and magnitude interactions with these categories. SAGA solver; compares `C` = 0.001, 0.01, 0.1, 1.0. |
| Random forest | 100 trees; compares (maximum depth, minimum leaf size) = (12, 50), (18, 25), (24, 10). |
| CART | One depth-3 tree fitted on the main training data, giving readable rules. |

All models are fitted on 2010–2019 only. Settings are chosen by **recall in the top 5%** on 2020–2021, with **average precision** breaking ties. The 2022–2024 records produce the test scores. Missing numbers are filled with training medians, with missing-value indicators seen in training. The main analysis and the West hold-out choose their settings separately; for the West hold-out, region features are dropped because the region is unseen.

## Scenarios

| Scenario | Training and scoring |
|---|---|
| `main` | Known damage; EF rating and tornado path size excluded |
| `west_holdout` | Known damage; the West left out of fitting and tuning; only Western events are scored |
| `with_ef` | Main settings, refitted with the EF rating, to measure possible leakage |
| `missing_as_zero` | Main settings, refitted with missing damage counted as $0 |

## Run and outputs

From the project root:

```bash
python analysis/04_lasso.py
python analysis/05_random_forest.py
```

| Output | Use |
|---|---|
| `data_processed/lasso_scores.parquet` and `data_processed/random_forest_scores.parquet` | Both models aligned by `scenario` and `event_id`, with `split`, `region` and `score`, for tune and test rows |
| `figures/lasso_tuning.csv` and `figures/random_forest_tuning.csv` | Tuning metrics for each setting and which one was selected |
| `figures/lasso_coefficients.csv` | Non-zero Lasso coefficients in the main analysis |
| `figures/cart_rules.txt` | Shallow decision rules for the report; each leaf's two counts are low- and high-damage events |

## Tuning charts in R (optional)

From the project root run `Rscript Rscript/plot-model-results.R`. It uses **base R** only and reads the existing baseline and model CSVs.

| Chart | Use |
|---|---|
| `figures/model-tuning-comparison.png` | Compares the baseline, Lasso and forest on 2020–2021: recall in the top 5%, average precision, precision in the top 5% |
| `figures/model-tuning-candidates.png` | Recall in the top 5% for every candidate setting, marking the chosen one and the baseline level |

## Hand-over checks

- [x] Both models have the same event IDs within each scenario, and scores lie between 0 and 1.
- [x] West hold-out scores cover Western events only.
- [x] The final evaluation reads labels from the event table for each scenario and builds the baseline comparison on the same rows.
