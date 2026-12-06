"""
Result Y: share of heatwave-related excess deaths attributable to the extra ozone on heatwave days.

1. Heat effect on deaths: for each city, a quasi-Poisson regression on the weekly deaths of
   April-October with a separate level for each year, a seasonal curve, and an indicator for
   heatwave-affected weeks (weeks with >= 1 heatwave day in May-Sep, plus the following week).
   The indicator's coefficient (beta) says how much higher deaths are in affected weeks than
   in the same year's other weeks. Each year having its own level removes the problem that
   2023-2025 deaths are far below the 2015-2019 trend.
2. Heatwave excess deaths = observed deaths in affected weeks x (1 - exp(-beta)).
3. Ozone-attributable deaths = AF x deaths on heatwave days, AF = 1 - 1/RR^(delta/10),
   delta = result X (within-station) and RR from Orellano et al. 2020.
4. Y = ozone-attributable deaths / heatwave excess deaths.
Uncertainty: simulations over beta, the RR's CI and X's CI.
Reporting rule (fixed before running): if the excess CI includes zero, Y is not reported as a
ratio; the ozone-attributable deaths and the excess are reported separately.

Scenarios: 2022-2025 (main, without the COVID summers) and 2020-2025 (check).
Outputs: results/resultY.csv, data/derived/weeklyDeaths.parquet (main scenario)
"""
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

import src.config as cfg

DEATHS_FILE = Path("data/processed/eurostatWeeklyDeaths/eurostatWeeklyDeaths.parquet")
HEATWAVE_FILE = Path("data/derived/heatwaves.parquet")
X_FILE = Path("results/resultX.csv")
WEEKLY_OUT = Path("data/derived/weeklyDeaths.parquet")
OUT_FILE = Path("results/resultY.csv")

SCENARIOS = {
    "2022_2025": cfg.MORTALITY_MAIN_YEARS,   # main
    "2020_2025": cfg.YEARS,                  # check, includes the COVID summers
}


def heatwave_weeks(heatwaves, city, years):
    """Heatwave days per Monday-starting week (May-Sep of `years`) and the set of affected weeks."""
    hw = heatwaves[(heatwaves["city"] == city) & heatwaves["is_heatwave"]
                   & heatwaves["date"].dt.month.isin(cfg.SUMMER_MONTHS)
                   & heatwaves["date"].dt.year.isin(years)]
    week_start = hw["date"] - pd.to_timedelta(hw["date"].dt.day_of_week, unit="D")
    days_per_week = week_start.value_counts()

    affected = set(days_per_week.index)
    for lag in range(1, cfg.MORTALITY_LAG_WEEKS + 1):           # deaths can follow by days
        affected |= {w + pd.Timedelta(weeks=lag) for w in days_per_week.index}
    return days_per_week, affected


def design(weeks):
    """Regression inputs: one level per year, a seasonal curve (2 sine/cosine waves), affected-week flag."""
    X = pd.get_dummies(weeks["year"], prefix="year", dtype=float)
    angle = 2 * np.pi * (weeks["week_start"].dt.day_of_year + 3) / 365.25   # middle of the week
    for k in (1, 2):
        X[f"sin{k}"] = np.sin(k * angle)
        X[f"cos{k}"] = np.cos(k * angle)
    X["affected"] = weeks["affected"].astype(float)
    return X


