"""Build the analysis-ready event table from the raw downloads.

Input : data_raw/  (created by get_data.py)
Output: data_processed/events.parquet
        data_processed/data_dictionary.md
        data_processed/cleaning_log.txt

Run from the repository root:  python analysis/01_clean.py
"""
import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from damage import parse_damage  # noqa: E402

RAW = ROOT / "data_raw"
OUT = ROOT / "data_processed"
OUT.mkdir(exist_ok=True)

THRESHOLD = 100_000          # outcome: property damage >= US$100,000 (2024 dollars)
BASE_YEAR = 2024             # price basis
REGION_NAMES = {1: "Northeast", 2: "Midwest", 3: "South", 4: "West"}  # Census regions

log_lines = []


def log(msg: str) -> None:
    print(msg)
    log_lines.append(msg)


# ---------------------------------------------------------------- 1. NOAA events
NOAA_COLS = [
    "EVENT_ID", "EPISODE_ID", "STATE", "STATE_FIPS", "YEAR", "EVENT_TYPE",
    "CZ_TYPE", "CZ_FIPS", "CZ_NAME", "WFO", "BEGIN_DATE_TIME", "END_DATE_TIME",
    "DAMAGE_PROPERTY", "MAGNITUDE", "MAGNITUDE_TYPE", "FLOOD_CAUSE",
    "TOR_F_SCALE", "TOR_LENGTH", "TOR_WIDTH", "BEGIN_LAT", "BEGIN_LON",
]
files = sorted(glob.glob(str(RAW / "noaa" / "StormEvents_details-*.csv.gz")))
if len(files) != 15:
    sys.exit(f"Expected 15 NOAA files, found {len(files)}. Run get_data.py first.")

ev = pd.concat(
    (pd.read_csv(f, usecols=NOAA_COLS, dtype={"DAMAGE_PROPERTY": str}, low_memory=False)
     for f in files),
    ignore_index=True,
)
log(f"Raw NOAA rows (15 files, 2010-2024): {len(ev):,}")

# Duplicates: one row per EVENT_ID
n_dup = ev.duplicated("EVENT_ID").sum()
ev = ev.drop_duplicates("EVENT_ID")
log(f"Duplicate EVENT_IDs removed: {n_dup:,}")

# ---------------------------------------------------------------- 2. Inclusion rules
# Census state table gives the 50 states + DC and their region codes.
c19 = pd.read_csv(RAW / "census" / "co-est2019-alldata.csv", encoding="latin-1")
c24 = pd.read_csv(RAW / "census" / "co-est2024-alldata.csv", encoding="latin-1")
states = c19.loc[c19["SUMLEV"] == 40, ["STATE", "STNAME", "REGION"]].rename(
    columns={"STATE": "STATE_FIPS"})
states["REGION"] = pd.to_numeric(states["REGION"]).map(REGION_NAMES)

n0 = len(ev)
ev = ev[ev["CZ_TYPE"].isin(["C", "Z"])]
log(f"Excluded marine events (CZ_TYPE = M): {n0 - len(ev):,}")

n0 = len(ev)
ev = ev[ev["STATE_FIPS"].isin(states["STATE_FIPS"])]
log(f"Excluded events outside the 50 states + DC (territories, other areas): {n0 - len(ev):,}")
ev = ev.merge(states[["STATE_FIPS", "REGION"]], on="STATE_FIPS", how="left")

# ---------------------------------------------------------------- 3. Damage and outcome
lookup = {v: parse_damage(v) for v in ev["DAMAGE_PROPERTY"].dropna().unique()}
ev["damage_nominal"] = ev["DAMAGE_PROPERTY"].map(lookup)          # NaN = missing/unreadable

cpi = pd.read_csv(RAW / "CPIAUCSL.csv")
cpi.columns = ["date", "cpi"]
cpi["year"] = pd.to_datetime(cpi["date"]).dt.year
cpi_year = cpi.groupby("year")["cpi"].mean()
ev["cpi_factor"] = cpi_year[BASE_YEAR] / ev["YEAR"].map(cpi_year)
ev["damage_2024"] = ev["damage_nominal"] * ev["cpi_factor"]

