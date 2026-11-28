"""Train and score storm models using the approved temporal splits."""

import inspect
import json
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text

from metrics import SEED, all_metrics

ROOT = Path(__file__).resolve().parents[1]
HOLDOUT = "West"
CATEGORICAL = ["event_type", "region", "season"]
NUMERIC = ["begin_hour", "duration_hours", "magnitude", "log_pop_county", "log_pop_state"]
GRIDS = {
    "lasso": [{"C": c} for c in (0.001, 0.01, 0.1, 1.0)],
    "random_forest": [
        {"max_depth": 12, "min_samples_leaf": 50},
        {"max_depth": 18, "min_samples_leaf": 25},
        {"max_depth": 24, "min_samples_leaf": 10},
    ],
}


def features(frame, encoder, *, lasso, fit):
    """Add sparse magnitude interactions to the Lasso design matrix."""
    data = frame.copy()
    data["event_type_region"] = data["event_type"].str.cat(data["region"], sep=" / ")
    matrix = encoder.fit_transform(data) if fit else encoder.transform(data)
    matrix = sparse.csr_matrix(matrix)
    names = encoder.get_feature_names_out().tolist()
    if lasso:
        magnitude = matrix[:, names.index("numeric__magnitude")].toarray()
        interaction_columns = [i for i, name in enumerate(names)
                               if name.startswith(("category__event_type_", "category__region_"))]
        interactions = matrix[:, interaction_columns].multiply(magnitude)
        matrix = sparse.hstack([matrix, interactions], format="csr")
        names.extend(f"{names[i]} × magnitude" for i in interaction_columns)
    return matrix, names


def make_encoder(lasso, include_ef, use_region=True):
    # In the West hold-out, "region" and "event_type / region" are never seen
    # for West events (one-hot encodes them as all zeros), so they are dropped
    # and the model must rely on plain event_type, which transfers to an
    # unseen region.
    categories = [c for c in CATEGORICAL if use_region or c != "region"]
    if lasso and use_region:
        categories.append("event_type_region")
    if include_ef:
        categories.append("tor_f_scale")
    numeric = SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)
    if lasso:
        numeric = make_pipeline(numeric, StandardScaler())
    return ColumnTransformer(
        [("category", OneHotEncoder(handle_unknown="ignore"), categories),
         ("numeric", numeric, NUMERIC)],
        sparse_threshold=1.0,
    )


def make_model(kind, params):
    if kind == "lasso":
        # Older supported sklearn versions configure L1 through penalty.
        penalty = inspect.signature(LogisticRegression).parameters["penalty"]
        options = {"l1_ratio": 1.0} if penalty.default == "deprecated" else {"penalty": "l1"}
        return LogisticRegression(
            solver="saga", tol=0.002, max_iter=500, random_state=SEED, **options, **params
        )
    return RandomForestClassifier(
        n_estimators=100, random_state=SEED, n_jobs=min(4, os.cpu_count() or 1), **params
    )


def fit_score(kind, scenario, train, tune, score, candidates):
    lasso = kind == "lasso"
    encoder = make_encoder(
        lasso,
        include_ef=scenario == "with_ef",
        use_region=scenario != "west_holdout",
    )
    x_train, names = features(train, encoder, lasso=lasso, fit=True)
    x_tune, _ = features(tune, encoder, lasso=lasso, fit=False)
    y_train = train["label"].to_numpy()
    y_tune = tune["label"].to_numpy()
    results = []
    best_key = (-1.0, -1.0)
    for params in candidates:
        print(f"{kind} {scenario}: fitting {params}", flush=True)
        model = make_model(kind, params)
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            model.fit(x_train, y_train)
        metrics = all_metrics(y_tune, model.predict_proba(x_tune)[:, 1])
        results.append({"scenario": scenario, "parameters": json.dumps(params), **metrics})
        key = (metrics["recall_top5"], metrics["pr_auc"])
        if key > best_key:
            best_key, best_model, best_params = key, model, params
    for result in results:
        result["selected"] = result["parameters"] == json.dumps(best_params)

    # Test rows enter only here, after the candidate has been selected.
    x_score, _ = features(score, encoder, lasso=lasso, fit=False)
    scores = score[["event_id", "split", "region"]].copy()
    scores["scenario"] = scenario
    scores["score"] = best_model.predict_proba(x_score)[:, 1]
    return results, scores, best_params, best_model, names, x_train


def run(kind):
    ev = pd.read_parquet(
        ROOT / "data_processed" / "events.parquet",
        columns=["event_id", "split", "high_damage", "tor_f_scale", *CATEGORICAL, *NUMERIC],
    )
    # Arrow string and pandas category missing sentinels vary by pandas version.
    ev["tor_f_scale"] = ev["tor_f_scale"].astype("object").fillna("not_recorded")
    known = ev[ev["high_damage"].notna()].assign(label=lambda d: d["high_damage"].astype(int))
    zero = ev.assign(label=lambda d: d["high_damage"].fillna(0).astype(int))
    configs = [
        ("main", known, known),
        ("west_holdout", known[known["region"] != HOLDOUT], known[known["region"] == HOLDOUT]),
        ("with_ef", known, known),
        ("missing_as_zero", zero, zero),
    ]
    tuning, predictions = [], []
    for scenario, fitting, scoring in configs:
        train = fitting[fitting["split"] == "train"]
        tune = fitting[fitting["split"] == "tune"]
        score = scoring[scoring["split"].isin(["tune", "test"])]
        candidates = GRIDS[kind] if scenario in {"main", "west_holdout"} else [main_params]
        rows, scores, params, model, names, x_train = fit_score(
            kind, scenario, train, tune, score, candidates
        )
        tuning.extend(rows)
        predictions.append(scores)
        if scenario == "main":
            main_params = params
            if kind == "lasso":
                effects = pd.DataFrame({"feature": names, "coefficient": model.coef_[0]})
                interpretation = effects.loc[effects["coefficient"].ne(0)].sort_values(
                    "coefficient", key=lambda coef: coef.abs(), ascending=False
                )
            else:
                cart = DecisionTreeClassifier(max_depth=3, min_samples_leaf=500, random_state=SEED)
                cart.fit(x_train, train["label"])
                interpretation = export_text(cart, feature_names=names, show_weights=True)
        del x_train

    processed = ROOT / "data_processed"
    figures = ROOT / "figures"
    pd.concat(predictions, ignore_index=True).to_parquet(processed / f"{kind}_scores.parquet", index=False)
    pd.DataFrame(tuning).to_csv(figures / f"{kind}_tuning.csv", index=False)
    if kind == "lasso":
        interpretation.to_csv(figures / "lasso_coefficients.csv", index=False)
    else:
        (figures / "cart_rules.txt").write_text(interpretation, encoding="utf-8")