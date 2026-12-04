"""Refresh the site's data. Downloads the archives for the given seasons, cross-checks them, reruns the pace model,
regenerates the all-seasons file and rebuilds the pages.
  2018 onwards : TracingInsights season archive (FastF1 timing), cross-checked against Jolpica and OpenF1
  2005-2017    : TracingInsights RaceData archive (Ergast/Jolpica tables), see legacy.py
usage: python3 -I pipeline/update.py [YEAR ...] [--no-crossref]      (default: the current season)"""
import datetime, glob, os, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *p: os.path.join(ROOT, *p)
args = [a for a in sys.argv[1:] if not a.startswith("--")]
years = args or [str(datetime.date.today().year)]
CACHE = P(".cache", "data")
RACEDATA = P(".cache", "racedata")
FIRST_TIMING = 2018            # first season in the FastF1 / TracingInsights season archives
run = lambda *cmd: subprocess.run([sys.executable, "-I", *cmd], check=True)

def racedata():
    if os.path.isdir(os.path.join(RACEDATA, "data")):
        subprocess.run(["git", "-C", RACEDATA, "pull", "-q", "--ff-only"], check=False)
    else:
        subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/TracingInsights/RaceData.git", RACEDATA], check=True)
    return RACEDATA

for y in years:
    yi = int(y)
    if yi < FIRST_TIMING:
        shutil.rmtree(os.path.join(CACHE, y), ignore_errors=True)
        run(P("pipeline", "legacy.py"), "season", racedata(), y, CACHE)
    else:
        run(P("pipeline", "fetch.py"), y, CACHE)
        if yi < 2020:          # official classification from the same archive; Jolpica (below) replaces it when reachable
            run(P("pipeline", "legacy.py"), "official", racedata(), y, CACHE)
        if "--no-crossref" not in sys.argv:
            try: run(P("pipeline", "crossref.py"), CACHE, y, P("pace", "data", y, "crosscheck.json"))
            except subprocess.CalledProcessError as e: print("cross-check failed for", y, "- continuing with the archive only:", e)
    odds = P("pipeline", "odds", y + ".json")
    if not os.path.exists(odds):       # no archived pre-season odds: previous championship order instead
        run(P("pipeline", "legacy.py"), "odds", racedata(), y, odds)
    build = P(".cache", "build", y)
    run(P("pipeline", "analyze.py"), os.path.join(CACHE, y), build, y)
    os.makedirs(P("pace", "data", y), exist_ok=True)
    run(P("pipeline", "orient.py"), os.path.join(build, "summary.json"), odds, P("pace", "data", y, "summary.json"))
    run(P("pipeline", "takeaways.py"), P("pace", "data", y, "summary.json"), y)
    shutil.copy(os.path.join(build, "laps.json"), P("pace", "data", y, "laps.json"))
run(P("pipeline", "combine.py"), P("pace", "data", "allyears.json"), *sorted(glob.glob(P("pace", "data", "*", "summary.json"))))
# history back end (every season since 1950), its cross-check, and the GOAT ratings
run(P("pipeline", "history.py"), racedata(), P("history"))
run(P("pipeline", "history_check.py"), P("history"), racedata(), P("history", "crosscheck.json"))
run(P("pipeline", "goat.py"), P("history"), P("pace", "data", "allyears.json"), P("goat", "data", "goat.json"))
run(P("pipeline", "build_site.py"))
