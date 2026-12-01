"""Refresh the site's data. Downloads the TracingInsights archive for the given seasons, cross-checks it against
Jolpica and OpenF1, reruns the pace model, regenerates the all-seasons file and rebuilds the pages.
usage: python3 -I pipeline/update.py [YEAR ...] [--no-crossref]      (default: the current season)"""
import datetime, glob, json, os, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *p: os.path.join(ROOT, *p)
args = [a for a in sys.argv[1:] if not a.startswith("--")]
years = args or [str(datetime.date.today().year)]
CACHE = P(".cache", "data")
run = lambda *cmd: subprocess.run([sys.executable, "-I", *cmd], check=True)
for y in years:
    run(P("pipeline", "fetch.py"), y, CACHE)
    if "--no-crossref" not in sys.argv:
        try: run(P("pipeline", "crossref.py"), CACHE, y, P("pace", "data", y, "crosscheck.json"))
        except subprocess.CalledProcessError as e: print("cross-check failed for", y, "- continuing with the archive only:", e)
    build = P(".cache", "build", y)
    run(P("pipeline", "analyze.py"), os.path.join(CACHE, y), build, y)
    os.makedirs(P("pace", "data", y), exist_ok=True)
    run(P("pipeline", "orient.py"), os.path.join(build, "summary.json"), P("pipeline", "odds", y + ".json"), P("pace", "data", y, "summary.json"))
    run(P("pipeline", "takeaways.py"), P("pace", "data", y, "summary.json"), y)
    shutil.copy(os.path.join(build, "laps.json"), P("pace", "data", y, "laps.json"))
run(P("pipeline", "combine.py"), P("pace", "data", "allyears.json"), *sorted(glob.glob(P("pace", "data", "*", "summary.json"))))
run(P("pipeline", "build_site.py"))
