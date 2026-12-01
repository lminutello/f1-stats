"""Download one season of TracingInsights timing data (Race + Qualifying) into <out>/<year>/<event>/<session>/.
usage: python3 fetch.py <year> <out_dir> [<repo_tree_dir>]
Without a tree dir it makes a blob-less clone to list the events."""
import subprocess, sys, os, urllib.parse, tempfile
year, out = sys.argv[1], sys.argv[2]
tree_dir = sys.argv[3] if len(sys.argv) > 3 else None
if not tree_dir:
    tree_dir = tempfile.mkdtemp()
    subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout", f"https://github.com/TracingInsights/{year}.git", tree_dir], check=True)
names = subprocess.run(["git", "-C", tree_dir, "-c", "core.quotePath=false", "ls-tree", "--name-only", "HEAD"], capture_output=True, text=True).stdout.splitlines()
events = [n for n in names if n.endswith("Grand Prix")]
FILES = {"Race": ["session_laptimes.json", "session_info.json", "drivers.json", "rcm.json"],
         "Qualifying": ["session_laptimes.json", "session_info.json", "drivers.json"]}
ok = bad = 0
for ev in events:
    for ses, files in FILES.items():
        d = os.path.join(out, year, ev, ses); os.makedirs(d, exist_ok=True)
        for f in files:
            p = os.path.join(d, f)
            if os.path.exists(p) and os.path.getsize(p) > 50: ok += 1; continue
            url = f"https://raw.githubusercontent.com/TracingInsights/{year}/main/" + urllib.parse.quote(f"{ev}/{ses}/{f}")
            r = subprocess.run(["curl", "-sS", "-f", "-m", "90", "--retry", "2", "-o", p, url], capture_output=True, text=True)
            if r.returncode: bad += 1; print("MISSING", year, ev, ses, f, r.stderr.strip()[:60]); os.path.exists(p) and os.remove(p)
            else: ok += 1
print(year, "ok", ok, "missing", bad, "events", len(events))
