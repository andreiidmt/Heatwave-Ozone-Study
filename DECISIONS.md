# Decisions, and why I made them

A study like this is mostly a long chain of small choices. Here they all are, so anyone (including future me) can see what was done and why. If you disagree with one, you can usually change it in `src/config.py` and rerun.

## Which years

**2020–2025, May to September.** I wanted 2019 too, but none of the Bucharest city stations had any usable ozone data that summer. The only Bucharest-area station with 2019 data was RO0072A in Balotești, a rural station outside the city that didn't track the city stations well, so I didn't use it as a stand-in. Cluj had 2019 data, but I dropped 2019 for both cities so they're compared over the same summers. The CAMS model does cover 2019, so it shows up in the CAMS check.

## Which ozone stations

Only **urban or suburban "background" stations**, meaning not right next to busy roads or factories. Fresh traffic exhaust actually eats ozone locally, so traffic stations would give a distorted picture. I took the station types and coordinates from the EEA station metadata (Zenodo record 17085064).

- Bucharest: RO0065A, RO0071A, RO0229A (RO0071A is suburban, in Măgurele just south of the city)
- Cluj-Napoca: RO0074A, RO0075A, RO0232A (RO0232A is suburban, about 16 km east of the centre)

## How ozone is measured (MDA8)

I follow the EU rules: average the hourly values over every 8-hour window (it needs at least 6 of the 8 hours), then take the highest window of each day (it needs at least 18 of the 24 windows). Two details matter:

- **Bad hours become "missing", not deleted.** If you delete them, you also lose the 8-hour windows ending at those hours, and on some days that lowered the result by up to 9 µg/m³.
- **Days are UTC calendar days**, the same as the temperature data. Ozone peaks in the afternoon, so where exactly midnight falls barely matters.

## Throwing out bad station data

This was the biggest surprise of the project. Some station data marked as "verified" by the EEA was clearly broken. I first spotted it by plotting the stations of a city on top of each other, then confirmed it two ways: against a rural station (RO0072A) and against the CAMS air-quality model, which acts as a referee (not a fully independent one, since it may use some station data itself).

| Station | Summer | What was wrong |
|---|---|---|
| RO0065A (Bucharest) | 2024 | reads 25–30 µg/m³ too low, ~10 µg/m³ in late September |
| RO0071A (Bucharest) | 2024 | reads 40–60 µg/m³ too low, stops following the others |
| RO0075A (Cluj) | 2024 | reads ~50 µg/m³ too low |
| RO0074A (Cluj) | 2025 | stops following CAMS completely (agreement 0.19 vs 0.81–0.95 before), ~10 µg/m³ in mid-July |
| RO0075A (Cluj) | 2025 | stops following CAMS (agreement 0.06 vs 0.85–0.98 before) |

All of these sit in the 2024–2025 data that Romania delivered to the EEA in one batch (August 2026). Two more station-summers were dropped simply because they had **fewer than 75% of the summer's days** measured: RO0071A in 2020 and RO0075A in 2023.

I didn't delete anything. The processed station table keeps every day, with a `kept` column and a `reason`, so you can always see what was left out.

One borderline case stayed in: **RO0071A in 2025** reads about 20 µg/m³ lower than CAMS but still follows its ups and downs (agreement 0.85). Since the main method compares each station with itself, a steady offset mostly cancels out. I checked: leaving it out changes the Bucharest result from +21.0 to +21.2.

## What counts as a heatwave

A heatwave day is **part of a run of at least 3 days hotter than 9 out of 10 days at that time of year**. In the jargon, the daily maximum temperature is above that calendar day's 90th percentile from 1991–2020, using a 15-day window around the day. This is a published definition (Perkins & Alexander 2013), and it judges each city against its own climate. That matters, because Cluj almost never hits the 35 °C "caniculă" threshold.

- Temperature comes from ERA5-Land (via Open-Meteo, `models=era5_land`), one grid point per city centre.
- I flag heatwaves on the whole 1991–2025 series first and only then keep the summer months, so a heatwave that starts in late April isn't cut short.
- 29 February borrows 28 February's threshold.

