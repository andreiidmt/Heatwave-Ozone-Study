STATIONS = {
    "bucharest": ["RO0065A", "RO0071A", "RO0229A"],
    "cluj": ["RO0074A", "RO0075A", "RO0232A"],
}

# 2019 dropped: no Bucharest background station has valid 2019 ozone in EEA E1a.
YEARS = [2020, 2021, 2022, 2023, 2024, 2025]

SUMMER_MONTHS = [5, 6, 7, 8, 9]

#every faulty case (Bucharest 2024, Cluj 2024, Cluj 2025) is in the 2024–2025 data,
# which Romania delivered to the EEA in one batch on 27 August 2026. It’s all marked “verified”,
# but that batch looks less reliable than earlier years.

EXCLUDED_STATION_SUMMERS = {
    ("RO0065A", 2024): "reads ~25-30 µg/m³ low vs RO0229A and RO0072A; ~10 µg/m³ late Sep",
    ("RO0071A", 2024): "reads ~40-60 µg/m³ low May-Jul; poor agreement with other stations",
    ("RO0075A", 2024): "reads ~50 µg/m³ low vs RO0232A Jun-Jul",
    ("RO0074A", 2025): "no longer follows CAMS (r = 0.19 vs 0.81-0.95 before); MDA8 ~10 µg/m³ mid-July",
    ("RO0075A", 2025): "no longer follows CAMS (r = 0.06 vs 0.85-0.98 before); reads ~40 µg/m³ low",
}
#Exclude summers with a MDA8 share of valid days of less than 75%
MIN_MDA_VALIDITY = 0.75

CITIES_COORDINATES = {
    "cluj": {"lat": 46.77, "lon": 23.60},
    "bucharest": {"lat": 44.43, "lon": 26.10},
}

#For defining a heatwave, we'll look at the data from 1991 to 2020,
# using the Perkins & Alexander (2013), “CTX90pct” standard:
# - a heatwave must exceed the calendar-day 90th percentile for at least 3 consecutive days
# - the threshold for a given calendar day is calculated using a 15-day window centered on that day


BASELINE_CLIMATE = (1991,2020)
HEATWAVE_PERCENTILE = 90
HEATWAVE_WINDOW_DAYS = 15
HEATWAVE_MIN_DAYS = 3

STATIONS_COORDINATES = {
    "RO0065A": {"lat": 44.4473, "lon": 26.0367},
    "RO0071A": {"lat": 44.3492, "lon": 26.0308},
    "RO0229A": {"lat": 44.4917, "lon": 26.0307},
    "RO0074A": {"lat": 46.7750, "lon": 23.5966},
    "RO0075A": {"lat": 46.7654, "lon": 23.5503},
    "RO0232A": {"lat": 46.8439, "lon": 23.7758},
}

# Area read from Sentinel-5P: both cities and their surroundings (lon_min, lat_min, lon_max, lat_max)
S5P_BOX = (23.3, 44.0, 26.6, 47.0)

# City boxes for the satellite averages (lon_min, lat_min, lon_max, lat_max)
CITY_BOXES = {
    "bucharest": (25.9, 44.3, 26.3, 44.6),
    "cluj": (23.4, 46.7, 23.8, 46.85),
}

# Sentinel-5P quality filters, on the files' 0-100 qa_value scale
# (product guidance: qa >= 0.75 for NO2, qa >= 0.5 for HCHO)
S5P_MIN_QA = {"L2__NO2___": 75, "L2__HCHO__": 50}

# Minimum share of a city box with valid satellite pixels for a day to count
S5P_MIN_BOX_COVERAGE = 0.25

# Stricter cloud rules for the satellite coverage check (share of the city box that must be valid)
S5P_COVERAGE_CHECKS = [0.25, 0.50, 0.75, 0.90]

# Ozone thresholds (MDA8, µg/m³): EU target value (main) and WHO 2021 guideline (sensitivity)
O3_THRESHOLD_EU = 120
O3_THRESHOLD_WHO = 100

# Bootstrap for confidence intervals
N_BOOTSTRAP = 2000
BOOTSTRAP_SEED = 42

# Ozone and all-cause mortality: Orellano et al. 2020, Environment International 142, 105876,
# RR per 10 µg/m³ of MDA8 ozone (short-term exposure)
O3_RR_PER_10 = 1.0043
O3_RR_PER_10_CI = (1.0034, 1.0052)

# Weekly deaths. Heatwave excess is estimated against the same year's other weeks
# (a level per year), not against a 2015-2019 trend: that trend puts 2023-2025 deaths
# 5-9% too high all year (shrinking population, post-COVID), and 2020-2021 carry COVID waves.
MORTALITY_REFERENCE_MONTHS = [4, 5, 6, 7, 8, 9, 10]   # weeks used to fit each year's level
MORTALITY_MAIN_YEARS = [2022, 2023, 2024, 2025]       # main scenario: without the COVID summers
MORTALITY_LAG_WEEKS = 1
N_SIMULATIONS = 10000