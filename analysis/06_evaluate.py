"""Evaluate frozen predictions, using paired storm-episode bootstrap intervals."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from metrics import SEED, all_metrics

OUT = ROOT / "figures"
DATA = ROOT / "data_processed"
events = pd.read_parquet(DATA / "events.parquet")
scores = {m: pd.read_parquet(DATA / f"{m}_scores.parquet") for m in ("lasso", "random_forest")}
rows, groups, calibration, west_types = [], [], [], []
for case in ("main", "west_holdout", "with_ef", "missing_as_zero"):
    eligible = events if case == "missing_as_zero" else events.dropna(subset=["high_damage"])
    train = eligible.loc[eligible.split == "train"]
    test = eligible.loc[eligible.split == "test"].copy()
    if case == "west_holdout":
        train = train.loc[train.region != "West"]
        test = test.loc[test.region == "West"]
    train_y = train.high_damage.fillna(0)
    rates = train_y.groupby(train.event_type).mean()
    test["baseline"] = test.event_type.map(rates).fillna(train_y.mean())
    for model, table in scores.items():
        selected = table.loc[(table.scenario == case) & (table.split == "test")]
        assert selected.event_id.is_unique and set(selected.event_id) == set(test.event_id)
        test[model] = test.event_id.map(selected.set_index("event_id").score)
    y = test.high_damage.fillna(0).to_numpy()
    ties = np.random.default_rng(SEED).random(len(y))
    cluster, episodes = pd.factorize(test.episode_id)
    assert cluster.min() >= 0
    for model in ("baseline", *scores):
        prob = test[model].to_numpy()
        metrics = all_metrics(y, prob)
        order = np.lexsort((ties, -prob))
        sorted_y = y[order]
        ends = np.r_[np.flatnonzero(np.diff(prob[order])), len(y)-1]
        k = int(np.ceil(.05*len(y)))
        hits = int(sorted_y[:k].sum())
        # Identical cluster draws across models preserve pairing in differences.
        rng = np.random.default_rng(SEED)
        draws = []
        for _ in range(500):
            counts = np.bincount(rng.integers(len(episodes), size=len(episodes)), minlength=len(episodes))
            w = counts[cluster[order]]
            n = np.cumsum(w)
            pos = np.cumsum(w*sorted_y)
            if pos[-1] == 0:
                continue
            budget = int(np.ceil(.05*n[-1]))
            j = np.searchsorted(n, budget)
            found = pos[j] - (n[j]-budget)*sorted_y[j]
            precision = np.divide(pos[ends], n[ends], out=np.zeros(len(ends)), where=n[ends]>0)
            ap = np.dot(np.diff(np.r_[0,pos[ends]]) / pos[-1], precision)
            draws.append((found/pos[-1], ap))
        draws = np.asarray(draws)
        if model == "baseline":
            reference = draws
        for i, metric in enumerate(("recall_top5","pr_auc")):
            metrics[metric+"_lo"], metrics[metric+"_hi"] = np.quantile(draws[:,i],[.025,.975])
            metrics[metric+"_gain_lo"], metrics[metric+"_gain_hi"] = np.quantile((draws-reference)[:,i],[.025,.975])
        rows.append(dict(scenario=case,model=model,shortlist=k,hits=hits,**metrics))
        if case == "main":
            chosen = np.zeros(len(y),dtype=bool)
            chosen[order[:k]] = True
            diag = test.assign(label=y,chosen=chosen,found=chosen*y,prob=prob)
            for field in ("event_type","region"):
                tab = diag.groupby(field).agg(events=("label","size"),positive=("label","sum"),shortlist=("chosen","sum"),found=("found","sum"),observed=("label","mean"),predicted=("prob","mean"))
                groups.append(tab.rename_axis("group").reset_index().assign(field=field,model=model))
            # Fixed probability bands keep tied forecasts together.
            band = pd.cut(prob,[-.001,.01,.025,.05,.1,.2,.4,1],include_lowest=True)
            tab = diag.groupby(band,observed=True).agg(events=("label","size"),observed=("label","mean"),predicted=("prob","mean"))
            calibration.append(tab.rename_axis("band").reset_index().assign(model=model))
        if case == "west_holdout":
            # Which hazards each method reaches in the held-out West (same shortlist as hits above).
            chosen = np.zeros(len(y),dtype=bool)
            chosen[order[:k]] = True
            tab = (test.assign(label=y,chosen=chosen,found=chosen*y)
                   .groupby("event_type").agg(events=("label","size"),positive=("label","sum"),
                                               shortlist=("chosen","sum"),found=("found","sum")))
            west_types.append(tab.rename_axis("group").reset_index().assign(model=model))
    print(case,flush=True)
pd.DataFrame(rows).to_csv(OUT/"final-results.csv",index=False)
pd.concat(groups).to_csv(OUT/"final-subgroups.csv",index=False)
pd.concat(calibration).to_csv(OUT/"final-calibration.csv",index=False)
pd.concat(west_types).to_csv(OUT/"west-by-type.csv",index=False)

# Render the figures used by the report and presentation.
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
results = pd.DataFrame(rows)
names = ["Event-type baseline", "Lasso logistic", "Random forest"]
colors = ["#657687", "#177BB1", "#007D68"]
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
for case in ("main", "west_holdout"):
    fig, ax = plt.subplots(figsize=(7.7, 3.1), layout="constrained")
    for i, row in enumerate(results[results.scenario == case].itertuples()):
        x = 100*row.recall_top5
        ax.errorbar(x, 2-i, xerr=[[x-100*row.recall_top5_lo],[100*row.recall_top5_hi-x]],
                    fmt="o", capsize=5, lw=2.5, color=colors[i])
        ax.text(100*row.recall_top5_hi+1,2-i,f"{x:.1f}%",va="center")
    ax.set(yticks=[2,1,0],yticklabels=names,ylim=(-.55,2.55),xlim=(0,60),
           xlabel="High-loss events found in the top 5% (%)")
    ax.grid(axis="x",alpha=.2)
    fig.savefig(OUT/f"test-{case}.png",dpi=180)
    plt.close(fig)
fig, ax = plt.subplots(figsize=(7.7,3.1),layout="constrained")
for (model,tab),name,color in zip(pd.concat(calibration).groupby("model",sort=False),names,colors):
    ax.plot(tab.predicted,tab.observed,"o-",label=name,color=color)
ax.plot([0,.8],[0,.8],"--",color="#999999",label="Perfect calibration")
ax.set(xlabel="Mean predicted probability",ylabel="Observed high-loss rate",xlim=(0,.8),ylim=(0,.8))
ax.legend(frameon=False,fontsize=9)
fig.savefig(OUT/"test-calibration.png",dpi=180)
plt.close(fig)