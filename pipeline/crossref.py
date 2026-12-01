"""Cross-reference the TracingInsights archive with Jolpica (official results) and OpenF1 (tyre stints).
Runs where those APIs are reachable (the GitHub workflow). For every race of <year> it writes, next to the archive files:
  <data>/<year>/<Event>/Race/official.json     official classification + qualifying Q1/Q2/Q3 times (Jolpica)
  <data>/<year>/<Event>/Race/openf1_stints.json tyre stints (OpenF1), used by analyze.py to fill missing tyre data
and a report of every disagreement to <report.json>.
usage: python3 -I crossref.py <data_dir> <year> <report.json> [--fixtures DIR]   (fixtures: offline test responses)"""
import json, os, sys, time, datetime, urllib.request, urllib.parse
data, year, report = sys.argv[1], sys.argv[2], sys.argv[3]
FIX = sys.argv[sys.argv.index("--fixtures") + 1] if "--fixtures" in sys.argv else None
JOLPICA, OPENF1 = "https://api.jolpi.ca/ergast/f1", "https://api.openf1.org/v1"
_last = {}
def get(url, host, gap):
    if FIX:
        f = os.path.join(FIX, urllib.parse.quote(url, safe="") + ".json")
        return json.load(open(f)) if os.path.exists(f) else None
    wait = gap - (time.time() - _last.get(host, 0))
    if wait > 0: time.sleep(wait)
    for attempt in range(4):
        try:
            _last[host] = time.time()
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "f1-stats-crossref"}), timeout=60) as r:
                return json.load(r)
        except Exception as e:
            if attempt == 3: print("  failed", url, e); return None
            time.sleep(5 * (attempt + 1))
def jolpica_all(path):
    rows, off = [], 0
    while True:
        d = get(f"{JOLPICA}/{year}/{path}.json?limit=100&offset={off}", "jolpica", 0.4)
        if not d: break
        races = d["MRData"]["RaceTable"]["Races"]; rows += races
        total = int(d["MRData"]["total"]); off += 100
        if off >= total: break
    merged = {}
    for r in rows:      # pages split one race's results across pages
        m = merged.setdefault(r["round"], {k: v for k, v in r.items() if k not in ("Results", "QualifyingResults")})
        for k in ("Results", "QualifyingResults"):
            if k in r: m.setdefault(k, []).extend(r[k])
    return merged
def secs(t):
    if not t: return None
    p = t.split(":"); return round(float(p[0]) * 60 + float(p[1]), 3) if len(p) == 2 else float(p[0])
def event_dates():
    out = {}
    for ev in os.listdir(os.path.join(data, year)):
        p = os.path.join(data, year, ev, "Race", "session_info.json")
        if os.path.exists(p): out[ev] = datetime.date.fromisoformat(json.load(open(p))["t0_date"][:10])
    return out
def nearest(dates, d, days=3):
    best = min(dates, key=lambda k: abs((dates[k] - d).days), default=None)
    return best if best and abs((dates[best] - d).days) <= days else None

