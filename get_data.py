"""Download raw data into data_raw/ (starter version - test before relying on it).

Sources
- NOAA/NCEI Storm Events "details" files, 2010-2024
- US Census county population estimates (2010-2019 and 2020-2024 vintages)
- CPI-U (CPIAUCSL) from FRED, for converting damage to 2024 dollars
"""
import datetime as dt
import re
from pathlib import Path

import requests

RAW = Path(__file__).parent / "data_raw"
YEARS = range(2010, 2025)

NOAA_DIR = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"
CENSUS = {
    "co-est2019-alldata.csv": "https://www2.census.gov/programs-surveys/popest/datasets/2010-2019/counties/totals/co-est2019-alldata.csv",
    "co-est2024-alldata.csv": "https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/counties/totals/co-est2024-alldata.csv",
}
CPI_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL"


def download(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"skip  {dest.name} (already downloaded)")
        return
    print(f"get   {url}")
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    dest.write_bytes(r.content)


def noaa_files() -> list[str]:
    """NOAA file names include a creation date, so read the directory listing to find them."""
    listing = requests.get(NOAA_DIR, timeout=60).text
    files = []
    for year in YEARS:
        matches = sorted(re.findall(rf'StormEvents_details-ftp_v1\.0_d{year}_c\d{{8}}\.csv\.gz', listing))
        if not matches:
            raise RuntimeError(f"No NOAA details file found for {year}")
        files.append(matches[-1])  # latest revision
    return files


def main() -> None:
    (RAW / "noaa").mkdir(parents=True, exist_ok=True)
    (RAW / "census").mkdir(parents=True, exist_ok=True)

    noaa = noaa_files()
    for name in noaa:
        download(NOAA_DIR + name, RAW / "noaa" / name)
    for name, url in CENSUS.items():
        download(url, RAW / "census" / name)
    download(CPI_URL, RAW / "CPIAUCSL.csv")

    with open(RAW / "ACCESS_LOG.txt", "a") as log:
        log.write(f"{dt.datetime.now().isoformat(timespec='seconds')}  NOAA files: {', '.join(noaa)}\n")
    print("done")


if __name__ == "__main__":
    main()
