"""
Figures for the paper and poster. Each function reads finished results (results/, data/derived/,
data/processed/) and only draws; nothing is recomputed here.

Run:  python -m src.figures.makeFigures      -> figures/fig1_... .png to fig5_... .png
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import Rectangle

import src.config as cfg

FIG_DIR = Path("figures")

# ---------- style ---------------------------------------------------------------------
# Each city keeps one colour in every figure (categorical slots 1 and 2 of the reference palette)
CITY_COLOR = {"bucharest": "#257de0", "cluj": "#f47230"}
CITY_NAME = {"bucharest": "Bucharest", "cluj": "Cluj-Napoca"}
INK, INK_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

# magnitude: one hue, light -> dark;  signed difference: blue <-> red with a neutral middle
SEQUENTIAL = LinearSegmentedColormap.from_list(
    "blue", ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
DIVERGING = LinearSegmentedColormap.from_list(
    "blue_red", ["#0e3d7e", "#519ced", "#efefef", "#ec4647", "#9c1f20"])

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"],
    "font.size": 10, "text.color": INK, "axes.labelcolor": INK_2, "axes.edgecolor": AXIS,
    "xtick.color": INK_2, "ytick.color": INK_2, "axes.titlesize": 11, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": False, "grid.color": GRID, "grid.linewidth": 0.8, "legend.frameon": False,
    "figure.facecolor": "white", "savefig.facecolor": "white", "savefig.dpi": 300,
})


def save(fig, name):
    FIG_DIR.mkdir(exist_ok=True)
    fig.savefig(FIG_DIR / name, bbox_inches="tight")
    plt.close(fig)
    print(f"saved figures/{name}")


# ---------- figure 1: station quality --------------------------------------------------

def _summer_days(year):
    """Number of calendar days in the study season (May-September) of one year."""
    months = cfg.SUMMER_MONTHS
    return pd.date_range(f"{year}-{months[0]:02d}-01", pd.Timestamp(year, months[-1], 1) + pd.offsets.MonthEnd(0)).size


def _signed(value):
    """A whole number with its sign, using a true minus sign (e.g. −20, +24)."""
    return f"{value:+.0f}".replace("-", "−")


def fig1_station_quality():
    """Data check as a grid of tiles, one per station and summer: filled = kept, outlined = left out
    (with the reason in words), nothing = no data. Agreement = correlation of daily MDA8 with CAMS."""
    import textwrap
    comp = pd.read_csv("results/eeaCamsComparison.csv")
    x_res = pd.read_csv("results/resultX.csv")
    years = list(cfg.YEARS)
    cities = ("bucharest", "cluj")

    kept = comp[comp["kept"]]
    bad = comp[~comp["kept"] & comp["reason"].str.startswith("excluded")]       # lost the pattern, reads low
    short = comp[~comp["kept"] & comp["reason"].str.startswith("coverage")]     # too few measured days

    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    fig.subplots_adjust(top=0.92, bottom=0.12)
    row_y, y = {}, 0.0
    for city in cities:
        ax.text(-0.08, y + 0.05, CITY_NAME[city], ha="right", va="center", fontsize=11.5,
                fontweight="bold", color=INK)
        y += 0.3
        for station in cfg.STATIONS[city]:
            row_y[station] = y
            ax.text(-0.08, y + 0.5, station, ha="right", va="center", fontsize=9.5, color=INK_2)
            y += 1
        y += 0.35

    for city in cities:
        for station in cfg.STATIONS[city]:
            for j, year in enumerate(years):
                row = comp[(comp["station"] == station) & (comp["year"] == year)]
                x0, y0, cx, cy = j + 0.04, row_y[station] + 0.05, j + 0.5, row_y[station] + 0.5
                if row.empty:
                    ax.text(cx, cy, "no data", ha="center", va="center", fontsize=8.5, color=INK_2)
                    continue
                r = row.iloc[0]
                if r["kept"]:
                    ax.add_patch(Rectangle((x0, y0), 0.92, 0.9, facecolor=_tint(CITY_COLOR[city], 0.72),
                                           edgecolor="none"))
                    ax.text(cx, cy - 0.13, "kept", ha="center", va="center", fontsize=10, color=INK)
                    ax.text(cx, cy + 0.19, f"agreement {r['correlation']:.2f}", ha="center", va="center",
                            fontsize=8, color=INK_2)
                else:
                    ax.add_patch(Rectangle((x0, y0), 0.92, 0.9, facecolor="white", edgecolor=INK, lw=1.4))
                    if r["reason"].startswith("coverage"):
                        lines = ("too few days", f"{r['nr_days']} of {_summer_days(year)} measured")
                    else:
                        lines = (f"{-r['bias']:.0f} below the model", f"agreement {r['correlation']:.2f}")
                    ax.text(cx, cy - 0.23, "left out", ha="center", va="center", fontsize=10,
                            fontweight="bold", color=INK)
                    ax.text(cx, cy + 0.03, lines[0], ha="center", va="center", fontsize=8, color=INK)
                    ax.text(cx, cy + 0.26, lines[1], ha="center", va="center", fontsize=8, color=INK)

    for j, year in enumerate(years):
        ax.text(j + 0.5, -0.45, str(year), ha="center", va="center", fontsize=11, color=INK)
    ax.set_xlim(0, len(years))
    ax.set_ylim(y - 0.3, -0.7)
    ax.axis("off")

    fig.suptitle(f"Most station summers agree closely with the air-quality model; {len(bad) + len(short)} were left out",
                 x=0.125, y=1.14, ha="left", fontweight="bold", fontsize=13)
    fig.text(0.125, 0.94, textwrap.fill(
        "Each tile is one ozone station in one summer (May–September). We compared its daily ozone with CAMS, a "
        "European computer model of air quality. Agreement (correlation) = how closely the station's day-to-day ups "
        "and downs follow the model: 1 = perfectly, 0 = not at all. Kept summers: "
        f"{kept['correlation'].min():.2f} to {kept['correlation'].max():.2f}; left out for quality: "
        f"{bad['correlation'].min():.2f} to {bad['correlation'].max():.2f}. Below the model = average difference in "
        "µg/m³ (micrograms of ozone per cubic metre of air).", 112),
        fontsize=9.5, color=INK_2, ha="left", va="bottom", linespacing=1.5)

    worst = kept.loc[kept["bias"].idxmin()]
    sens = x_res[x_res["dataset"] == f"stations_without_{worst['station']}_{worst['year']}"]
    sens_text = ""
    if not sens.empty:
        city = next(c for c, s in cfg.STATIONS.items() if worst["station"] in s)
        main_x = x_res[(x_res["dataset"] == "stations") & (x_res["city"] == city) & (x_res["metric"] == "X_within_station")]
        alt_x = sens[(sens["city"] == city) & (sens["metric"] == "X_within_station")]
        sens_text = (f" Example: {worst['station']} {worst['year']} follows the model's ups and downs "
                     f"({worst['correlation']:.2f}) but sits about {-worst['bias']:.0f} below it; leaving it out changes "
                     f"{CITY_NAME[city]}'s ozone rise only from +{main_x['estimate'].iloc[0]:.1f} to "
                     f"+{alt_x['estimate'].iloc[0]:.1f} µg/m³.")
    note = (f"Left out: {len(bad)} summers that lost the model's day-to-day pattern and read "
            f"{-bad['bias'].max():.0f}–{-bad['bias'].min():.0f} µg/m³ below it. Most were also confirmed without the "
            "model: another station in the city or a rural station read normally, or values were implausible (about "
            f"10 µg/m³ in mid-July). {len(short)} more had ozone on fewer than {100 * cfg.MIN_MDA_VALIDITY:.0f}% of days. "
            f"A station can sit steadily above or below the model (kept summers: {_signed(kept['bias'].min())} to "
            f"{_signed(kept['bias'].max())}) and still be fine, because each station is only compared with itself "
            "within a summer." + sens_text +
            " CAMS is smoother than a station, not perfect, and may itself use some station data.")
    fig.text(0.125, 0.07, textwrap.fill(note, 165), fontsize=8.5, color=INK_2, ha="left", va="top", linespacing=1.4)
    save(fig, "fig1_station_quality.png")


# ---------- figure 2: heatwave days and station mix ------------------------------------

def fig2_heatwaves_and_stations():
    """Heatwave days per summer, split into days with and without usable ozone data (top), and the
    ozone stations of each summer as squares, one row per city: filled = usable, outlined = left out (bottom)."""
    import textwrap
    from matplotlib.legend_handler import HandlerTuple
    years = list(cfg.YEARS)
    cities = ("bucharest", "cluj")

    hw = pd.read_parquet("data/derived/heatwaves.parquet")
    hw = hw[hw["is_heatwave"] & hw["date"].dt.month.isin(cfg.SUMMER_MONTHS) & hw["date"].dt.year.isin(years)]
    oz = pd.read_parquet("data/processed/eeaOzone/eeaOzoneMeasurements.parquet")
    kept = oz[oz["kept"]]
    with_ozone = hw.merge(kept[["city", "date"]].drop_duplicates(), on=["city", "date"], how="inner")

    def per_year(df):
        return (df.groupby(["city", df["date"].dt.year]).size().unstack(0)
                  .reindex(index=years, columns=list(cities)).fillna(0).astype(int))
    days, days_oz = per_year(hw), per_year(with_ozone)          # a summer without heatwaves counts as 0
    present = oz.groupby(["city", "year"])["station"].unique()
    usable = kept.groupby(["city", "year"])["station"].unique()

    # the main result's heatwave-day count must equal the solid parts added up
    x_res = pd.read_csv("results/resultX.csv")
    x_days = x_res[(x_res["dataset"] == "stations") & (x_res["metric"] == "X_within_station")].set_index("city")
    for city in cities:
        assert days_oz[city].sum() == x_days.loc[city, "n_heatwave_days"], "heatwave days with ozone do not match"

    fig, (top, bottom) = plt.subplots(2, 1, figsize=(10, 6.6), sharex=True,
                                      gridspec_kw={"height_ratios": [3, 1.1], "hspace": 0.42})
    x = np.arange(len(years))
    width, gap = 0.36, 0.04
    for k, city in enumerate(cities):
        offset = (k - 0.5) * (width + gap)
        solid, total = days_oz[city].values, days[city].values
        top.bar(x + offset, solid, width, color=CITY_COLOR[city])
        top.bar(x + offset, total - solid, width, bottom=solid, color=_tint(CITY_COLOR[city], 0.65))
        for xi, s, t in zip(x + offset, solid, total):         # "6 of 21" = 6 heatwave days with ozone, of 21
            top.annotate(f"{s} of {t}" if s < t else f"{t}", (xi, t), xytext=(0, 3), textcoords="offset points",
                         ha="center", va="bottom", fontsize=10.5, color=INK)

        # bottom: one row per city, one square per station that reported ozone that summer
        row = 1 - k
        for xi, year in zip(x, years):
            names = list(present.get((city, year), []))
            ok = set(usable.get((city, year), []))
            names.sort(key=lambda s: s not in ok)                 # usable stations first
            for n, station in enumerate(names):
                sx = xi - 0.25 + n * 0.18
                bottom.add_patch(Rectangle((sx, row - 0.3), 0.14, 0.6,
                                           facecolor=CITY_COLOR[city] if station in ok else "white",
                                           edgecolor=CITY_COLOR[city], lw=1.4))
        bottom.text(-0.62, row, CITY_NAME[city], ha="right", va="center", fontsize=10.5, color=INK)

    top.set_ylabel("Heatwave days")
    top.set_ylim(0, days.values.max() * 1.15)
    top.tick_params(axis="x", length=0, labelbottom=True, labelsize=10.5, labelcolor=INK)
    solid_handles = tuple(Rectangle((0, 0), 1, 1, color=CITY_COLOR[c]) for c in cities)
    pale_handles = tuple(Rectangle((0, 0), 1, 1, color=_tint(CITY_COLOR[c], 0.65)) for c in cities)
    top.legend([solid_handles, pale_handles],
               ["heatwave days with ozone data (Bucharest, Cluj-Napoca)", "heatwave days without usable ozone data"],
               handler_map={tuple: HandlerTuple(ndivide=None, pad=0.3)}, loc="upper left", fontsize=9.5,
               handlelength=2.6)
    top.set_title("Heatwave days in each summer (May–September)", loc="left", pad=10)
    top.text(1.0, 1.02, "“6 of 21” = 6 days with ozone data, out of 21 heatwave days", transform=top.transAxes,
             ha="right", va="bottom", fontsize=9, color=INK_2)

    bottom.set_xlim(-0.55, len(years) - 0.45)
    bottom.set_ylim(-0.6, 1.6)
    bottom.set_yticks([])
    for side in ("left", "bottom"):
        bottom.spines[side].set_visible(False)
    bottom.tick_params(axis="x", length=0, labelsize=10.5, labelcolor=INK)
    bottom.set_xticks(x, years)
    bottom.set_title("Ozone stations in each summer", loc="left", pad=10)
    filled = tuple(Rectangle((0, 0), 1, 1, facecolor=CITY_COLOR[c], edgecolor=CITY_COLOR[c]) for c in cities)
    empty = tuple(Rectangle((0, 0), 1, 1, facecolor="white", edgecolor=CITY_COLOR[c], lw=1.4) for c in cities)
    bottom.legend([filled, empty], ["usable station", "station left out by the quality check"],
                  handler_map={tuple: HandlerTuple(ndivide=None, pad=0.3)}, loc="lower right",
                  bbox_to_anchor=(1.0, 1.0), ncol=2, fontsize=9.5, handlelength=2.2, borderaxespad=0.2)

    peak = years[int(np.argmax(days["bucharest"]))]
    n_peak = {c: len(usable.get((c, peak), [])) for c in cities}
    per_city = ("one usable ozone station per city" if set(n_peak.values()) == {1} else
                "few usable ozone stations")
    fig.suptitle(f"The summer with the most heatwave days, {peak}, rests on {per_city}",
                 x=0.1, y=1.09, ha="left", fontweight="bold", fontsize=13)
    b_peak = usable.get(("bucharest", peak), [])
    fig.text(0.1, 0.955, textwrap.fill(
        "Heatwave day: part of a run of at least 3 days hotter than 9 in 10 days at that time of year (compared "
        f"with 1991–2020). Cluj-Napoca has ozone data on only {days_oz.loc[peak, 'cluj']} of its "
        f"{days.loc[peak, 'cluj']} heatwave days in {peak}. Bucharest {peak} gives {days_oz.loc[peak, 'bucharest']} "
        f"of the {days_oz['bucharest'].sum()} heatwave days in the ozone result (all solid parts added up), "
        + (f"all from one station ({b_peak[0]}), " if len(b_peak) == 1 else "") +
        "so it weighs a lot.", 118),
        fontsize=9.5, color=INK_2, ha="left", va="bottom", linespacing=1.5)

    note = ("Fewer stations = less sure: one faulty station can tip a summer. Stations also read a little differently, "
            "so averaging a set that changes from summer to summer would mix those differences into the heatwave "
            "comparison; the ozone result therefore compares each station with itself. Heatwaves from ERA5-Land daily "
            "maximum temperature. Six summers are too few to speak of a trend. The deaths result uses 2022–2025 only.")
    fig.text(0.1, 0.02, textwrap.fill(note, 160), fontsize=8.5, color=INK_2, ha="left", va="top", linespacing=1.4)
    save(fig, "fig2_heatwaves_and_stations.png")


# ---------- figure 3: result X ---------------------------------------------------------

def _tint(color, white_share=0.6):
    """A lighter version of a colour (mixed with white), used for 'other summer days'."""
    from matplotlib.colors import to_rgb
    return tuple(c + (1 - c) * white_share for c in to_rgb(color))


def _paired_bars(ax, pairs, value_labels, headlines, counts=None, city_notes=None):
    """Per city: a light bar (other summer days) and a full-colour bar (heatwave days) with the value
    on top (and an optional small 'k of n' count under it). Above each pair, at the same height for
    both cities, a headline: first line bold (the result), the other lines grey (range, caveats)."""
    cities = ("bucharest", "cluj")
    centre = {"bucharest": 0.0, "cluj": 1.3}          # wide gap so the two headlines never touch
    for city in cities:
        i = centre[city]
        other, heat = pairs[city]
        bars = ((-0.21, other, _tint(CITY_COLOR[city]), "normal"), (0.21, heat, CITY_COLOR[city], "bold"))
        for k, (dx, value, color, weight) in enumerate(bars):
            ax.bar(i + dx, value, 0.38, color=color)
            lift = 3
            if counts:
                ax.annotate(counts[city][k], (i + dx, value), xytext=(0, 3), textcoords="offset points",
                            ha="center", va="bottom", fontsize=8, color=INK_2)
                lift = 15
            ax.annotate(value_labels[city][k], (i + dx, value), xytext=(0, lift), textcoords="offset points",
                        ha="center", va="bottom", fontsize=10.5, color=INK, fontweight=weight)
        for n, line in enumerate(headlines[city]):
            ax.annotate(line, (i, 1.0), xycoords=ax.get_xaxis_transform(),
                        xytext=(0, 0 if n == 0 else -4 - 13 * n), textcoords="offset points", ha="center",
                        va="top", fontsize=11 if n == 0 else 8.5, color=INK if n == 0 else INK_2,
                        fontweight="bold" if n == 0 else "normal")

    ax.set_xticks([centre[c] + dx for c in cities for dx in (-0.21, 0.21)],
                  ["other\nsummer days", "heatwave\ndays"] * 2, fontsize=8.5)
    ax.tick_params(axis="x", length=0, pad=4)
    for city in cities:
        i = centre[city]
        ax.annotate(CITY_NAME[city], (i, 0), xycoords=ax.get_xaxis_transform(), xytext=(0, -34),
                    textcoords="offset points", ha="center", va="top", fontsize=11, fontweight="bold", color=INK)
        if city_notes:
            ax.annotate(city_notes[city], (i, 0), xycoords=ax.get_xaxis_transform(), xytext=(0, -52),
                        textcoords="offset points", ha="center", va="top", fontsize=8, color=INK_2)
    ax.set_xlim(-0.6, 1.9)


def _station_day_counts(threshold):
    """Station-days above `threshold` and all station-days, per city and heatwave flag (kept station data).
    Only counts rows; the shares themselves come from results/resultX.csv."""
    oz = pd.read_parquet("data/processed/eeaOzone/eeaOzoneMeasurements.parquet")
    hw = pd.read_parquet("data/derived/heatwaves.parquet")[["city", "date", "is_heatwave"]]
    oz = oz[oz["kept"]].merge(hw, on=["city", "date"], how="left")
    return {(city, flag): (int((g["mda8"] > threshold).sum()), len(g))
            for (city, flag), g in oz.groupby(["city", "is_heatwave"])}


def fig3_result_x():
    """Result X in plain bars: typical ozone on other summer days vs heatwave days (left) and how often
    station-days exceeded the EU target value (right); each result and its range written in words."""
    import textwrap
    res = pd.read_csv("results/resultX.csv")

    def get(dataset, city, metric):
        return res[(res["dataset"] == dataset) & (res["city"] == city) & (res["metric"] == metric)].iloc[0]

    cities = ("bucharest", "cluj")
    eu = cfg.O3_THRESHOLD_EU
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 5), gridspec_kw={"wspace": 0.3})

    # left: typical MDA8. Both bars use the main estimate's averaging (other = 100 * diff / pct); labels are
    # rounded so that heatwave label = other label + increase label exactly.
    pairs, value_labels, headlines, day_notes = {}, {}, {}, {}
    for city in cities:
        r = get("stations", city, "X_within_station")
        pct = get("stations", city, "X_within_station_pct")["estimate"]
        other = 100 * r["estimate"] / pct
        pairs[city] = (other, other + r["estimate"])
        value_labels[city] = (f"{other:.1f}", f"{round(other, 1) + round(r['estimate'], 1):.1f}")
        headlines[city] = [f"+{r['estimate']:.1f} µg/m³  (+{pct:.0f}%)",
                           "probably between", f"+{r['ci_low']:.0f} and +{r['ci_high']:.0f} µg/m³"]
        day_notes[city] = f"{r['n_heatwave_days']} heatwave and {r['n_other_days']} other\ndays with ozone data"
    _paired_bars(left, pairs, value_labels, headlines, city_notes=day_notes)
    left.set_ylim(0, 150)
    left.set_yticks(range(0, 101, 50))
    left.set_ylabel("Ozone, µg/m³\n(highest 8-hour average of the day)")
    left.set_title("Typical ozone level", loc="left", pad=26)
    left.text(0, 1.035, "each station compared with itself in the same summer", transform=left.transAxes,
              fontsize=8.5, color=INK_2, va="bottom")

    # right: share of station-days above the EU target value, with the counts behind each share
    counts = _station_day_counts(eu)
    pairs, value_labels, headlines, count_labels = {}, {}, {}, {}
    for city in cities:
        other = get("stations", city, f"share_above_{eu}_other")["estimate"]
        heat = get("stations", city, f"share_above_{eu}_heatwave")["estimate"]
        for share, flag in ((other, False), (heat, True)):      # the counts must give the reported shares
            above, total = counts[(city, flag)]
            assert abs(above / total - share) < 1e-9, "station-day counts do not match resultX.csv"
        ratio = get("stations", city, f"ratio_above_{eu}")
        pairs[city] = (100 * other, 100 * heat)
        value_labels[city] = (f"{100 * other:.1f}%", f"{100 * heat:.1f}%")
        count_labels[city] = tuple(f"{counts[(city, f)][0]} of {counts[(city, f)][1]:,}" for f in (False, True))
        headlines[city] = [f"{ratio['estimate']:.1f} times as often",
                           "probably between", f"{ratio['ci_low']:.1f}× and {ratio['ci_high']:.1f}×"]
        if counts[(city, True)][1] < 100:
            headlines[city].append(f"only {counts[(city, True)][1]} heatwave station-days:")
            headlines[city].append("very uncertain")
    _paired_bars(right, pairs, value_labels, headlines, counts=count_labels)
    right.set_ylim(0, 40)
    right.set_yticks(range(0, 21, 10), [f"{v}%" for v in range(0, 21, 10)])
    right.set_ylabel(f"Share of station-days above {eu} µg/m³")
    right.set_title(f"Days above the EU target value ({eu} µg/m³)", loc="left", pad=26)
    right.text(0, 1.035, "share of station-days (one station on one day)", transform=right.transAxes,
               fontsize=8.5, color=INK_2, va="bottom")

    fig.suptitle("Ground-level ozone is higher on heatwave days in both cities",
                 x=0.075, y=1.13, ha="left", fontweight="bold", fontsize=13)
    fig.text(0.075, 1.0, "Ozone near the ground is harmful to breathe. Measured at ground stations, "
             "May–September 2020–2025; µg/m³ = micrograms of ozone per cubic metre of air.\n"
             f"The EU target value ({eu} µg/m³) applies to single days: it should not be exceeded on more than "
             "25 days a year (3-year average), so the right panel counts days above it.",
             fontsize=9, color=INK_2, ha="left", va="bottom", linespacing=1.5)

    checks = {c: (get("stations", c, "X_city_mean")["estimate"],
                  get("cams_city_centre", c, "X_within_station")["estimate"]) for c in cities}
    note = ("Heatwave day: part of a run of at least 3 days hotter than 9 in 10 days at that time of year "
            "(ERA5-Land daily maximum temperature, 1991–2020). Left: summers weighted by their heatwave days, "
            "for both bars. 'Probably between' = 95% confidence interval (bootstrap over calendar weeks); "
            "ratios use unrounded shares. Checks of the increase: city mean of all stations "
            f"+{checks['bucharest'][0]:.1f} (Bucharest) and +{checks['cluj'][0]:.1f} µg/m³ (Cluj-Napoca; the city "
            "mean also reflects changes in which stations ran each summer); CAMS air-quality model at the city "
            f"centre, 2019–2025: +{checks['bucharest'][1]:.1f} and +{checks['cluj'][1]:.1f} µg/m³. "
            f"The right panel uses stations only (CAMS at the Cluj-Napoca centre never exceeds {eu}).")
    fig.text(0.075, -0.13, textwrap.fill(note, 190), fontsize=8.5, color=INK_2, ha="left", va="top",
             linespacing=1.4)
    save(fig, "fig3_result_x.png")


# ---------- figure 4: satellite maps ---------------------------------------------------

def fig4_satellite_maps():
    """Heatwave-minus-other-days difference of NO2 and HCHO around each city."""
    maps = np.load("data/derived/satelliteMaps.npz")
    lons, lats = maps["lons"], maps["lats"]
    lon_edges = np.append(lons - 0.0175, lons[-1] + 0.0175)
    lat_edges = np.append(lats + 0.0175, lats[-1] - 0.0175)
    crops = {"bucharest": (25.3, 26.6, 44.0, 44.95), "cluj": (23.3, 24.15, 46.35, 47.0)}
    gases = {"no2": "NO₂", "hcho": "HCHO"}

    fig, axes = plt.subplots(2, 2, figsize=(9, 7.2), gridspec_kw={"wspace": 0.25, "hspace": 0.3})
    for row, (gas, gas_name) in enumerate(gases.items()):
        # one symmetric colour range per gas, shared by both cities
        values = np.concatenate([maps[f"{c}_{gas}_diff"].ravel() for c in crops])
        limit = np.nanpercentile(np.abs(values), 99)
        norm = TwoSlopeNorm(vcenter=0, vmin=-limit, vmax=limit)
        for col, (city, (lon0, lon1, lat0, lat1)) in enumerate(crops.items()):
            ax = axes[row, col]
            mesh = ax.pcolormesh(lon_edges, lat_edges, maps[f"{city}_{gas}_diff"], cmap=DIVERGING, norm=norm)
            b = cfg.CITY_BOXES[city]
            ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fill=False, edgecolor=INK, lw=1.5))
            ax.set_xlim(lon0, lon1); ax.set_ylim(lat0, lat1)
            ax.set_aspect(1 / np.cos(np.radians((lat0 + lat1) / 2)))
            ax.set_title(f"{gas_name}, {CITY_NAME[city]}", loc="left")
            ax.tick_params(labelsize=8)
            for side in ("top", "right"):
                ax.spines[side].set_visible(True)
        cbar = fig.colorbar(mesh, ax=axes[row, :], fraction=0.03, pad=0.03)
        cbar.set_label(f"{gas_name}: heatwave − other days\n(µmol/m²)")
        cbar.outline.set_visible(False)

    fig.suptitle("Sentinel-5P: change on heatwave days (boxes = city areas used for the city values)",
                 x=0.12, ha="left", fontweight="bold", fontsize=11)
    save(fig, "fig4_satellite_maps.png")


# ---------- figure 5: result Y ---------------------------------------------------------

def fig5_result_y():
    """Result Y in two steps (main scenario 2022-2025): deaths linked to the extra ozone as plain bars
    (top), then the ozone share of the extra deaths in heatwave weeks as a plain number per city
    (bottom), given only where those extra deaths are clearly above zero."""
    import textwrap
    res = pd.read_csv("results/resultY.csv")
    main = res[res["scenario"] == "2022_2025"].set_index("city")
    check = res[res["scenario"] == "2020_2025"].set_index("city")
    x_res = pd.read_csv("results/resultX.csv")
    x_days = x_res[(x_res["dataset"] == "stations") & (x_res["metric"] == "X_within_station")].set_index("city")
    cities = ("bucharest", "cluj")
    row_names = {"bucharest": "Bucharest", "cluj": "Cluj\n(county deaths)"}

    fig, (top, bottom) = plt.subplots(2, 1, figsize=(10.5, 6.2),
                                      gridspec_kw={"height_ratios": [1, 1.25], "hspace": 0.6})

    # top: ozone-linked deaths as plain bars on one axis, with the share of all deaths they are
    for y, city in enumerate(cities):
        r = main.loc[city]
        top.barh(y, r["ozone_deaths"], 0.5, color=CITY_COLOR[city])
        x = r["ozone_deaths"] + 2
        top.text(x, y + 0.02, f"about {r['ozone_deaths']:.0f} deaths", va="bottom", fontsize=12,
                 fontweight="bold", color=INK)
        top.text(x, y + 0.08, f"probably between {r['ozone_deaths_ci_low']:.0f} and {r['ozone_deaths_ci_high']:.0f};  "
                 f"{100 * r['af_ozone']:.2f}% of about {round(r['deaths_on_heatwave_days'], -1):,.0f} estimated deaths "
                 f"on {r['heatwave_days']} heatwave days", va="top", fontsize=9.5, color=INK_2)
    top.set_xlim(0, 200)
    top.set_xticks(range(0, 101, 25))
    top.spines["bottom"].set_bounds(0, 100)
    top.set_xlabel("Deaths", loc="left")          # no gridlines: values are written beside the bars
    top.set_ylim(1.55, -0.55)
    top.set_title("1.  Deaths linked to the extra ozone on heatwave days", loc="left", pad=10)

    # bottom: the share as a plain number in a light tile per city; "can't tell" where the excess is unclear
    for y, city in enumerate(cities):
        r = main.loc[city]
        bottom.add_patch(Rectangle((0, y - 0.44), 100, 0.88, facecolor="#f4f4f4", edgecolor="none"))
        if r["Y_reported"]:
            big = f"about {100 * r['Y']:.0f}%"
            lines = (f"About {r['ozone_deaths']:.0f} ozone-linked deaths, compared with about {r['excess']:.0f} extra deaths "
                     f"in heatwave weeks\n(probably between {r['excess_ci_low']:.0f} and {r['excess_ci_high']:.0f}). "
                     f"The share is probably between {100 * r['Y_ci_low']:.1f}% and {100 * r['Y_ci_high']:.0f}%.")
            note = ("This range comes from varying both numbers together, not from dividing their ranges;\n"
                    f"its upper end is poorly known (only {r['affected_weeks']} heatwave weeks).")
        else:
            big = "can't tell"
            lines = (f"The {r['ozone_deaths']:.0f} above come from ozone levels and the published estimate.\n"
                     "A share also needs a clear number of extra deaths in heatwave weeks.\n"
                     f"Here that number is unclear: anywhere from {-r['excess_ci_low']:.0f} fewer to "
                     f"{r['excess_ci_high']:,.0f} more.")
            note = None
        bottom.text(1.5, y, big, va="center", fontsize=17, fontweight="bold", color=INK)
        if note is None:
            bottom.text(21, y, lines, va="center", fontsize=9.5, color=INK, linespacing=1.5)
        else:
            bottom.annotate(lines, (21, y), xytext=(0, 1), textcoords="offset points", va="bottom",
                            fontsize=9.5, color=INK, linespacing=1.5)
            bottom.annotate(note, (21, y), xytext=(0, -5), textcoords="offset points", va="top",
                            fontsize=8.5, color=INK_2, linespacing=1.4)
        if not r["Y_reported"]:
            bottom.text(1.5, y + 0.3, "(too uncertain)", va="center", fontsize=9.5, color=INK_2)
    bottom.set_xlim(0, 100)
    bottom.set_ylim(1.5, -0.5)
    for side in ("bottom", "left"):
        bottom.spines[side].set_visible(False)
    bottom.set_xticks([])
    bottom.set_title("2.  What share of the extra deaths in heatwave weeks is that?", loc="left", pad=24)
    bottom.text(0, 1.02, "Extra deaths = more deaths than in the other April–October weeks of the same year.   "
                "Heatwave week = a week with a heatwave day, plus the week after.",
                transform=bottom.transAxes, fontsize=9, color=INK_2, va="bottom")

    for ax in (top, bottom):
        ax.set_yticks([0, 1], [row_names[c] for c in cities], fontsize=11, color=INK)
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)

    fig.suptitle(f"Estimated deaths linked to the extra ozone on heatwave days: about "
                 f"{main.loc['bucharest', 'ozone_deaths']:.0f} in Bucharest, {main.loc['cluj', 'ozone_deaths']:.0f} in Cluj",
                 x=0.125, y=1.16, ha="left", fontweight="bold", fontsize=13)
    rr_pct = 100 * (cfg.O3_RR_PER_10 - 1)
    fig.text(0.125, 1.06, "Summers 2022–2025 (2020 and 2021 left out because of COVID)",
             fontsize=10.5, color=INK, ha="left", va="bottom")
    fig.text(0.125, 0.985,
             "An estimate, not people counted one by one: in a published study, each extra 10 µg/m³ of ozone\n"
             f"is associated with about {rr_pct:.2f}% more deaths per day (Orellano et al. 2020).",
             fontsize=9.5, color=INK_2, ha="left", va="bottom", linespacing=1.5)

    if not check["Y_reported"].any():
        check_text = (f"{check.loc['bucharest', 'ozone_deaths']:.0f} and {check.loc['cluj', 'ozone_deaths']:.0f} "
                      "ozone-linked deaths; no share in either city.")
    else:
        check_text = ";  ".join(f"{CITY_NAME[c]} {check.loc[c, 'ozone_deaths']:.0f} ozone-linked deaths, "
                                + (f"share {100 * check.loc[c, 'Y']:.1f}%" if check.loc[c, "Y_reported"] else "no share")
                                for c in cities) + "."
    note = ("Deaths: Eurostat weekly deaths for Bucharest (RO321) and Cluj county (RO113, includes Cluj-Napoca); "
            "ozone rise from Fig. 3 (Cluj-Napoca and Bucharest stations, 2020–2025). Ozone-linked deaths are on "
            "heatwave days; extra deaths are over heatwave weeks plus the following week, compared with the other "
            "April–October weeks of the same year. Fig. 5 counts all heatwave days of 2022–2025 "
            f"({main.loc['bucharest', 'heatwave_days']} and {main.loc['cluj', 'heatwave_days']}); Fig. 3 counts "
            "heatwave days with ozone measurements, 2020–2025 "
            f"({x_days.loc['bucharest', 'n_heatwave_days']} and {x_days.loc['cluj', 'n_heatwave_days']}). "
            "'Probably between' = 95% interval. With 2020–2021 included: " + check_text)
    fig.text(0.125, 0.06, textwrap.fill(note, 155), fontsize=8.5, color=INK_2, ha="left", va="top",
             linespacing=1.4)
    save(fig, "fig5_result_y.png")


if __name__ == "__main__":
    fig1_station_quality()
    fig2_heatwaves_and_stations()
    fig3_result_x()
    fig4_satellite_maps()
    fig5_result_y()
