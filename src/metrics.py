"""Shared evaluation metrics, so every model is scored the same way.

All functions take y (0/1 array) and score (higher = more likely high damage).
"""
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

SEED = 2026


def recall_at_top(y, score, frac=0.05, seed=SEED):
    """Share of all high-damage events found in the top `frac` of ranked events.

    Ties in score are broken at random (fixed seed), which matters for the
    baseline because every event of the same type gets the same score.
    """
    y, score = np.asarray(y), np.asarray(score)
    k = int(np.ceil(frac * len(y)))
    tiebreak = np.random.default_rng(seed).random(len(y))
    top = np.lexsort((tiebreak, -score))[:k]
    return y[top].sum() / y.sum()


def precision_at_top(y, score, frac=0.05, seed=SEED):
    y, score = np.asarray(y), np.asarray(score)
    k = int(np.ceil(frac * len(y)))
    tiebreak = np.random.default_rng(seed).random(len(y))
    top = np.lexsort((tiebreak, -score))[:k]
    return y[top].mean()


def brier(y, prob):
    return float(np.mean((np.asarray(prob) - np.asarray(y)) ** 2))


def all_metrics(y, score):
    return {
        "events": len(y),
        "positives": int(np.sum(y)),
        "prevalence": float(np.mean(y)),
        "pr_auc": average_precision_score(y, score),
        "roc_auc": roc_auc_score(y, score),
        "recall_top5": recall_at_top(y, score),
        "precision_top5": precision_at_top(y, score),
        "brier": brier(y, score),
    }


def bootstrap_ci(y, score, metric, n_boot=500, seed=SEED, alpha=0.05):
    """Percentile bootstrap interval, resampling events with replacement."""
    y, score = np.asarray(y), np.asarray(score)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        i = rng.integers(0, len(y), len(y))
        if y[i].sum() == 0:
            continue
        vals.append(metric(y[i], score[i]))
    return np.quantile(vals, [alpha / 2, 1 - alpha / 2])


def calibration_table(y, prob, bins=10):
    """Observed vs mean predicted rate within quantile bins of the prediction."""
    import pandas as pd
    df = pd.DataFrame({"y": y, "p": prob})
    df["bin"] = pd.qcut(df["p"].rank(method="first"), bins, labels=False)
    return df.groupby("bin").agg(events=("y", "size"), predicted=("p", "mean"),
                                 observed=("y", "mean"))