## The CAMS model

CAMS is a European air-quality model (about 10 km grid). I got it from Open-Meteo, which needs no account. I used it for three things:

1. a referee for the broken station data;
2. a validation table (bias, error and agreement per station-summer, in `results/eeaCamsComparison.csv`);
3. a robustness check for result X that has no station-mix problem.

Two caveats. CAMS is a model, so it's smoother than a station, and a station can sit a bit above or below it and still be fine. And Open-Meteo doesn't say exactly which CAMS product version is behind each year.

## Result X: how much ozone goes up

**Main method: each station compared with itself, within the same summer.** For every station and summer I take the heatwave days minus the other days, average the stations of each summer, then combine the summers weighted by their number of heatwave days.

Why not just average the city's stations each day? Because the set of working stations changes from year to year, and the stations read at different levels. Most of Cluj's heatwave days fall in 2023–2025, when only the suburban RO0232A (a "high-reading" station) was left. A simple city average would then mix "it's a heatwave" with "a different station was running". You can see it in the numbers: in Cluj the simple average gives +19, but the fair comparison gives +13.

**The ranges** ("probably between") are 95% intervals from resampling **whole weeks** within each summer, 2,000 times. Heatwave days come in runs and look a lot like their neighbours, so resampling single days would make the ranges look narrower than they really are.

## Result Y: deaths linked to the extra ozone

Result Y involves three different numbers, and it's easy to mix them up:
- **Ozone-linked deaths** (71 / 6): the published risk estimate × the ozone rise from result X × the deaths on heatwave days. Estimated, not counted.
- **Heatwave extra deaths** (391 / 177): how many more people died in heatwave weeks than in the same year's other weeks, from the weekly death counts.
- **Ozone share (Y):** the first divided by the second, reported only when the second is clearly above zero.

**How ozone and deaths are linked:** I use Orellano et al. 2020 (Environment International 142, 105876), where each extra 10 µg/m³ of daily maximum 8-hour ozone is linked to 0.43% more deaths (range 0.34–0.52%). I checked that this is for the same ozone measure (MDA8). I don't estimate this from my own data; four summers in two cities is far too little.

**Deaths linked to the extra ozone** = that percentage, applied to the ozone increase from result X, applied to the deaths on heatwave days.

**Extra deaths during heatwaves.** My first try compared each week with a 2015–2019 trend. It failed: deaths in 2023–2025 sit 5–9% below that trend all year round (fewer people, and COVID took many of the frailest earlier), so heatwave weeks looked like they had *fewer* deaths than normal. So instead I compare heatwave weeks with the **other April–October weeks of the same year**. Every year gets its own level, and a "heatwave week" is a week with a heatwave day plus the week after.

**Daily ozone vs weekly deaths.** Eurostat only gives deaths per week, while heatwaves and ozone are daily. I never turn ozone into weekly values. Instead, I estimate the deaths on heatwave days as each week's deaths × (heatwave days in that week ÷ 7), which assumes deaths are spread evenly over the week. Weekly data simply can't tell how many deaths fell on the heatwave days themselves. How wrong can that be? Even if all the extra deaths of those weeks had fallen on heatwave days, the ozone-linked deaths would go from about 71 to about 81 in Bucharest and from about 6 to about 8 in Cluj, still inside the ranges I give. The lag (a heatwave week plus the week after) was fixed beforehand, not tested. And the two halves of the share cover different windows: ozone-linked deaths are on heatwave days, while the extra deaths are over heatwave weeks plus the following week.

**2022–2025 is the main period.** The COVID waves of 2020–2021 make weekly deaths about four times more irregular, too much to see a heatwave effect. I checked it anyway: with 2020–2021 included, the extra deaths in heatwave weeks can't be told apart from zero in *either* city (Cluj: −137 to +328), so neither gets a share, and the ozone-linked deaths become about 80 and 7. Those numbers are in `results/resultY.csv` too.

