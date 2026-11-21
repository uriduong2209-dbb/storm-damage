"""Transparent baseline: each event type's historical high-damage rate.

Fit   : training years 2010-2019, events with known damage
Score : tune years 2020-2021 and test years 2022-2024 (known damage)
Second test: one held-out Census region (HOLDOUT_REGION), fitted without it.

Output: figures/baseline_results.csv, figures/baseline_calibration.csv,
        figures/baseline_by_type.csv, data_processed/baseline_scores.parquet
Run from the repository root:  python analysis/03_baseline.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from metrics import all_metrics, bootstrap_ci, calibration_table, recall_at_top  # noqa: E402
from sklearn.metrics import average_precision_score  # noqa: E402

HOLDOUT_REGION = "West"   # agree this with the team before looking at test results
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

ev = pd.read_parquet(ROOT / "data_processed" / "events.parquet")


def fit(train: pd.DataFrame):
    """Rate per event type; types not seen in training get the overall rate."""
    rates = train.groupby("event_type")["high_damage"].mean()
    return rates, train["high_damage"].mean()


def predict(df: pd.DataFrame, rates, overall):
    return df["event_type"].map(rates).fillna(overall)


def evaluate(name: str, df: pd.DataFrame, score) -> dict:
    y = df["high_damage"].to_numpy()
    m = all_metrics(y, score.to_numpy())
    lo, hi = bootstrap_ci(y, score.to_numpy(), average_precision_score)
    rlo, rhi = bootstrap_ci(y, score.to_numpy(), recall_at_top)
    m.update(pr_auc_lo=lo, pr_auc_hi=hi, recall_top5_lo=rlo, recall_top5_hi=rhi)
    print(f"{name:<40} PR-AUC {m['pr_auc']:.3f} [{lo:.3f}, {hi:.3f}]   "
          f"recall@5% {m['recall_top5']:.3f} [{rlo:.3f}, {rhi:.3f}]   "
          f"prevalence {m['prevalence']:.3f}")
    return {"setting": name, **m}


results = []

# ---------------------------------------------------------- Main: time split
known = ev[ev["high_damage"].notna()]
train, tune, test = (known[known["split"] == s] for s in ["train", "tune", "test"])
rates, overall = fit(train)
for name, df in [("time split: tune 2020-21", tune), ("time split: test 2022-24", test)]:
    results.append(evaluate(name, df, predict(df, rates, overall)))

# ---------------------------------------------------------- Second test: held-out region
tr_r = train[train["region"] != HOLDOUT_REGION]
te_r = test[test["region"] == HOLDOUT_REGION]
rates_r, overall_r = fit(tr_r)
results.append(evaluate(f"region holdout: {HOLDOUT_REGION}, 2022-24", te_r,
                        predict(te_r, rates_r, overall_r)))

# ---------------------------------------------------------- Sensitivity: missing damage = 0
ev0 = ev.assign(high_damage=ev["high_damage"].fillna(0))
tr0, te0 = ev0[ev0["split"] == "train"], ev0[ev0["split"] == "test"]
rates0, overall0 = fit(tr0)
results.append(evaluate("sensitivity: missing as zero, test", te0,
                        predict(te0, rates0, overall0)))

res = pd.DataFrame(results)
res.to_csv(FIG / "baseline_results.csv", index=False)

# ---------------------------------------------------------- Diagnostics on the main test set
test_score = predict(test, rates, overall)
calibration_table(test["high_damage"], test_score).round(4).to_csv(FIG / "baseline_calibration.csv")

by_type = (test.assign(score=test_score)
           .groupby("event_type")
           .agg(events=("high_damage", "size"), observed=("high_damage", "mean"),
                predicted=("score", "mean"))
           .sort_values("events", ascending=False))
by_type.round(4).to_csv(FIG / "baseline_by_type.csv")
print("\nObserved vs predicted rate, 10 most common types in the test years:")
print(by_type.head(10).round(4).to_string())

# Scores for every event, so Nhu can compare models on identical rows
scores = ev[["event_id", "split", "region"]].copy()
scores["baseline_score"] = predict(ev, rates, overall)
scores.to_parquet(ROOT / "data_processed" / "baseline_scores.parquet", index=False)
print("\nSaved baseline_results.csv, baseline_calibration.csv, baseline_by_type.csv, "
      "baseline_scores.parquet")