ev["damage_status"] = np.select(
    [ev["damage_nominal"].isna(), ev["damage_nominal"] == 0],
    ["missing", "zero"], default="positive")
# Outcome stays NaN when damage is missing; the sensitivity analysis decides how to treat it.
ev["high_damage"] = np.where(ev["damage_nominal"].isna(), np.nan,
                             (ev["damage_2024"] >= THRESHOLD).astype(float))

log("Damage status: " + ", ".join(
    f"{k} {v:,} ({v / len(ev):.1%})" for k, v in ev["damage_status"].value_counts().items()))
log(f"High damage (>= ${THRESHOLD:,}, {BASE_YEAR} dollars): {int(ev['high_damage'].sum()):,}")
log(f"High damage in nominal dollars (for comparison): {int((ev['damage_nominal'] >= THRESHOLD).sum()):,}")

# ---------------------------------------------------------------- 4. Timing and duration
fmt = "%d-%b-%y %H:%M:%S"
begin = pd.to_datetime(ev["BEGIN_DATE_TIME"], format=fmt, errors="coerce")
end = pd.to_datetime(ev["END_DATE_TIME"], format=fmt, errors="coerce")
ev["month"] = begin.dt.month
ev["season"] = ev["month"].map({12: "winter", 1: "winter", 2: "winter",
                                3: "spring", 4: "spring", 5: "spring",
                                6: "summer", 7: "summer", 8: "summer"}).fillna("autumn")
ev["begin_hour"] = begin.dt.hour
ev["duration_hours"] = (end - begin).dt.total_seconds() / 3600
n_bad = (ev["duration_hours"] < 0).sum()
ev.loc[ev["duration_hours"] < 0, "duration_hours"] = np.nan
log(f"Negative durations set to missing: {n_bad:,}")
log(f"Unparseable begin times: {begin.isna().sum():,}")

# ---------------------------------------------------------------- 5. Population (exposure)
def county_long(df: pd.DataFrame, years) -> pd.DataFrame:
    d = df[df["SUMLEV"] == 50]
    d = d.assign(fips=d["STATE"] * 1000 + d["COUNTY"])
    long = d.melt(id_vars="fips", value_vars=[f"POPESTIMATE{y}" for y in years],
                  var_name="YEAR", value_name="pop_county")
    long["YEAR"] = long["YEAR"].str[-4:].astype(int)
    return long

def state_long(df: pd.DataFrame, years) -> pd.DataFrame:
    d = df[df["SUMLEV"] == 40]
    long = d.melt(id_vars="STATE", value_vars=[f"POPESTIMATE{y}" for y in years],
                  var_name="YEAR", value_name="pop_state")
    long["YEAR"] = long["YEAR"].str[-4:].astype(int)
    return long.rename(columns={"STATE": "STATE_FIPS"})

pop_c = pd.concat([county_long(c19, range(2010, 2020)), county_long(c24, range(2020, 2025))])
pop_s = pd.concat([state_long(c19, range(2010, 2020)), state_long(c24, range(2020, 2025))])

# County population only exists for county-coded events (CZ_TYPE = C).
# Zone-coded events (CZ_TYPE = Z) use NWS forecast zones, which are not counties.
ev["fips"] = np.where(ev["CZ_TYPE"] == "C", ev["STATE_FIPS"] * 1000 + ev["CZ_FIPS"], np.nan)
ev = ev.merge(pop_c, on=["fips", "YEAR"], how="left")
ev = ev.merge(pop_s, on=["STATE_FIPS", "YEAR"], how="left")
is_c = ev["CZ_TYPE"] == "C"
log(f"County-coded events: {is_c.sum():,}; zone-coded events: {(~is_c).sum():,}")
log(f"County-coded events with no population match: {(is_c & ev['pop_county'].isna()).sum():,}")
ev["log_pop_county"] = np.log1p(ev["pop_county"])
ev["log_pop_state"] = np.log1p(ev["pop_state"])