evs = event_dates()
rep = {"year": int(year), "races": {}, "notes": []}
res, qual = jolpica_all("results"), jolpica_all("qualifying")
if not res: rep["notes"].append("Jolpica unreachable: no official classification check")
for rnd, r in sorted(res.items(), key=lambda kv: int(kv[0])):
    ev = nearest(evs, datetime.date.fromisoformat(r["date"]))
    if not ev: rep["notes"].append(f"Jolpica round {rnd} {r['raceName']} has no archive event"); continue
    race = {}
    for x in r.get("Results", []):
        code = x["Driver"].get("code") or x["Driver"]["familyName"][:3].upper()
        classified = x.get("positionText", "").isdigit()
        race[code] = {"pos": int(x["position"]) if classified else None, "status": x.get("status"), "laps": int(x.get("laps", 0)), "text": x.get("positionText")}
    qr = {}
    for x in qual.get(rnd, {}).get("QualifyingResults", []):
        code = x["Driver"].get("code") or x["Driver"]["familyName"][:3].upper()
        qr[code] = {k: secs(x.get(k)) for k in ("Q1", "Q2", "Q3")}
    out = os.path.join(data, year, ev, "Race", "official.json")
    json.dump({"race": race, "quali": qr, "source": "Jolpica (Ergast-compatible)"}, open(out, "w"))
    # compare with the archive's last-lap positions
    lt = json.load(open(os.path.join(data, year, ev, "Race", "session_laptimes.json")))
    last = {}
    for d_, lap, pos in zip(lt["drv"], lt["lap"], lt["pos"]):
        if lap in (None, "None"): continue
        lap = int(float(lap))
        if d_ not in last or lap >= last[d_][0]: last[d_] = (lap, None if pos in (None, "None") else int(float(pos)))
    diffs = []
    for code, o in race.items():
        if code not in last: diffs.append(f"{code}: in official results, missing from the archive"); continue
        lap, pos = last[code]
        if o["pos"] != pos and o["pos"] is not None: diffs.append(f"{code}: archive P{pos}, official P{o['pos']}")
        if o["pos"] is None and o["text"] in ("D", "DSQ"): diffs.append(f"{code}: disqualified (archive shows P{pos})")
        if o["laps"] and abs(o["laps"] - lap) > 1: diffs.append(f"{code}: archive {lap} laps, official {o['laps']}")
    for code in last:
        if code not in race: diffs.append(f"{code}: in the archive, not in official results")
    rep["races"].setdefault(ev, {})["official"] = diffs
    rep["races"][ev]["qualiFromOfficial"] = "qs" not in json.load(open(os.path.join(data, year, ev, "Qualifying", "session_laptimes.json"))) if os.path.exists(os.path.join(data, year, ev, "Qualifying", "session_laptimes.json")) else False

# OpenF1 tyre stints (OpenF1 starts in 2023)
if int(year) >= 2023:
    sess = get(f"{OPENF1}/sessions?year={year}&session_name=Race", "openf1", 2.2) or []
    for s_ in sess:
        ev = nearest(evs, datetime.date.fromisoformat(s_["date_start"][:10]), 1)
        if not ev: continue
        st = get(f"{OPENF1}/stints?session_key={s_['session_key']}", "openf1", 2.2)
        if not st: rep["races"].setdefault(ev, {})["stints"] = "OpenF1 stints unavailable"; continue
        json.dump(st, open(os.path.join(data, year, ev, "Race", "openf1_stints.json"), "w"))
        # compare compounds per driver-number and lap
        lt = json.load(open(os.path.join(data, year, ev, "Race", "session_laptimes.json")))
        bad = missing = 0
        for num_, lap, comp in zip(lt.get("dNum", []), lt["lap"], lt["compound"]):
            if lap in (None, "None"): continue
            lap = int(float(lap)); m = [x for x in st if str(x.get("driver_number")) == str(num_) and x.get("lap_start") is not None and x["lap_start"] <= lap <= (x.get("lap_end") or 999)]
            if not m: continue
            if comp in (None, "None", "UNKNOWN", "TEST_UNKNOWN"): missing += 1
            elif m[0].get("compound") and comp != m[0]["compound"]: bad += 1
        rep["races"].setdefault(ev, {})["stints"] = {"compoundMismatches": bad, "archiveMissingCompound": missing}
else:
    rep["notes"].append("OpenF1 has no data before 2023; tyre data is the archive's only")
os.makedirs(os.path.dirname(report) or ".", exist_ok=True)
json.dump(rep, open(report, "w"), indent=1, ensure_ascii=False)
n = sum(len(v.get("official", [])) for v in rep["races"].values())
print(year, "cross-checked", len(rep["races"]), "races;", n, "classification differences; notes:", rep["notes"])
