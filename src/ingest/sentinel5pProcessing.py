"""
Turn the raw Sentinel-5P windows into daily city values and daily maps.

For each gas and day:
1. QA filter: keep pixels with qa_value >= S5P_MIN_QA (75 for NO2, 50 for HCHO);
2. put each orbit on one common 0.035° grid. The orbits' grids are shifted by a
   fraction of a pixel, so each pixel of the common grid takes the orbit pixel it falls in;
3. merge the orbits of the day (pixel-wise mean where two orbits overlap);
4. average the valid pixels inside each city box (cfg.CITY_BOXES).

Outputs (values in mol/m², as delivered):
  data/processed/sentinel5p/sentinel5p.parquet  city, date, no2, hcho, n_px_no2, n_px_hcho
  data/processed/sentinel5p/grids.npz            daily maps on the common grid, for composites
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

import src.config as cfg

RAW_DIR = Path("data/raw/sentinel5p")
OUT_DIR = Path("data/processed/sentinel5p")

GAS_NAMES = {"L2__NO2___": "no2", "L2__HCHO__": "hcho"}
RES = 0.035  # grid step of the Sentinel-5P files, in degrees

# The common grid covering S5P_BOX: pixel-centre coordinates
LON_MIN, LAT_MIN, LON_MAX, LAT_MAX = cfg.S5P_BOX
N_COLS = int(round((LON_MAX - LON_MIN) / RES))
N_ROWS = int(round((LAT_MAX - LAT_MIN) / RES))
LONS = LON_MIN + (np.arange(N_COLS) + 0.5) * RES   # west to east
LATS = LAT_MAX - (np.arange(N_ROWS) + 0.5) * RES   # north to south, like the files


def to_common_grid(values, transform):
    """Put one orbit window on the common grid: each common pixel takes the orbit pixel it falls in."""
    dx, x0, dy, y0 = transform[0], transform[2], transform[4], transform[5]
    cols = np.floor((LONS - x0) / dx).astype(int)
    rows = np.floor((LATS - y0) / dy).astype(int)

    out = np.full((N_ROWS, N_COLS), np.nan)
    ok_cols = (cols >= 0) & (cols < values.shape[1])
    ok_rows = (rows >= 0) & (rows < values.shape[0])
    out[np.ix_(ok_rows, ok_cols)] = values[np.ix_(rows[ok_rows], cols[ok_cols])]
    return out


def daily_map(file, min_qa):
    """QA-filtered map of one gas on one day, orbits merged; NaN where there is no valid pixel."""
    raw = np.load(file)
    maps = []
    for column, qa, transform in zip(raw["column"], raw["qa"], raw["transforms"]):
        values = column.astype(float)
        values[(column == -9999) | (qa < min_qa) | (qa > 100)] = np.nan   # nodata, low quality, qa nodata (255)
        maps.append(to_common_grid(values, transform))

    if not maps:  # no orbit over Romania that day
        return np.full((N_ROWS, N_COLS), np.nan)
    with warnings.catch_warnings():  # pixels missing in every orbit stay NaN without a warning
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmean(maps, axis=0)


def box_mask(box):
    """True for the common-grid pixels whose centre lies inside the box."""
    lon_min, lat_min, lon_max, lat_max = box
    in_lon = (LONS >= lon_min) & (LONS <= lon_max)
    in_lat = (LATS >= lat_min) & (LATS <= lat_max)
    return np.outer(in_lat, in_lon)


if __name__ == "__main__":
    masks = {city: box_mask(box) for city, box in cfg.CITY_BOXES.items()}
    records = {}   # (city, date) -> one row of the output table
    maps = {}      # gas -> (n_days, rows, cols) stack of daily maps
    dates = None

    for product, gas in GAS_NAMES.items():
        files = sorted((RAW_DIR / product).glob("*.npz"))
        stack = []
        for file in files:
            day_map = daily_map(file, cfg.S5P_MIN_QA[product])
            stack.append(day_map.astype(np.float32))

            date = pd.Timestamp(file.stem)
            for city, mask in masks.items():
                pixels = day_map[mask]
                valid = pixels[np.isfinite(pixels)]
                row = records.setdefault((city, date), {"city": city, "date": date})
                row[gas] = valid.mean() if valid.size else np.nan
                row[f"n_px_{gas}"] = int(valid.size)

        maps[gas] = np.array(stack)
        file_dates = np.array([f.stem for f in files])
        assert dates is None or (dates == file_dates).all(), "NO2 and HCHO cover different days"
        dates = file_dates

    table = pd.DataFrame(list(records.values())).sort_values(["city", "date"])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    table.to_parquet(OUT_DIR / "sentinel5p.parquet", index=False)
    np.savez_compressed(OUT_DIR / "grids.npz", dates=dates, lons=LONS, lats=LATS, **maps)

    print(table.groupby("city")[["no2", "hcho", "n_px_no2", "n_px_hcho"]].describe().T)
