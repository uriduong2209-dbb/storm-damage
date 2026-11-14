Run scripts in numeric order:

| Script | Owner | Output |
|---|---|---|
| 01_clean.py | Linh | data_processed/events.parquet |
| 02_eda.ipynb | Linh | EDA figures, missingness and leakage checks |
| 03_baseline.py | Linh | event-type baseline scores |
| 04_lasso.py | Yakun | lasso logistic model |
| 05_random_forest.py | Yakun | random forest + CART |
| 06_evaluate.py | Nhu | test-set metrics, bootstrap intervals, figures |
