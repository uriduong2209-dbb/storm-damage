# Architecture overview

The project is a set of Python scripts run in order. They turn public NOAA, Census and FRED data into storm-event risk scores and evaluate how well those scores would have prioritised damage inspections.

## Tools

| Tool | Use |
|---|---|
| Python, requests | Download data and run the analysis scripts |
| pandas, PyArrow | Clean data, join population tables, read and write Parquet |
| NumPy, SciPy | Numerical work and sparse feature matrices |
| scikit-learn | Feature preprocessing, model training and metrics |
| Matplotlib | EDA and evaluation figures |
| LaTeX | The report |
| Node.js, pptxgenjs | The slides |
| Base R (optional) | Tuning comparison charts from the evaluation CSVs |

## Data flow

```text
NOAA / Census / FRED
        |
    get_data.py
        |
     data_raw/
        |
    01_clean.py
        |
   events.parquet
        |
        +-- 02_eda.py ----------> EDA figures and tables
        +-- 03_baseline.py -----> baseline scores
        +-- 04_lasso.py --------> Lasso scores and coefficients
        +-- 05_random_forest.py -> forest scores and CART rules
                |
          06_evaluate.py -------> final results, intervals, calibration, figures
                |
        +-- report/build-report.py -> report PDF
        +-- slides/build-slides.js -> slides PPTX and PDF

baseline results CSV + tuning CSVs -> Rscript/plot-model-results.R -> tuning charts
```

## Design principles

- **Stages linked by files.** Each stage reads and writes files; later stages align results by event ID.
- **Shared metrics and preprocessing.** All models reuse the same training, tuning and scoring code, and the same ranking metrics as the baseline.
- **Separated by time.** Encoders, imputation and models are fitted on training years only; tune years choose settings; test years are scored once.

## Checklist

- [ ] Reproduce both models' tuning results and scores from the cleaned event table.
- [ ] Align every method's scores by event ID and run the final evaluation.