def analyse(city, years, deaths, heatwaves, x_row, rng):
    """Fit the heat model for one city and scenario, and compute the excess, ozone deaths and Y."""
    days_per_week, affected = heatwave_weeks(heatwaves, city, years)

    weeks = deaths[(deaths["city"] == city)].copy()
    weeks["year"] = weeks["week_start"].dt.year
    weeks = weeks[weeks["year"].isin(years)
                  & weeks["week_start"].dt.month.isin(cfg.MORTALITY_REFERENCE_MONTHS)].reset_index(drop=True)
    weeks["affected"] = weeks["week_start"].isin(affected)
    weeks["heatwave_days"] = weeks["week_start"].map(days_per_week).fillna(0).astype(int)

    X = design(weeks)
    model = sm.GLM(weeks["deaths"], X, family=sm.families.Poisson()).fit(scale="X2")   # quasi-Poisson
    beta, se = model.params["affected"], model.bse["affected"]

    # heat excess: affected-week deaths minus what they would have been without the heat
    observed_affected = weeks.loc[weeks["affected"], "deaths"].sum()
    excess = observed_affected * (1 - np.exp(-beta))
    excess_lo = observed_affected * (1 - np.exp(-(beta - 1.96 * se)))
    excess_hi = observed_affected * (1 - np.exp(-(beta + 1.96 * se)))

    # ozone-attributable deaths: AF applied to the deaths on heatwave days
    deaths_on_hw_days = (weeks["deaths"] * weeks["heatwave_days"] / 7).sum()
    af = 1 - 1 / cfg.O3_RR_PER_10 ** (x_row["estimate"] / 10)
    ozone_deaths = af * deaths_on_hw_days

    # simulations over beta, RR and delta
    n = cfg.N_SIMULATIONS
    rr_lo, rr_hi = cfg.O3_RR_PER_10_CI
    log_rr = rng.normal(np.log(cfg.O3_RR_PER_10), (np.log(rr_hi) - np.log(rr_lo)) / (2 * 1.96), n)
    delta = rng.normal(x_row["estimate"], (x_row["ci_high"] - x_row["ci_low"]) / (2 * 1.96), n)
    sim_ozone = (1 - np.exp(-log_rr * delta / 10)) * deaths_on_hw_days
    sim_excess = observed_affected * (1 - np.exp(-rng.normal(beta, se, n)))

    excess_clear = excess_lo > 0                      # reporting rule
    y = ozone_deaths / excess if excess_clear else np.nan
    y_lo, y_hi = (np.percentile(sim_ozone / sim_excess, [2.5, 97.5]) if excess_clear else (np.nan, np.nan))

    weeks["fitted"] = model.predict(X)
    weeks["without_heat"] = weeks["fitted"] * np.exp(-beta * weeks["affected"])
    weeks["city"] = city

    result = {
        "weeks_in_model": len(weeks), "affected_weeks": int(weeks["affected"].sum()),
        "heatwave_days": int(weeks["heatwave_days"].sum()), "dispersion": model.scale,
        "heat_effect_pct": 100 * (np.exp(beta) - 1),
        "heat_effect_pct_ci_low": 100 * (np.exp(beta - 1.96 * se) - 1),
        "heat_effect_pct_ci_high": 100 * (np.exp(beta + 1.96 * se) - 1),
        "observed_affected": observed_affected,
        "excess": excess, "excess_ci_low": excess_lo, "excess_ci_high": excess_hi,
        "deaths_on_heatwave_days": deaths_on_hw_days, "delta_ugm3": x_row["estimate"], "af_ozone": af,
        "ozone_deaths": ozone_deaths,
        "ozone_deaths_ci_low": np.percentile(sim_ozone, 2.5),
        "ozone_deaths_ci_high": np.percentile(sim_ozone, 97.5),
        "Y_reported": bool(excess_clear),
        "Y": y, "Y_ci_low": y_lo, "Y_ci_high": y_hi,
    }
    return result, weeks


if __name__ == "__main__":
    deaths = pd.read_parquet(DEATHS_FILE)
    heatwaves = pd.read_parquet(HEATWAVE_FILE)
    x = pd.read_csv(X_FILE)
    x = x[(x["dataset"] == "stations") & (x["metric"] == "X_within_station")].set_index("city")

    rng = np.random.default_rng(cfg.BOOTSTRAP_SEED)
    rows, weekly_main = [], []
    for scenario, years in SCENARIOS.items():
        for city in sorted(deaths["city"].unique()):
            result, weeks = analyse(city, years, deaths, heatwaves, x.loc[city], rng)
            rows.append({"scenario": scenario, "city": city, **result})
            if scenario == "2022_2025":
                weekly_main.append(weeks)

    WEEKLY_OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(weekly_main).to_parquet(WEEKLY_OUT, index=False)
    results = pd.DataFrame(rows)
    results.to_csv(OUT_FILE, index=False)
    print(results.round(3).T.to_string())
