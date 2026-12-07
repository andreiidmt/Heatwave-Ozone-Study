# Heatwaves, ozone and deaths: Bucharest vs Cluj-Napoca

This is my project for the ROSPIN Satellite Data Processing Masterclass 2026 (Scientific Research track). The question is simple to ask and a bit fiddly to answer:

> When a heatwave hits, how much does ground-level ozone go up in Bucharest and Cluj-Napoca, and how many of the extra deaths during heatwaves could that extra ozone explain?

Ozone near the ground isn't the "good" ozone layer up high. It's a pollutant that forms when sunlight cooks traffic exhaust (NO₂) together with gases from plants and other sources (VOCs). Hot, sunny, still days make more of it, and breathing it isn't good for you.

## What came out

**Ozone goes up on heatwave days, in both cities** (summers 2020–2025):

| | Normal summer day | Heatwave day | Increase |
|---|---|---|---|
| Bucharest | ~88 µg/m³ | ~109 µg/m³ | **+21 µg/m³ (+24%)**, probably between +15 and +26 |
| Cluj-Napoca | ~86 µg/m³ | ~98 µg/m³ | **+13 µg/m³ (+15%)**, probably between +5 and +22 |

Days above the EU target value (120 µg/m³) happen about 5–6 times more often during heatwaves. Cluj's numbers are shakier because it only has about 35 heatwave days with ozone data.

![Ozone on heatwave days vs other summer days in both cities, and how often the EU target value is exceeded](figures/fig3_result_x.png)

**The satellite data (Sentinel-5P) fit this picture:** on heatwave days formaldehyde (HCHO), which forms when VOCs (including those from vegetation) are oxidised in the air, is about 40–45% higher, in and around both cities. NO₂ (mostly from traffic) is a bit higher (10–14%), mainly inside the cities ([see the maps](figures/fig4_satellite_maps.png)). Bucharest has about 1.8× the NO₂ of Cluj, so it has more of one of ozone's two ingredients when the heat comes. One catch: the satellite can only see on clear days, and heatwave days are clear far more often (usable on 91–93% of heatwave days vs 63–77% of other days), so this really compares hot clear days with the other days it could see.

**Deaths** (summers 2022–2025; 2020–2021 left out because of COVID): using a published risk estimate for ozone and deaths, the extra ozone on heatwave days is estimated to be linked to **about 71 deaths in Bucharest** (49–97) and **about 6 in Cluj county** (2–10). These are estimates, not people counted one by one. In Cluj they equal about 3% of the extra deaths during heatwave weeks (anywhere from 0.3% to 19%); that share is a ratio of two separate estimates. For Bucharest I can't give a share: the extra deaths in heatwave weeks couldn't be told apart from normal variation. The Cluj deaths are for the whole county while the ozone is measured in and around the city, so the 6 assumes the city's ozone rise applies to the whole county.

All of this is about associations, not proof of cause.

## The data (no accounts needed for any of it)

| What | From | How I got it | Downloaded |
|---|---|---|---|
| Hourly ozone at 6 ground stations | EEA Air Quality Download Service (verified E1a data) | `src/download/eeaOzoneDownload.py` (their API) | 17 Nov 2026 |
| Station types and coordinates | EEA station metadata on Zenodo (record 17085064) | by hand, values are in `src/config.py` | 18 Nov 2026 |
| Daily max temperature, 1991–2025 | ERA5-Land via Open-Meteo | `src/download/openMeteoTemperatureDownload.py` | 20 Nov 2026 |
| Hourly ozone from the CAMS air-quality model | CAMS European ensemble via Open-Meteo | `src/download/camsOzoneDownload.py` | 22 Nov 2026 |
| NO₂ and HCHO from Sentinel-5P (TROPOMI) | open AWS bucket `meeo-s5p` (Cloud-Optimized GeoTIFFs) | `src/download/sentinel5pDownload.py` | 6 Dec 2026 |
| Weekly deaths per county | Eurostat `demo_r_mwk3_ts` (RO321 Bucharest, RO113 Cluj) | `src/download/eurostatWeeklyDeathsDownload.py` | 15 Nov 2026 |

