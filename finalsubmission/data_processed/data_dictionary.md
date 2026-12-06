# Data dictionary: data_processed/events.parquet

One row per NOAA storm event, 50 states + DC, 2010-2024.
Created by analysis/01_clean.py. Excluded as predictors: narratives, deaths, injuries, crop damage (recorded with or after the damage).

| Column | Type | Missing | Description |
|---|---|---|---|
| event_id | int64 | 0.0% | NOAA event ID (unit of observation) |
| episode_id | int64 | 0.0% | NOAA episode ID; one storm episode can contain several events |
| year | int64 | 0.0% | Year the event began |
| month | int32 | 0.0% | Month the event began (1-12) |
| season | str | 0.0% | winter (Dec-Feb), spring, summer, autumn |
| begin_hour | int32 | 0.0% | Local hour the event began (0-23) |
| duration_hours | float64 | 0.0% | End time minus begin time, in hours; negative values set to missing |
| state | str | 0.0% | State name |
| state_fips | int64 | 0.0% | State FIPS code |
| region | str | 0.0% | Census region: Northeast, Midwest, South, West |
| wfo | str | 0.0% | NWS forecast office that reported the event |
| cz_type | str | 0.0% | C = county-coded, Z = NWS forecast zone |
| cz_fips | int64 | 0.0% | County FIPS (if C) or zone number (if Z) |
| cz_name | str | 0.0% | County or zone name |
| event_type | str | 0.0% | NOAA event type (e.g. Hail, Tornado, Flash Flood) |
| magnitude | float64 | 49.0% | Wind speed (knots) or hail size (inches); missing for most other types |
| magnitude_type | str | 65.2% | How wind magnitude was measured or estimated |
| flood_cause | str | 89.5% | Cause of flooding (flood events only) |
| tor_f_scale | str | 97.7% | Tornado EF rating. LEAKAGE RISK: assigned from damage surveys |
| tor_length | float64 | 97.7% | Tornado path length (miles) |
| tor_width | float64 | 97.7% | Tornado path width (yards) |
| begin_lat | float64 | 40.2% | Latitude where the event began |
| begin_lon | float64 | 40.2% | Longitude where the event began |
| pop_county | float64 | 40.3% | Census county population in that year (county-coded events only) |
| pop_state | int64 | 0.0% | Census state population in that year |
| log_pop_county | float64 | 40.3% | log(1 + pop_county) |
| log_pop_state | float64 | 0.0% | log(1 + pop_state) |
| damage_property | str | 19.3% | Original NOAA damage string (e.g. '10.00K'). Do not use as a predictor |
| damage_nominal | float64 | 19.3% | Property damage in dollars of the event year; missing if blank or unreadable |
| cpi_factor | float64 | 0.0% | CPI-U 2024 annual average / CPI-U event-year annual average |
| damage_2024 | float64 | 19.3% | damage_nominal x cpi_factor (2024 dollars) |
| damage_status | str | 0.0% | missing, zero, or positive |
| high_damage | float64 | 19.3% | OUTCOME: 1 if damage_2024 >= 100,000, 0 if below, missing if damage missing |
| split | str | 0.0% | train (2010-2019), tune (2020-2021), test (2022-2024) |
