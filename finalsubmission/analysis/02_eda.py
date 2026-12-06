"""Exploratory analysis of data_processed/events.parquet.

Uses TRAINING years only (2010-2019) for anything that could shape modelling
choices, so the tune and test years stay untouched. Missingness and reporting
checks over time use all years, because they describe the data, not the outcome model.

Output: figures/eda_*.png and figures/eda_tables.txt
Run from the repository root:  python analysis/02_eda.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

# Colours: fixed categorical order (blue, orange, aqua, yellow), muted grid
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
INK, MUTED = "#0b0b0b", "#52514e"
plt.rcParams.update({
    "figure.dpi": 150, "font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e5e0",
    "grid.linewidth": 0.6, "lines.linewidth": 2, "legend.frameon": False,
})

ev = pd.read_parquet(ROOT / "data_processed" / "events.parquet")
train = ev[ev["split"] == "train"]
known = train[train["high_damage"].notna()]          # training events with known damage
out = []


def table(title: str, df) -> None:
    text = df.to_string() if hasattr(df, "to_string") else str(df)
    out.append(f"\n## {title}\n{text}")
    print(f"\n## {title}\n{text}")


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG / f"eda_{name}.png", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------ 1. Class balance
table("Class balance (training years, known damage)",
      pd.Series({"events": len(known), "high_damage": int(known["high_damage"].sum()),
                 "rate": round(known["high_damage"].mean(), 4)}))

by_type = (known.groupby("event_type")["high_damage"]
           .agg(events="size", high="sum", rate="mean")
           .sort_values("high", ascending=False))
by_type["share_of_all_high"] = by_type["high"] / by_type["high"].sum()
by_type["cum_share"] = by_type["share_of_all_high"].cumsum()
table("High damage by event type (training)", by_type.head(20).round(4))

top = by_type.head(12).iloc[::-1]
fig, ax = plt.subplots(figsize=(6, 4))
ax.barh(top.index, top["rate"] * 100, color=C[0], height=0.6)
for y, (r, n) in enumerate(zip(top["rate"], top["events"])):
    ax.text(r * 100, y, f"  {r:.1%}  (n={n:,})", va="center", fontsize=7, color=MUTED)
ax.set_xlabel("High-damage rate (%)")
ax.set_title("High-damage rate by event type, 12 types with most high-damage events\n"
             "Training years 2010-2019, events with known damage", loc="left", fontsize=9)
ax.grid(axis="y", visible=False)
save(fig, "rate_by_type")

# ------------------------------------------------------------ 2. Missingness (all years)
status = pd.crosstab(ev["year"], ev["damage_status"], normalize="index")
table("Damage status share by year (all years)", status.round(3))
fig, ax = plt.subplots(figsize=(6, 3.2))
for i, s in enumerate(["zero", "missing", "positive"]):
    if s in status:
        ax.plot(status.index, status[s] * 100, color=C[i], marker="o", markersize=4, label=s)
ax.set_ylabel("Share of events (%)")
ax.set_title("Damage recorded as zero, missing or positive, by year", loc="left", fontsize=9)
ax.legend(loc="center left", ncol=3)
save(fig, "damage_status_by_year")

miss_type = (ev.groupby("event_type")["damage_status"]
             .value_counts(normalize=True).unstack(fill_value=0)
             .join(ev["event_type"].value_counts().rename("events"))
             .sort_values("events", ascending=False))
table("Damage status by event type (all years, 20 most common types)", miss_type.head(20).round(3))
table("Damage status by region (all years)",
      pd.crosstab(ev["region"], ev["damage_status"], normalize="index").round(3))

wfo = ev.groupby("wfo")["damage_status"].apply(lambda s: (s == "missing").mean())
table("Share of missing damage across forecast offices (all years)",
      wfo.describe(percentiles=[0.1, 0.5, 0.9]).round(3))
fig, ax = plt.subplots(figsize=(6, 3))
ax.hist(wfo * 100, bins=30, color=C[0], edgecolor="#fcfcfb", linewidth=1)
ax.set_xlabel("Share of events with missing damage (%)")
ax.set_ylabel("Forecast offices")
ax.set_title(f"Missing damage varies by reporting office ({len(wfo)} offices)",
             loc="left", fontsize=9)
save(fig, "missing_by_office")

# ------------------------------------------------------------ 3. Distributions (training)
pos = known.loc[known["damage_2024"] > 0, "damage_2024"]
fig, ax = plt.subplots(figsize=(6, 3))
ax.hist(np.log10(pos), bins=50, color=C[0], edgecolor="#fcfcfb", linewidth=0.5)
ax.axvline(5, color=INK, linewidth=1, linestyle="--")
ax.annotate("$100k threshold", (5, ax.get_ylim()[1] * 0.9), xytext=(4, 0),
            textcoords="offset points", fontsize=8, color=INK)
ax.set_xticks(range(0, 11))
ax.set_xticklabels([f"$10^{k}$" for k in range(0, 11)])
ax.set_xlabel("Property damage, 2024 dollars (log scale)")
ax.set_ylabel("Events")
ax.set_title("Positive damage is heavily skewed (training years)", loc="left", fontsize=9)
save(fig, "damage_distribution")

table("Numeric predictors (training): summary",
      train[["duration_hours", "magnitude", "tor_length", "tor_width",
             "pop_county", "pop_state"]].describe(percentiles=[0.5, 0.9, 0.99]).T.round(2))
table("Missing share of predictors (training)",
      train[["duration_hours", "magnitude", "magnitude_type", "flood_cause", "tor_f_scale",
             "begin_lat", "pop_county", "pop_state"]].isna().mean().round(3))

# ------------------------------------------------------------ 4. Subgroups (training)
for col in ["region", "season", "cz_type"]:
    table(f"High-damage rate by {col} (training)",
          known.groupby(col)["high_damage"].agg(events="size", rate="mean").round(4))

coded = pd.crosstab(train["event_type"], train["cz_type"], normalize="index")
table("County- vs zone-coded share by event type (training, 15 most common)",
      coded.loc[train["event_type"].value_counts().index[:15]].round(3))

# ------------------------------------------------------------ 5. Stability over time and place
# Rate by year uses all years with known damage: it describes reporting drift.
rate_year = ev[ev["high_damage"].notna()].groupby(["year", "region"])["high_damage"].mean().unstack()
fig, ax = plt.subplots(figsize=(6, 3.2))
for i, r in enumerate(["Northeast", "Midwest", "South", "West"]):
    if r in rate_year:
        ax.plot(rate_year.index, rate_year[r] * 100, color=C[i], marker="o", markersize=3, label=r)
ax.axvspan(2019.5, 2024.5, color="#e6e5e0", alpha=0.5, linewidth=0)
ax.text(2020, ax.get_ylim()[1] * 0.95, "tune + test years", fontsize=7, color=MUTED, va="top")
ax.set_ylabel("High-damage rate (%)")
ax.set_title("High-damage rate by year and Census region (events with known damage)",
             loc="left", fontsize=9)
ax.legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.15))
save(fig, "rate_by_year_region")

top8 = by_type.index[:8]
stab = (known[known["event_type"].isin(top8)]
        .groupby(["event_type", "region"])["high_damage"].mean().unstack().round(4))
table("High-damage rate by event type x region (training, top 8 types)", stab)

# ------------------------------------------------------------ 6. Leakage check: EF rating
tor = known[known["event_type"] == "Tornado"]
ef = tor.groupby(tor["tor_f_scale"].fillna("missing"))["high_damage"].agg(events="size", rate="mean")
table("Tornado high-damage rate by EF rating (training) - leakage check", ef.round(4))

(FIG / "eda_tables.txt").write_text("# EDA tables (analysis/02_eda.py)\n" + "\n".join(out) + "\n")
print(f"\nSaved {len(list(FIG.glob('eda_*.png')))} figures and eda_tables.txt to figures/")