**A rule I fixed before running it:** if the range of extra deaths includes zero, I don't report the ozone share as a percentage. That's what happened for Bucharest, so there's no share for Bucharest. The 71 ozone-linked deaths are still reported, because they don't depend on that count.

Things to keep in mind:
- The ozone increase comes from 2020–2025, while the deaths are from 2022–2025. The increase is a property of heatwave days, and it's best estimated from all six summers.
- The Cluj deaths are for the whole county (RO113), while the ozone is measured in and around Cluj-Napoca, so the 6 assumes the city's ozone rise applies to the whole county.
- The Bucharest deaths are for the municipality (RO321), but one of its three stations, RO0071A, is in Măgurele (Strada Atomiștilor 407), in Ilfov county just south of the city. So part of Bucharest's ozone comes from just outside the area whose deaths I use.
- The 2024–2025 death counts were still provisional.

## The satellite part

- **Data:** Sentinel-5P TROPOMI NO₂ and HCHO, read as Cloud-Optimized GeoTIFFs from the open AWS bucket `meeo-s5p`. No account is needed, and the script reads only the small window around Romania instead of whole files.
- **Orbits:** I keep the orbits in the air between 10:30 and 12:30 UTC (TROPOMI passes over Romania around then). Each orbit's grid is shifted by a fraction of a pixel, so I keep each one's position and put them all on one common 0.035° grid.
- **Quality filter:** NO₂ pixels need `qa_value` ≥ 0.75 and HCHO ≥ 0.5, following the product guidance. A day only counts for a city if at least 25% of its box has valid pixels; otherwise it's mostly clouds.
- **City boxes:** Bucharest 25.9–26.3 °E × 44.3–44.6 °N, Cluj 23.4–23.8 °E × 46.7–46.85 °N.
- **Comparison:** heatwave vs other days within each summer, the same idea as result X. On the maps, a pixel needs at least 10 valid heatwave days.
- **What HCHO tells us:** it isn't a direct measure of plant emissions. It forms when VOCs (from vegetation and other sources) are oxidised, so higher HCHO is *consistent with* more VOC chemistry, including more from plants in the heat.
- **Clear-sky bias:** the satellite only sees through clear sky, and heatwave days are clearer. It had a usable view on 91–93% of heatwave days vs 63–77% of other days (Bucharest NO₂ 93% vs 74%, HCHO 93% vs 77%; Cluj NO₂ 93% vs 63%, HCHO 91% vs 68%; per summer in `results/satelliteAvailability.csv`). Comparing within each summer doesn't remove this. When I require more of the city box to be cloud-free (50%, 75% or 90% instead of 25%), the HCHO rise drops from about 45% to 38–43%, and NO₂ from 14% to about 13% in Bucharest and from 10% to 7–8% in Cluj (`results/satelliteCoverageCheck.csv`). So partly cloudy days pull the comparison a little, but the effect stays. Fully cloudy days are never seen, so I can't say which way they'd push it. Fair wording: hot clear days compared with the other days the satellite could see.
- **Gaps:** 3 NO₂ days and 32 HCHO days had no usable data. I checked and they're gaps in the source data, not in my script.

## Why no accounts anywhere

I didn't want logins or API keys. Open-Meteo gives ERA5-Land temperature and CAMS ozone for free without one, and the AWS bucket gives the Sentinel-5P files directly. Earth Engine would have been easier for Sentinel-5P, but this way anyone can rerun everything.

## Things I left out (on purpose)

- All other cities and counties.
- Sentinel-5P ozone: it measures mostly the high-up ozone layer, not the air we breathe, and its lower-atmosphere product doesn't cover Romania.
- Trend claims: six summers is too short to say heatwaves are increasing.
- Heatstroke-coded deaths: they're tiny and inconsistently coded, so I use all deaths.

Ideas for later:
- an ozone-vs-temperature curve (the "climate penalty"), which uses every summer day instead of only heatwave days;
- the HCHO/NO₂ ratio as a hint of what limits ozone formation in each city;
- rerunning everything with a stricter heatwave definition (95th percentile).
