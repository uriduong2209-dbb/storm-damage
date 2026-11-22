Run scripts in numeric order:

| Script | Owner | Output |
|---|---|---|
| 01_clean.py | Linh | data_processed/events.parquet |
| 02_eda.py | Linh | EDA figures, missingness and leakage checks |
| 03_baseline.py | Linh | event-type baseline scores |
| 04_lasso.py | Yakun | lasso scores, tuning results and nonzero coefficients |
| 05_random_forest.py | Yakun | random forest scores, tuning results and shallow CART rules |
| Final evaluation (planned) | Nhu | test-set metrics, bootstrap intervals, figures |

The [modeling guide](../documents/modeling.md) describes tuning and the score files used for final evaluation.
