"""
Result X: how much higher ground-level ozone (MDA8) is on heatwave days than on other
summer days, per city, with 95% bootstrap confidence intervals.

Metrics per city:
- X_within_station (main): each station compared with itself within each summer,
  stations of a summer averaged, summers weighted by their number of heatwave days.
  Station offsets and the changing station mix cancel out.
- X_city_mean (check): daily mean of the stations, heatwave days minus other days.
- Exceedance: share of station-days above 120 (EU) and 100 (WHO) µg/m³ on heatwave vs
  other days, and their ratio.

CI: bootstrap that resamples whole calendar weeks within each summer (heatwave days come
in runs, so single days are not independent). Every draw repeats the same calculation.

Datasets: kept station data; the same without RO0071A 2025; CAMS at the city centre (2019-2025).
Output: results/resultX.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

import src.config as cfg

EEA_FILE = Path("data/processed/eeaOzone/eeaOzoneMeasurements.parquet")
CAMS_FILE = Path("data/processed/camsOzone/camsOzone.parquet")
HEATWAVE_FILE = Path("data/derived/heatwaves.parquet")
OUT_FILE = Path("results/resultX.csv")


# ---------- the metrics -------------------------------------------------------------

def x_within_station(df):
    """Method B: heatwave minus other days within each station-summer, combined per city."""
    stats = (df.groupby(["station", "year", "is_heatwave"])["mda8"]
               .agg(["mean", "size"])
               .unstack("is_heatwave"))
    per_station = pd.DataFrame({
        "diff": stats[("mean", True)] - stats[("mean", False)],
        "other": stats[("mean", False)],
        "n_heatwave": stats[("size", True)],
    }).dropna()                                   # keep station-summers that have both kinds of days

    summers = per_station.groupby(level="year").mean()   # average the stations of each summer
    x = np.average(summers["diff"], weights=summers["n_heatwave"])
    base = np.average(summers["other"], weights=summers["n_heatwave"])
    return x, 100 * x / base


def x_city_mean(df):
    """Method A: daily city mean of the stations, heatwave days minus other days."""
    daily = df.groupby(["copy", "date", "is_heatwave"], as_index=False)["mda8"].mean()
    heatwave = daily.loc[daily["is_heatwave"], "mda8"].mean()
    other = daily.loc[~daily["is_heatwave"], "mda8"].mean()
    return heatwave - other, 100 * (heatwave - other) / other


def all_metrics(df):
    """Every reported number for one city and dataset."""
    xb, xb_pct = x_within_station(df)
    xa, xa_pct = x_city_mean(df)
    out = {"X_within_station": xb, "X_within_station_pct": xb_pct,
           "X_city_mean": xa, "X_city_mean_pct": xa_pct}

    for threshold in (cfg.O3_THRESHOLD_EU, cfg.O3_THRESHOLD_WHO):
        above = df["mda8"] > threshold
        p_heatwave = above[df["is_heatwave"]].mean()
        p_other = above[~df["is_heatwave"]].mean()
        out[f"share_above_{threshold}_heatwave"] = p_heatwave
        out[f"share_above_{threshold}_other"] = p_other
        out[f"ratio_above_{threshold}"] = p_heatwave / p_other if p_other > 0 else np.nan
    return out


# ---------- bootstrap ---------------------------------------------------------------

def bootstrap(df, n_draws, rng):
    """Resample whole calendar weeks within each summer and recompute all metrics."""
    weeks_per_summer = {year: [week for _, week in summer.groupby("week")]
                        for year, summer in df.groupby("year")}
    draws = []
    for _ in range(n_draws):
        parts = []
        for weeks in weeks_per_summer.values():
            for i in rng.integers(len(weeks), size=len(weeks)):
                parts.append(weeks[i].assign(copy=len(parts)))   # a week drawn twice counts twice
        draws.append(all_metrics(pd.concat(parts, ignore_index=True)))
    return pd.DataFrame(draws)


# ---------- data --------------------------------------------------------------------

def add_heatwave_flag(df):
    heatwaves = pd.read_parquet(HEATWAVE_FILE)[["city", "date", "is_heatwave"]]
    df = df.merge(heatwaves, on=["city", "date"], how="left", validate="many_to_one")
    assert df["is_heatwave"].notna().all(), "some ozone days have no heatwave flag"
    return df


def load_stations():
    stations = pd.read_parquet(EEA_FILE)
    stations = stations[stations["kept"]]
    return add_heatwave_flag(stations[["city", "station", "date", "year", "mda8"]])


def load_cams_city_centres():
    cams = pd.read_parquet(CAMS_FILE)
    cams = cams[cams["point"] == cams["city"]].rename(columns={"point": "station"})
    cams["year"] = cams["date"].dt.year
    return add_heatwave_flag(cams[["city", "station", "date", "year", "mda8"]])


if __name__ == "__main__":
    stations = load_stations()
    datasets = {
        "stations": stations,
        "stations_without_RO0071A_2025":
            stations[~((stations["station"] == "RO0071A") & (stations["year"] == 2025))],
        "cams_city_centre": load_cams_city_centres(),
    }

    rng = np.random.default_rng(cfg.BOOTSTRAP_SEED)
    rows = []
    for name, data in datasets.items():
        for city, df in data.groupby("city"):
            df = df.assign(copy=0, week=df["date"].dt.isocalendar().week.astype(int))
            estimate = all_metrics(df)
            draws = bootstrap(df, cfg.N_BOOTSTRAP, rng)
            n_heatwave_days = df.loc[df["is_heatwave"], "date"].nunique()
            n_other_days = df.loc[~df["is_heatwave"], "date"].nunique()
            for metric, value in estimate.items():
                rows.append({"dataset": name, "city": city, "metric": metric, "estimate": value,
                             "ci_low": draws[metric].quantile(0.025),
                             "ci_high": draws[metric].quantile(0.975),
                             "n_heatwave_days": n_heatwave_days, "n_other_days": n_other_days})
            print(f"done: {name} / {city}")

    results = pd.DataFrame(rows)
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(OUT_FILE, index=False)

    show = results[results["metric"].str.startswith(("X_", "ratio"))]
    print(show.round(2).to_string(index=False))
