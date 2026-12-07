"""
Satellite composites for H3: Sentinel-5P NO2 and HCHO on heatwave days vs other summer days.

Table (per city and gas): days with >= S5P_MIN_BOX_COVERAGE of the city box valid; heatwave
minus other days within each summer, summers weighted by their heatwave days (as for X);
95% CI from the same week-block bootstrap as result X.

Maps (per city and gas): the same within-summer difference for every pixel of the S5P window,
using that city's heatwave days; pixels with < 10 valid heatwave days are left empty.

Clear-sky checks (heatwave days are clearer, so the satellite sees more of them):
- availability: share of days with a usable view, heatwave vs other days, per city, gas and summer;
- coverage check: the heatwave-vs-other difference when more of the city box must be cloud-free.
Neither uses the random generator, so the main table and the maps are not affected.

Values in µmol/m² (the products deliver mol/m²).
Outputs: results/satelliteComposites.csv, results/satelliteAvailability.csv,
         results/satelliteCoverageCheck.csv, data/derived/satelliteMaps.npz
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

import src.config as cfg
from src.ingest.sentinel5pProcessing import box_mask

S5P_TABLE = Path("data/processed/sentinel5p/sentinel5p.parquet")
S5P_GRIDS = Path("data/processed/sentinel5p/grids.npz")
HEATWAVE_FILE = Path("data/derived/heatwaves.parquet")
OUT_TABLE = Path("results/satelliteComposites.csv")
OUT_AVAILABILITY = Path("results/satelliteAvailability.csv")
OUT_COVERAGE = Path("results/satelliteCoverageCheck.csv")
OUT_MAPS = Path("data/derived/satelliteMaps.npz")

GASES = ["no2", "hcho"]
TO_UMOL = 1e6                     # mol/m² -> µmol/m²
MIN_HEATWAVE_DAYS_PER_PIXEL = 10


# ---------- city table ---------------------------------------------------------------

def within_summer_diff(df, gas):
    """Heatwave minus other days within each summer, summers weighted by their heatwave days."""
    stats = df.groupby(["year", "is_heatwave"])[gas].agg(["mean", "size"]).unstack("is_heatwave")
    summers = pd.DataFrame({
        "heatwave": stats[("mean", True)],
        "other": stats[("mean", False)],
        "n_heatwave": stats[("size", True)],
    }).dropna()                                     # summers with both kinds of days
    w = summers["n_heatwave"]
    heatwave = np.average(summers["heatwave"], weights=w)
    other = np.average(summers["other"], weights=w)
    return heatwave - other, 100 * (heatwave - other) / other, heatwave, other


def bootstrap(df, gas, n_draws, rng):
    """Resample whole calendar weeks within each summer; returns (difference, %) per draw."""
    weeks_per_summer = {year: [week for _, week in summer.groupby("week")]
                        for year, summer in df.groupby("year")}
    draws = []
    for _ in range(n_draws):
        parts = [weeks[i] for weeks in weeks_per_summer.values()
                 for i in rng.integers(len(weeks), size=len(weeks))]
        draws.append(within_summer_diff(pd.concat(parts), gas)[:2])
    return np.array(draws)


# ---------- maps ---------------------------------------------------------------------

def composite_map(stack, dates, heatwave_dates):
    """Per-pixel within-summer heatwave-minus-other difference, summers weighted by valid heatwave days."""
    diff_sum = np.zeros(stack.shape[1:])
    other_sum = np.zeros(stack.shape[1:])
    weight = np.zeros(stack.shape[1:])
    is_heatwave = dates.isin(heatwave_dates)

    for year in sorted(set(dates.year)):
        hw = (dates.year == year) & is_heatwave
        other = (dates.year == year) & ~is_heatwave
        if not hw.any():
            continue
        with warnings.catch_warnings():             # all-NaN pixels stay NaN quietly
            warnings.simplefilter("ignore", RuntimeWarning)
            hw_mean = np.nanmean(stack[hw], axis=0)
            other_mean = np.nanmean(stack[other], axis=0)
        n_hw = np.isfinite(stack[hw]).sum(axis=0)    # valid heatwave days per pixel this summer
        ok = np.isfinite(hw_mean) & np.isfinite(other_mean)
        diff_sum[ok] += ((hw_mean - other_mean) * n_hw)[ok]
        other_sum[ok] += (other_mean * n_hw)[ok]
        weight[ok] += n_hw[ok]

    enough = weight >= MIN_HEATWAVE_DAYS_PER_PIXEL
    diff = np.where(enough, diff_sum / np.maximum(weight, 1), np.nan)
    other = np.where(enough, other_sum / np.maximum(weight, 1), np.nan)
    return diff, other, weight


# ---------- clear-sky checks -------------------------------------------------------

def availability(table, box_pixels):
    """Share of days with a usable satellite view, heatwave vs other days, per city, gas and summer."""
    rows = []
    for city, df in table.groupby("city"):
        for gas in GASES:
            usable = df[f"n_px_{gas}"] >= cfg.S5P_MIN_BOX_COVERAGE * box_pixels[city]
            for year, part in [("all", df)] + list(df.groupby("year")):
                ok, hw = usable[part.index], part["is_heatwave"]
                rows.append({"city": city, "gas": gas, "year": year,
                             "heatwave_days": int(hw.sum()), "heatwave_usable": int(ok[hw].sum()),
                             "other_days": int((~hw).sum()), "other_usable": int(ok[~hw].sum())})
    out = pd.DataFrame(rows)
    out["heatwave_usable_share"] = out["heatwave_usable"] / out["heatwave_days"]   # empty if no heatwave days
    out["other_usable_share"] = out["other_usable"] / out["other_days"]
    return out


def coverage_check(table, box_pixels):
    """The heatwave-vs-other difference when more of the city box must be cloud-free."""
    rows = []
    for city, df in table.groupby("city"):
        for gas in GASES:
            for threshold in cfg.S5P_COVERAGE_CHECKS:
                d = df[df[f"n_px_{gas}"] >= threshold * box_pixels[city]].copy()
                d[gas] = d[gas] * TO_UMOL
                diff, pct, _, _ = within_summer_diff(d, gas)
                rows.append({"city": city, "gas": gas, "min_box_coverage": threshold,
                             "diff_umol_m2": diff, "diff_pct": pct,
                             "n_heatwave_days": int(d["is_heatwave"].sum()),
                             "n_other_days": int((~d["is_heatwave"]).sum())})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    heatwaves = pd.read_parquet(HEATWAVE_FILE)[["city", "date", "is_heatwave"]]
    table = pd.read_parquet(S5P_TABLE).merge(heatwaves, on=["city", "date"], how="left", validate="one_to_one")
    table["year"] = table["date"].dt.year
    table["week"] = table["date"].dt.isocalendar().week.astype(int)

    rng = np.random.default_rng(cfg.BOOTSTRAP_SEED)
    rows = []
    for city, df in table.groupby("city"):
        box_pixels = box_mask(cfg.CITY_BOXES[city]).sum()
        for gas in GASES:
            d = df[df[f"n_px_{gas}"] >= cfg.S5P_MIN_BOX_COVERAGE * box_pixels].copy()
            d[gas] = d[gas] * TO_UMOL
            diff, pct, mean_hw, mean_other = within_summer_diff(d, gas)
            draws = bootstrap(d, gas, cfg.N_BOOTSTRAP, rng)
            rows.append({
                "city": city, "gas": gas,
                "mean_all_days": d[gas].mean(), "mean_heatwave": mean_hw, "mean_other": mean_other,
                "diff_umol_m2": diff,
                "diff_ci_low": np.percentile(draws[:, 0], 2.5), "diff_ci_high": np.percentile(draws[:, 0], 97.5),
                "diff_pct": pct,
                "pct_ci_low": np.percentile(draws[:, 1], 2.5), "pct_ci_high": np.percentile(draws[:, 1], 97.5),
                "n_heatwave_days": int(d["is_heatwave"].sum()), "n_other_days": int((~d["is_heatwave"]).sum()),
            })
            print(f"done: {city} / {gas}")

    results = pd.DataFrame(rows)
    OUT_TABLE.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(OUT_TABLE, index=False)
    print(results.round(2).to_string(index=False))

    # clear-sky checks
    box_pixels = {city: box_mask(box).sum() for city, box in cfg.CITY_BOXES.items()}
    availability(table, box_pixels).to_csv(OUT_AVAILABILITY, index=False)
    coverage = coverage_check(table, box_pixels)
    coverage.to_csv(OUT_COVERAGE, index=False)
    print(coverage.round(2).to_string(index=False))

    # maps
    grids = np.load(S5P_GRIDS)
    dates = pd.DatetimeIndex(pd.to_datetime(grids["dates"]))
    maps = {"lons": grids["lons"], "lats": grids["lats"]}
    for city in cfg.CITY_BOXES:
        hw_dates = heatwaves.loc[(heatwaves["city"] == city) & heatwaves["is_heatwave"], "date"]
        for gas in GASES:
            diff, other, weight = composite_map(grids[gas] * TO_UMOL, dates, hw_dates)
            maps[f"{city}_{gas}_diff"] = diff.astype(np.float32)
            maps[f"{city}_{gas}_other"] = other.astype(np.float32)
            maps[f"{city}_{gas}_n_heatwave"] = weight.astype(np.int32)
    OUT_MAPS.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT_MAPS, **maps)
