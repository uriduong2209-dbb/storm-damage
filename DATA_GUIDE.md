# Data, EDA and baseline report


## Summary

Three steps turned 965,331 raw NOAA storm reports into a clean table of 924,753 events and a baseline that catches 36% of high-damage events in its top 5%. 

| Step | Script | What it produced | Headline |
| --- | --- | --- | --- |
| 1. Cleaning | `analysis/01_clean.py` | `events.parquet` (924,753 rows × 34 columns), data dictionary, cleaning log | 26,841 high-damage events = 3.6% of events with known damage |
| 2. Exploratory analysis | `analysis/02_eda.py` | 5 figures, `eda_tables.txt` | Tornado EF rating leaks the outcome; high damage gets rarer over time |
| 3. Baseline | `analysis/03_baseline.py` | Baseline metrics, calibration, per-event scores | Test years 2022–24: PR-AUC 0.123, recall in top 5% = 0.357 |


## Data sources

All three sources are public U.S. government data, downloaded by `get_data.py` on 17 Nov 2026 with no account or key.

| Source | Publisher | What we take | Files | Link |
| --- | --- | --- | --- | --- |
| Storm Events Database, "details" bulk CSVs | NOAA National Centers for Environmental Information (NCEI) | One row per reported storm event: type, time, place, magnitude, damage | 15 files, `StormEvents_details-ftp_v1.0_dYYYY_cYYYYMMDD.csv.gz`, 2010–2024 | [NCEI bulk files](https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/) |
| County population estimates, 2010–2019 | U.S. Census Bureau | Yearly county and state population | `co-est2019-alldata.csv` | [Census population estimates](https://www2.census.gov/programs-surveys/popest/datasets/) |
| County population estimates, 2020–2024 | U.S. Census Bureau | Same, for 2020–2024 | `co-est2024-alldata.csv` | [Census population estimates](https://www2.census.gov/programs-surveys/popest/datasets/) |
| CPI-U (series CPIAUCSL) | Bureau of Labor Statistics, via FRED (Federal Reserve Bank of St. Louis) | Monthly *consumer price index*, to adjust damage for inflation | `CPIAUCSL.csv` | [FRED CPIAUCSL](https://fred.stlouisfed.org/series/CPIAUCSL) |

## Step 1: Cleaning

Cleaning kept 924,753 of 965,331 events and labelled 26,841 of them high damage, using rules fixed before any modelling.

Run: `python analysis/01_clean.py` (needs `data_raw/` from `get_data.py`).

### Rules

| # | Rule | Reason | Effect |
| --- | --- | --- | --- |
| 1 | Read 21 columns from each of the 15 NOAA files and stack them | Narratives, deaths, injuries and crop damage are recorded with or after the damage, so they are never loaded as predictors | 965,331 rows |
| 2 | Keep one row per `EVENT_ID` | The *unit of observation* is one reported storm event | 0 duplicates found |
| 3 | Keep the 50 states + DC (state codes in the Census state list) | Marine areas and territories have no county population or Census region | 40,578 dropped (marine areas such as the Gulf of Mexico; Puerto Rico, Guam, Virgin Islands) |
| 4 | Parse `DAMAGE_PROPERTY` text into dollars: H ×100, K ×1,000, M ×1,000,000, B ×1,000,000,000. Blank, unreadable or a bare suffix ("K") → missing | Missing must stay separate from $0: the proposal compares "missing dropped" with "missing counted as 0" | 58.5% zero, 22.2% positive, 19.3% missing |
| 5 | Convert to 2024 dollars: damage × `cpi_factor`, where `cpi_factor` = CPI 2024 annual average ÷ CPI annual average of the event year | A fixed $100,000 threshold must mean the same amount of damage in every year (*nominal vs real dollars*) | 2015 factor = 313.698 ÷ 237.002 = 1.324 |
| 6 | Outcome `high_damage` = 1 if damage in 2024 dollars ≥ $100,000; 0 if below; blank if damage missing | Threshold fixed in the proposal | 26,841 high damage (25,299 in nominal dollars) |
| 7 | Parse start and end times (format DD-MON-YY HH:MM:SS); derive month, season, start hour, duration in hours | Facts known as soon as the event is reported | 0 unreadable times, 0 negative durations |
| 8 | Join county population by county code and year (county-coded events); state population by state and year (all events) | *Exposure*: more people nearby means more property that can be damaged | 553,395 county-coded events, 1,162 without a population match; 371,358 *zone-coded* events get state population only |
| 9 | Add `split` by year: train 2010–19, tune 2020–21, test 2022–24 | A *time split* mimics predicting future years; everyone uses the same split | 603,893 / 115,725 / 205,135 |

### Outputs

- `data_processed/events.parquet`: the clean table, 924,753 rows × 34 columns, 25 MB (*Parquet* format).
- `data_processed/data_dictionary.md`: each column's type, % missing and meaning, generated from the data.
- `data_processed/cleaning_log.txt`: the counts in the table above.

### Limitations

- **Zone-coded events (40%)** such as winter storms, high wind, heat and drought are reported by NWS forecast zone, which is not a county, so exposure is measured only at state level.
- **Census break in 2020:** the two vintages come from different censuses, so county populations can jump slightly between 2019 and 2020.
- **Damage figures are estimates** made by NWS forecast offices, with practices that vary by office and year (see Step 2).
- **1,162 county events** did not match a Census county. Likely causes are county code changes (for example Connecticut and Alaska); not yet checked event by event.

## Field reference

### Raw NOAA fields (21 read by `01_clean.py`)

| Field | Meaning | Example |
| --- | --- | --- |
| EVENT\_ID | NOAA's unique ID for one event | 607148 |
| EPISODE\_ID | ID of the storm *episode*; one episode can produce many events | (one per storm system) |
| STATE | State name, or a marine area name | TENNESSEE |
| STATE\_FIPS | State *FIPS code*; marine areas and territories have their own codes | 47 |
| YEAR | Year the event began | 2015 |
| EVENT\_TYPE | One of 54 NOAA event categories (Hail, Tornado, Flash Flood, ...) | Tornado |
| CZ\_TYPE | Location coding: C = county, Z = *NWS forecast zone*, M = marine zone | C |
| CZ\_FIPS | County FIPS code (if C) or zone number (if Z) | 99 |
| CZ\_NAME | County or zone name | LAWRENCE |
| WFO | *Weather Forecast Office* that reported the event | OHX (Nashville) |
| BEGIN\_DATE\_TIME / END\_DATE\_TIME | Start and end, local time, DD-MON-YY HH:MM:SS | 23-DEC-15 19:23:00 |
| DAMAGE\_PROPERTY | Estimated property damage as text: H hundred, K thousand, M million, B billion; blank = not recorded | 2.00M |
| MAGNITUDE | Wind speed in *knots* (wind events) or hail diameter in inches (hail) | 0.88 (hail event) |
| MAGNITUDE\_TYPE | How wind was measured: EG estimated gust, ES estimated sustained, MG measured gust, MS measured sustained | EG |
| FLOOD\_CAUSE | Cause of flooding (flood events only), e.g. heavy rain | Heavy Rain |
| TOR\_F\_SCALE | Tornado *EF rating*, EF0–EF5 or EFU | EF2 |
| TOR\_LENGTH / TOR\_WIDTH | Tornado path length (miles) and width (yards), measured in the damage survey | — |
| BEGIN\_LAT / BEGIN\_LON | Coordinates where the event began; blank for zone-coded events | — |

### Census fields

| Field | Meaning | Example |
| --- | --- | --- |
| SUMLEV | *Summary level*: 40 = state total, 50 = county | 50 |
| STATE | State FIPS code | 47 |
| COUNTY | County FIPS code within the state; county key = STATE × 1000 + COUNTY | 99 → 47099 |
| STNAME / CTYNAME | State and county names | Tennessee / Lawrence County |
| REGION | Census region code: 1 Northeast, 2 Midwest, 3 South, 4 West | 3 |
| POPESTIMATEyyyy | Estimated population on 1 July of year yyyy | 42,592 (2015) |

### CPI fields

| Field | Meaning | Example |
| --- | --- | --- |
| date | First day of the month | 2015-01-01 |
| CPIAUCSL | CPI for all urban consumers, index 1982–84 = 100, seasonally adjusted | 234.747 |

### Processed table `events.parquet` (34 columns)

| Field | Meaning | Role | Example (tornado 607148) |
| --- | --- | --- | --- |
| event\_id | NOAA event ID | ID | 607148 |
| episode\_id | NOAA episode ID | ID; not a predictor | — |
| year | Year the event began | Defines split; not a predictor | 2015 |
| month | Month began, 1–12 | Predictor | 12 |
| season | winter (Dec–Feb), spring, summer, autumn | Predictor | winter |
| begin\_hour | Local hour began, 0–23 | Predictor | 19 |
| duration\_hours | End minus start, hours | Predictor | 0.317 |
| state / state\_fips | State name and code | Not a predictor (too many levels; region used) | TENNESSEE / 47 |
| region | Census region | Predictor; defines held-out region | South |
| wfo | Reporting forecast office | Not a predictor; used to study missing damage | OHX |
| cz\_type | C county / Z zone | Not a predictor: fully determined by event\_type | C |
| cz\_fips / cz\_name | County or zone code and name | Join key only | 99 / LAWRENCE |
| event\_type | NOAA event category | Predictor (main one) | Tornado |
| magnitude | Knots or inches; blank for other types (49% missing in training) | Predictor + missing indicator | — |
| magnitude\_type | Wind measurement method (67% missing) | Optional predictor | — |
| flood\_cause | Flood cause (89% missing) | Optional predictor | — |
| tor\_f\_scale | EF rating (98% missing: tornadoes only) | **Leakage**: sensitivity check only | EF2 |
| tor\_length / tor\_width | Path length and width | **Leakage**: measured in the damage survey | — |
| begin\_lat / begin\_lon | Start coordinates (39% missing: zone types) | Optional predictor | — |
| pop\_county | County population that year; blank for zone-coded | Predictor (via log) + missing indicator | 42,592 |
| pop\_state | State population that year | Predictor (via log) | 6,591,170 |
| log\_pop\_county / log\_pop\_state | log(1 + population) | Predictor | — |
| damage\_property | Original NOAA damage text | Never a predictor (it is the answer) | 2.00M |
| damage\_nominal | Dollars of the event year; blank = missing | Never a predictor | 2,000,000 |
| cpi\_factor | CPI 2024 ÷ CPI event year | Helper | 1.324 |
| damage\_2024 | damage\_nominal × cpi\_factor | Never a predictor | 2,647,222 |
| damage\_status | missing / zero / positive | EDA and sensitivity check | positive |
| high\_damage | **Outcome**: 1 if damage\_2024 ≥ $100,000, 0 below, blank if missing | Outcome | 1 |
| split | train / tune / test by year | Decides which rows each step may use | train |

### Baseline output `baseline_scores.parquet`

| Field | Meaning | Example |
| --- | --- | --- |
| event\_id | Links to events.parquet | 607148 |
| split | train / tune / test | train |
| region | Census region | South |
| baseline\_score | Event type's 2010–19 high-damage rate | 0.2609 |

## Step 2: Exploratory analysis

The EDA found that tornado EF ratings leak the outcome, that high damage gets rarer over time (4.0% of training events vs 2.7% of test events), and that missing damage depends on which office reports it.

Run: `python analysis/02_eda.py`. Outputs: `figures/eda_tables.txt` and five figures — high-damage rate by event type, damage status by year, missing damage across offices, damage distribution (log scale), rate by year and region.

**Method.** Anything that touches the outcome uses training years 2010–19 only, so the tune and test years stay unseen (avoiding *data snooping*). Checks of how data were recorded over time use all years, because they describe the data rather than the model.

### Class balance

19,884 of 496,191 training events with known damage are high damage: 4.0%. This is a strongly *imbalanced* outcome, so accuracy is meaningless (predicting "never high damage" is 96% accurate) and the project uses PR-AUC and recall instead.

### Which event types matter

| Event type | Training events | High-damage events | High-damage rate | Cumulative share of all high-damage events |
| --- | --- | --- | --- | --- |
| Thunderstorm Wind | 131,139 | 3,539 | 2.7% | 17.8% |
| Flash Flood | 37,553 | 3,438 | 9.2% | 35.1% |
| Tornado | 11,935 | 3,114 | 26.1% | 50.8% |
| Flood | 27,505 | 2,666 | 9.7% | 64.2% |
| Hail | 78,702 | 1,300 | 1.7% | 70.7% |
| High Wind | 27,370 | 957 | 3.5% | 75.5% |
| Lightning | 4,961 | 803 | 16.2% | 79.6% |

The first five types hold 70.7% of high-damage events, confirming the proposal's fallback figure (71%). Rare types can have very high rates: hurricane 76% (157 events), tropical storm 28%, ice storm 19%.

### Leakage: tornado EF rating

Tornado high-damage rate by EF rating: EF0 6.9% (5,997 tornadoes), EF1 37%, EF2 73%, EF3 83%, EF4 82%, EF5 91% (11), EFU 0% (268). The rating is assigned *after* a damage survey, so it partly encodes the answer and is not known when inspectors are being sent. It is excluded from the main model and used only in a sensitivity check; path length and width are treated the same way.

### Drift over time

The share of events with positive damage fell from 27% in 2010 to 17–21% in 2022–24, while missing damage rose from 17% to 23%. High-damage prevalence fell from 4.0% (train) to 3.0% (tune) and 2.7% (test). Models trained on 2010–19 will therefore over-predict in recent years, so calibration must be checked.

### Missing damage is not random

- **By office:** across 120 Weather Forecast Offices, the median office leaves 7.8% of damage blank; the worst 10% leave over 45%; one leaves 94%.
- **By event type:** flood and flash flood are never blank; hail 28%, drought 29%, winter weather 25% blank.
- **By region:** the West has the fewest blanks (12.5%) but records 78% of damage as $0, versus 42–62% elsewhere.

Because blanks depend on who reports, dropping them changes the sample. The project reports both versions: blanks dropped (main) and blanks counted as $0 (sensitivity).

### Regions and seasons

| Group | Training events (known damage) | High-damage rate |
| --- | --- | --- |
| Midwest | 169,992 | 4.2% |
| Northeast | 50,211 | 4.3% |
| South | 190,264 | 4.5% |
| West | 85,724 | 2.4% |
| Autumn / spring / summer / winter | 67,318 / 139,251 / 176,026 / 113,596 | 4.8% / 4.6% / 3.9% / 3.1% |

Western tornadoes are high damage only 6.7% of the time, against 23–31% elsewhere, which makes the West the hardest region for the held-out test.

### Predictor checks

- `cz_type` adds nothing: every event type is entirely county-coded or entirely zone-coded.
- Magnitude is blank for 49% of training events (only wind and hail have it); county population and coordinates are blank for 39% (exactly the zone-coded types). The models should add missing-indicator columns rather than drop these rows.
- Duration is heavily skewed: median 0.23 hours, 99th percentile 744 hours (month-long events such as drought).

## Step 3: Baseline

Knowing only the event type, the baseline's top 5% of events contains 35.7% of all high-damage events in the 2022–24 test years, about 7 times what a random 5% would catch. This is the score any model must beat.

Run: `python analysis/03_baseline.py`. Shared metric code: `src/metrics.py`.

### Method

1. Training rows (2010–19, damage known): compute each event type's high-damage rate.
2. Score every event with its type's rate (tornado 0.2609, flash flood 0.0916, winter storm 0.0268, hail 0.0165). Types never seen in training get the overall training rate (0.040).
3. Rank events from highest to lowest score and evaluate on later years.

This is a *transparent baseline*: anyone can check it with a pivot table, and it shows how much the event type alone explains.

### Metrics

- ***PR-AUC*** (average precision): summarises the precision–recall trade-off over all cut-offs. A random ranking scores about the prevalence (0.027 in test years), so it must be read against that.
- ***Recall in the top 5%***: of all high-damage events, the share found among the 5% highest-ranked. It matches the decision "inspect the top 5% first"; random = 0.05.
- ***ROC-AUC***: chance a random high-damage event ranks above a random other event; 0.5 = random. Shown for reference; less informative with rare outcomes.
- ***Brier score***: mean squared gap between predicted probability and outcome; lower is better.
- **95% intervals**: *bootstrap*, 500 resamples of events, seed 2026.
- **Ties**: all events of one type share a score, so the top-5% cut breaks ties at random with a fixed seed.

### Results

| Setting | Events | Prevalence | PR-AUC \[95% CI\] | Recall in top 5% \[95% CI\] | ROC-AUC | Brier |
| --- | --- | --- | --- | --- | --- | --- |
| Tune years 2020–21 | 91,795 | 0.030 | 0.155 \[0.145, 0.168\] | 0.356 \[0.340, 0.373\] | 0.770 | 0.0269 |
| **Test years 2022–24** | 158,265 | 0.027 | **0.123 \[0.116, 0.131\]** | **0.357 \[0.344, 0.371\]** | 0.771 | 0.0246 |
| Held-out West, 2022–24 (fitted without West) | 31,556 | 0.018 | 0.094 \[0.084, 0.108\] | 0.406 \[0.363, 0.437\] | 0.813 | 0.0187 |
| Sensitivity: missing damage = 0, test years | 205,135 | 0.021 | 0.100 \[0.094, 0.106\] | 0.363 \[0.350, 0.377\] | 0.774 | 0.0194 |

### Reading the results

- **Better than random, far from perfect.** PR-AUC is 4.6× the prevalence; recall in the top 5% is 7× random. But 64% of high-damage events fall outside the top 5%.
- **Held-out West** scores lower PR-AUC but higher recall in the top 5%: a likely reason is that its few high-damage events sit in a small number of types; worth checking in the evaluation.
- **Missing damage = 0** lowers PR-AUC (the prevalence falls to 2.1%) but barely changes the ranking quality, so the main conclusions do not hinge on how blanks are treated.
- **Over-prediction in recent years.** Because of the drift in Step 2, rates learned in 2010–19 are too high for 2022–24: winter storm predicted 2.7%, observed 0.6%; heat predicted 0.07%, observed 0%. `figures/baseline_calibration.csv` and `baseline_by_type.csv` hold the full comparison.

### Outputs

- `figures/baseline_results.csv`: the results table.
- `figures/baseline_calibration.csv`: predicted vs observed rate in 10 bins (test years).
- `figures/baseline_by_type.csv`: observed vs predicted rate per event type (test years).
- `data_processed/baseline_scores.parquet`: a score for every event, so models can be compared on identical rows.

## Glossary

### Weather and data terms

| Term | Meaning |
| --- | --- |
| NOAA / NCEI | National Oceanic and Atmospheric Administration; its National Centers for Environmental Information publish the Storm Events Database |
| NWS | National Weather Service, the part of NOAA that issues forecasts and records storm events |
| Weather Forecast Office (WFO) | One of about 120 local NWS offices; each reports storm events and estimates their damage for its area |
| Storm event / episode | An event is one weather occurrence in one county or zone; an episode is the whole storm system, which can create many events |
| NWS forecast zone | An area the NWS uses for forecasts and warnings, often a county or part of one but not the same thing. Events such as winter storms, heat, drought and high wind are recorded by zone (CZ\_TYPE = Z) |
| FIPS code | Federal Information Processing Standards code: a numeric ID for each state (2 digits) and county (3 digits). Lawrence County, Tennessee = 47 + 099 = 47099 |
| EF rating (Enhanced Fujita scale) | Tornado strength rating, assigned after a damage survey from what was damaged and how badly: EF0 65–85 mph gusts, EF1 86–110, EF2 111–135, EF3 136–165, EF4 166–200, EF5 over 200. EFU = unknown, not enough damage to rate. Used by the NWS since 2007 |
| Damage survey | Site visit after a tornado to rate it and measure its path length and width |
| Knot | Wind-speed unit: 1 knot = 1.15 mph = 1.85 km/h |
| Magnitude | NOAA's single strength number for an event: wind speed in knots or hail diameter in inches |
| Census vintage | A set of Census Bureau population estimates built from one decennial census; a new vintage starts after each census (2010, 2020) |
| Summary level (SUMLEV) | Census code for the geography a row describes: 40 = state, 50 = county |
| Census region | Four-way grouping of states: Northeast, Midwest, South, West |
| CPI-U / CPIAUCSL | Consumer Price Index for All Urban Consumers: the average price of a fixed basket of goods, used to measure inflation. CPIAUCSL is its FRED series code |
| Nominal vs real dollars | Nominal = dollars of the year the damage happened; real = adjusted for inflation to one base year (here 2024) |
| Exposure | How much property is in harm's way; proxied here by population |
| Parquet | A compressed column-based file format; much smaller and faster to load than CSV |

### Statistics terms

| Term | Meaning |
| --- | --- |
| Unit of observation | What one row represents: here, one reported storm event |
| Outcome | What the model predicts: `high_damage` |
| Prevalence | Share of events that are high damage (3.6% overall, 2.7% in test years) |
| Class imbalance | One outcome is much rarer than the other, so accuracy misleads |
| Time split | Training on earlier years and testing on later ones, to mimic predicting the future |
| Train / tune / test | Fit models on train, choose settings on tune, measure once on test |
| Held-out region | A second test: fit without one region, test on it, to check the model transfers to a new place |
| Leakage | A predictor that contains information about the outcome that would not be available when the prediction is made |
| Data snooping | Letting test data influence choices, which makes results look better than they are |
| Drift | The data's patterns change over time, so a model trained on the past fits the present less well |
| Missing indicator | A 0/1 column marking where a value was blank, so a model can use "missing" as information |
| Transparent baseline | A simple, checkable rule that more complex models must beat |
| Precision / recall | Precision = share of flagged events that are truly high damage; recall = share of all high-damage events that get flagged |
| PR-AUC | Area under the precision–recall curve (average precision); random ≈ prevalence, 1 = perfect |
| Recall in the top 5% | Share of all high-damage events found among the 5% of events ranked highest |
| ROC-AUC | Probability that a random positive ranks above a random negative; 0.5 = random, 1 = perfect |
| Brier score | Mean of (predicted probability − outcome)²; lower is better |
| Calibration | Whether predicted probabilities match observed rates (events given 10% should be high damage about 10% of the time) |
| Bootstrap interval | Uncertainty range from re-computing a metric on many random resamples of the events |
| Sensitivity analysis | Re-running with a different reasonable choice (e.g. missing damage = 0) to see if conclusions change |
