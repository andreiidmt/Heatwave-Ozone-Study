"""
Download Sentinel-5P TROPOMI NO2 and HCHO around Bucharest and Cluj, summers 2020-2025.

Source: the open AWS bucket 'meeo-s5p' (no account or key needed). Every orbit is stored
there as a Cloud-Optimized GeoTIFF on a regular 0.035° lat/lon grid, so we can read just
the small window around Romania instead of downloading whole files.

For each day we keep the orbits passing over Romania and save their raw window
(gas column + qa_value) unchanged. QA filtering and averaging happen later,
in src/ingest/sentinel5pProcessing.py.

Run:  python -m src.download.sentinel5pDownload        (all summer days)
      python -m src.download.sentinel5pDownload test   (3 test days)
"""
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.windows import from_bounds

import src.config as cfg

BUCKET = "https://meeo-s5p.s3.amazonaws.com/"
RAW_DIR = Path("data/raw/sentinel5p")

# Folder of each product in the bucket -> name of its gas-column layer
PRODUCTS = {
    "L2__NO2___": "nitrogendioxide_tropospheric_column",
    "L2__HCHO__": "formaldehyde_tropospheric_vertical_column",
}

# An orbit passes over Romania if it is in the air during this UTC window
OVERPASS_UTC = ("10:30", "12:30")

# Settings that make GDAL read only the bytes it needs over HTTP, and retry on hiccups
GDAL_OPTIONS = dict(
    GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
    CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
    GDAL_HTTP_MAX_RETRY="3",
    GDAL_HTTP_RETRY_DELAY="2",
)


def summer_days():
    """All days of the study summers (cfg.YEARS x cfg.SUMMER_MONTHS)."""
    days = pd.date_range(f"{min(cfg.YEARS)}-01-01", f"{max(cfg.YEARS)}-12-31")
    return days[days.month.isin(cfg.SUMMER_MONTHS) & days.year.isin(cfg.YEARS)]


def list_orbits(product, day):
    """Start time, end time and file stem of every orbit of `product` on `day`."""
    prefix = f"COGT/OFFL/{product}/{day:%Y/%m/%d}/"
    resp = requests.get(BUCKET, params={"list-type": "2", "prefix": prefix, "max-keys": "1000"}, timeout=60)
    resp.raise_for_status()

    orbits = []
    for key in re.findall(r"<Key>([^<]+)_PRODUCT_qa_value_4326\.tif</Key>", resp.text):
        start, end = re.search(r"_(\d{8}T\d{6})_(\d{8}T\d{6})_", key).groups()
        orbits.append((pd.to_datetime(start, format="%Y%m%dT%H%M%S"),
                       pd.to_datetime(end, format="%Y%m%dT%H%M%S"),
                       key))
    return orbits


def over_romania(orbits, day):
    """Keep the orbits that are in the air during the Romanian overpass window."""
    lo = pd.Timestamp(f"{day:%Y-%m-%d} {OVERPASS_UTC[0]}")
    hi = pd.Timestamp(f"{day:%Y-%m-%d} {OVERPASS_UTC[1]}")
    return [o for o in orbits if o[0] < hi and o[1] > lo]


def read_window(url):
    """Read the S5P_BOX window of one GeoTIFF; returns (array, nodata, transform)."""
    with rasterio.open("/vsicurl/" + url) as src:
        window = from_bounds(*cfg.S5P_BOX, transform=src.transform).round_offsets().round_lengths()
        data = src.read(1, window=window, boundless=True, fill_value=src.nodata)
        return data, src.nodata, src.window_transform(window)


def download_day(product, day):
    """Save the raw windows of all orbits over Romania for one product and day."""
    out_file = RAW_DIR / product / f"{day:%Y-%m-%d}.npz"
    if out_file.exists():
        return out_file, "skipped"

    layer = PRODUCTS[product]
    columns, qas, names, transforms = [], [], [], []

    try:
        with rasterio.Env(**GDAL_OPTIONS):
            for start, end, stem in over_romania(list_orbits(product, day), day):
                column, nodata, transform = read_window(f"{BUCKET}{stem}_PRODUCT_{layer}_4326.tif")
                if not (column != nodata).any():
                    continue  # this orbit does not cover our box
                qa, _, _ = read_window(f"{BUCKET}{stem}_PRODUCT_qa_value_4326.tif")
                columns.append(column)
                qas.append(qa)
                names.append(stem.rsplit("/", 1)[-1])
                # each orbit file has its own (sub-pixel shifted) grid, so keep its position
                transforms.append(tuple(transform)[:6])
    except Exception as err:  # network hiccup etc.: report it, a rerun will retry this day
        return out_file, f"FAILED ({err})"

    out_file.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        out_file,
        column=np.array(columns),   # (n_orbits, rows, cols), mol/m², nodata -9999
        qa=np.array(qas),           # (n_orbits, rows, cols), 0-100, nodata 255
        orbits=np.array(names),
        transforms=np.array(transforms),  # (n_orbits, 6): grid position of each orbit's window
    )
    return out_file, f"{len(names)} orbit(s)"


if __name__ == "__main__":
    days = summer_days()
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        days = pd.to_datetime(["2020-08-10", "2022-06-01", "2024-07-15"])

    tasks = [(product, day) for day in days for product in PRODUCTS]
    print(f"{len(tasks)} product-days to process")

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = pool.map(lambda task: download_day(*task), tasks)
        for i, (out_file, status) in enumerate(results, start=1):
            if len(tasks) <= 20 or i % 100 == 0 or status.startswith("FAILED"):
                print(f"{i}/{len(tasks)}  {out_file.parent.name}/{out_file.name}  {status}")
