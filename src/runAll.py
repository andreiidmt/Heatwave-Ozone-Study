"""
Run the whole pipeline in one go: download -> ingest -> analysis -> figures.

    python -m src.runAll                   # everything; downloads only what's missing
    python -m src.runAll --force-download  # download everything again (data can change!)
    python -m src.runAll --dry-run         # just show what would run

Each step runs as its own `python -m ...` process, exactly as if you typed it yourself.
(Some download scripts start working as soon as they're imported, so importing them
here would be a bad idea.) The run stops at the first step that fails.

A download step is skipped when its data/raw/ folder already has files, so a second
run doesn't fetch anything again. That matters: Eurostat's 2024-2025 deaths were
still provisional, so a fresh download could give slightly different numbers.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# (module to run, raw folder it fills; None for steps that aren't downloads)
STEPS = [
    ("src.download.eeaOzoneDownload", "data/raw/eeaOzoneMeasurements"),
    ("src.download.eurostatWeeklyDeathsDownload", "data/raw/eurostatWeeklyDeaths"),
    ("src.download.openMeteoTemperatureDownload", "data/raw/openMeteoTemperatures"),
    ("src.download.camsOzoneDownload", "data/raw/camsOzone"),
    ("src.download.sentinel5pDownload", "data/raw/sentinel5p"),   # ~20 min, ~1 GB of traffic
    ("src.ingest.eeaOzoneProcessing", None),
    ("src.ingest.eurostatWeeklyDeathsProcessing", None),
    ("src.ingest.openMeteoTemperatureProcessing", None),
    ("src.ingest.camsOzoneProcessing", None),
    ("src.ingest.sentinel5pProcessing", None),
    ("src.analysis.heatwaveAnalysis", None),
    ("src.analysis.camsComparison", None),
    ("src.analysis.resultX", None),                                 # ~4 min (bootstrap)
    ("src.analysis.resultY", None),                                 # needs resultX
    ("src.analysis.satelliteComposites", None),                     # ~1 min
    ("src.figures.makeFigures", None),
]


def already_downloaded(raw_dir):
    """True if the folder exists and holds at least one file (in any subfolder)."""
    folder = ROOT / raw_dir
    return folder.is_dir() and any(p.is_file() for p in folder.rglob("*"))


def main():
    parser = argparse.ArgumentParser(description="Run the whole heatwave-ozone pipeline.")
    parser.add_argument("--force-download", action="store_true",
                        help="download all raw data again, even if it's already there")
    parser.add_argument("--dry-run", action="store_true",
                        help="only print which steps would run or be skipped")
    args = parser.parse_args()

    start = time.time()
    for number, (module, raw_dir) in enumerate(STEPS, start=1):
        label = f"[{number:2d}/{len(STEPS)}] {module}"

        if raw_dir and not args.force_download and already_downloaded(raw_dir):
            print(f"{label}  skipped ({raw_dir} already has data)")
            continue
        if args.dry_run:
            print(f"{label}  would run")
            continue

        print(f"{label}  running...", flush=True)
        step_start = time.time()
        finished = subprocess.run([sys.executable, "-m", module], cwd=ROOT)
        if finished.returncode != 0:
            print(f"\nStopped: {module} failed (exit code {finished.returncode}). "
                  f"Fix it and run again; finished steps don't need redoing.")
            sys.exit(finished.returncode)
        print(f"{label}  done in {time.time() - step_start:.0f} s")

    if not args.dry_run:
        print(f"\nAll done in {(time.time() - start) / 60:.1f} min. "
              "Results are in results/, figures in figures/.")


if __name__ == "__main__":
    main()