# ---------------------------------------------------------------- 6. Split (fixed before modelling)
ev["split"] = pd.cut(ev["YEAR"], bins=[2009, 2019, 2021, 2024],
                     labels=["train", "tune", "test"]).astype(str)

# ---------------------------------------------------------------- 7. Save
out = ev.rename(columns=str.lower)[[
    "event_id", "episode_id", "year", "month", "season", "begin_hour", "duration_hours",
    "state", "state_fips", "region", "wfo", "cz_type", "cz_fips", "cz_name",
    "event_type", "magnitude", "magnitude_type", "flood_cause",
    "tor_f_scale", "tor_length", "tor_width", "begin_lat", "begin_lon",
    "pop_county", "pop_state", "log_pop_county", "log_pop_state",
    "damage_property", "damage_nominal", "cpi_factor", "damage_2024", "damage_status",
    "high_damage", "split",
]]
out.to_parquet(OUT / "events.parquet", index=False)
log(f"Final rows: {len(out):,}; columns: {out.shape[1]}")
log("Rows by split: " + ", ".join(f"{k} {v:,}" for k, v in out["split"].value_counts().items()))
(OUT / "cleaning_log.txt").write_text("\n".join(log_lines) + "\n")

DICT = {
    "event_id": "NOAA event ID (unit of observation)",
    "episode_id": "NOAA episode ID; one storm episode can contain several events",
    "year": "Year the event began",
    "month": "Month the event began (1-12)",
    "season": "winter (Dec-Feb), spring, summer, autumn",
    "begin_hour": "Local hour the event began (0-23)",
    "duration_hours": "End time minus begin time, in hours; negative values set to missing",
    "state": "State name", "state_fips": "State FIPS code",
    "region": "Census region: Northeast, Midwest, South, West",
    "wfo": "NWS forecast office that reported the event",
    "cz_type": "C = county-coded, Z = NWS forecast zone",
    "cz_fips": "County FIPS (if C) or zone number (if Z)", "cz_name": "County or zone name",
    "event_type": "NOAA event type (e.g. Hail, Tornado, Flash Flood)",
    "magnitude": "Wind speed (knots) or hail size (inches); missing for most other types",
    "magnitude_type": "How wind magnitude was measured or estimated",
    "flood_cause": "Cause of flooding (flood events only)",
    "tor_f_scale": "Tornado EF rating. LEAKAGE RISK: assigned from damage surveys",
    "tor_length": "Tornado path length (miles)", "tor_width": "Tornado path width (yards)",
    "begin_lat": "Latitude where the event began", "begin_lon": "Longitude where the event began",
    "pop_county": "Census county population in that year (county-coded events only)",
    "pop_state": "Census state population in that year",
    "log_pop_county": "log(1 + pop_county)", "log_pop_state": "log(1 + pop_state)",
    "damage_property": "Original NOAA damage string (e.g. '10.00K'). Do not use as a predictor",
    "damage_nominal": "Property damage in dollars of the event year; missing if blank or unreadable",
    "cpi_factor": f"CPI-U {BASE_YEAR} annual average / CPI-U event-year annual average",
    "damage_2024": f"damage_nominal x cpi_factor ({BASE_YEAR} dollars)",
    "damage_status": "missing, zero, or positive",
    "high_damage": f"OUTCOME: 1 if damage_2024 >= {THRESHOLD:,}, 0 if below, missing if damage missing",
    "split": "train (2010-2019), tune (2020-2021), test (2022-2024)",
}
lines = ["# Data dictionary: data_processed/events.parquet", "",
         "One row per NOAA storm event, 50 states + DC, 2010-2024.",
         "Created by analysis/01_clean.py. Excluded as predictors: narratives, deaths, "
         "injuries, crop damage (recorded with or after the damage).", "",
         "| Column | Type | Missing | Description |", "|---|---|---|---|"]
for col in out.columns:
    lines.append(f"| {col} | {out[col].dtype} | {out[col].isna().mean():.1%} | {DICT[col]} |")
(OUT / "data_dictionary.md").write_text("\n".join(lines) + "\n")
print("Saved events.parquet, data_dictionary.md, cleaning_log.txt")