The EEA and Eurostat data can get revised over time, so if you re-download you might get slightly different numbers. The 2024–2025 deaths were still marked provisional when I downloaded them.

## How to run it

### The quick way: one command

You need Python (I used 3.14). From the project folder:

```
python -m pip install -r requirements.txt
python -m src.runAll
```

That's it. It downloads the data, cleans it, runs the analysis and redraws the figures, in the right order, and stops with a clear message if a step fails. The first run takes roughly 30 minutes (most of it is the Sentinel-5P download, about 1 GB of traffic). After that the data stays on disk and a rerun takes about 6 minutes.

A few options:

```
python -m src.runAll --dry-run          # show what would run, without running anything
python -m src.runAll --force-download   # download everything again
```

Downloads are skipped when their `data/raw/` folder already has files. Be careful with `--force-download`: the sources can be updated (Eurostat's 2024–2025 deaths were still provisional when I downloaded them), so you might get slightly different numbers than mine.

When it's done, the numbers are in `results/` and the figures in `figures/`.

### The long way: step by step

If you want to see what happens at each stage, or rerun just one part, these are the steps `runAll` goes through. Run them from the project folder, in this order; each one reads what the previous ones saved.

```
# 1. download (only needed once; the EEA and Sentinel-5P scripts skip files that already exist)
python -m src.download.eeaOzoneDownload
python -m src.download.eurostatWeeklyDeathsDownload
python -m src.download.openMeteoTemperatureDownload
python -m src.download.camsOzoneDownload
python -m src.download.sentinel5pDownload        # ~20 min, ~1 GB of traffic, ~40 MB on disk

# 2. clean up each source into a tidy table
python -m src.ingest.eeaOzoneProcessing
python -m src.ingest.eurostatWeeklyDeathsProcessing
python -m src.ingest.openMeteoTemperatureProcessing
python -m src.ingest.camsOzoneProcessing
python -m src.ingest.sentinel5pProcessing

# 3. analysis
python -m src.analysis.heatwaveAnalysis           # which days are heatwave days
python -m src.analysis.camsComparison             # stations vs the CAMS model (data quality)
python -m src.analysis.resultX                    # ozone increase on heatwave days (~4 min)
python -m src.analysis.resultY                    # deaths linked to the extra ozone (needs resultX)
python -m src.analysis.satelliteComposites        # NO2 and HCHO on heatwave days (~1 min)

# 4. figures
python -m src.figures.makeFigures
```

All the settings (years, months, stations, thresholds, the exclusion list and so on) live in `src/config.py`, so you don't have to hunt for numbers inside the scripts.

## Where things are

```
src/
  runAll.py      runs the whole pipeline in one go
  config.py      all settings in one place
  download/      scripts that fetch the raw data
  ingest/        turn each raw source into one clean table
  analysis/      heatwaves, the CAMS check, satellite composites, resultX.py (ozone rise on
                 heatwave days) and resultY.py (deaths linked to it)
  figures/       draws the figures (only reads finished results, never recomputes)
data/            not in git; rebuilt by the scripts
  raw/           downloads, never edited by hand
  processed/     one clean table per source
  derived/       tables built by the analysis (heatwave calendar, weekly deaths model, satellite maps)
results/         the final numbers as CSV (X, Y, satellite composites, station vs CAMS,
                 and the satellite clear-sky checks)
figures/         the PNG figures for the paper and poster
DECISIONS.md     every choice I made along the way, and why
```

## Want the why behind the choices?

Have a look at [DECISIONS.md](DECISIONS.md). It explains things like why 2019 isn't in the study, why I threw out some "verified" station data, and why there's no ozone share for Bucharest.
