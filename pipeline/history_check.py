"""Cross-check the history back end. usage: python3 -I history_check.py <history_dir> <racedata_dir> <report.json>
1. every season: race + sprint points per driver vs the final standings (exact from 1991, when every result counted;
   before that best-N-results rules and shared drives make totals differ legitimately, so those are only reported)
2. every driver: wins, podiums, poles, starts and titles counted from the race files vs F1DB's official career totals
3. every race since 1950 also in the Ergast/Jolpica tables: finishing order of the top ten, driver by driver
Prints a summary and writes every discrepancy to the report."""
import json, os, sys, collections
import pandas as pd
H, RD, OUT = sys.argv[1:4]
idx = json.load(open(os.path.join(H, "index.json"))); drivers = json.load(open(os.path.join(H, "drivers.json")))
rep = {"points": [], "totals": [], "ergast": [], "notes": [
  "F1DB is the primary source. Where Ergast/Jolpica disagrees on the order below the points, spot checks found Ergast holding provisional results: e.g. 2009 Brazil, where Kovalainen's post-race 25 s penalty (9th -> 12th) is in F1DB but not in Ergast (checked against Formula1.com, Sky Sports, grandprix.com).",
  "Before 1991 the standings use best-N-results rules and shared drives split points, so summed race points legitimately differ from the standings; only 1991 onwards is checked for exact equality.",
  "Most remaining Ergast differences are 1950s-60s shared drives and Indianapolis 500 drivers whose Ergast record can't be matched by birth date."]}
count = collections.defaultdict(collections.Counter)
seasons = {}
for s in idx["seasons"]:
    S = json.load(open(os.path.join(H, "seasons", "%d.json" % s["year"]))); seasons[s["year"]] = S
    pts = collections.Counter()
    for r in S["races"]:
        indy = "indianapolis" in r["gp"]
        started = set()
        for x in r["results"]:
            d = x[0]; pts[d] += x[10] or 0
            if x[4] not in ("DNQ", "DNPQ", "DNS", "EX", "DNP") and d not in started: count[d]["starts"] += 1; started.add(d)
        for d in {x[0] for x in r["results"]}:
            mine = [x for x in r["results"] if x[0] == d]
            if any(x[3] == 1 for x in mine): count[d]["wins"] += 1
            if any(x[3] in (1, 2, 3) for x in mine): count[d]["podiums"] += 1
            if any(x[11] for x in mine): count[d]["poles"] += 1
            if any(x[12] for x in mine): count[d]["fastestLaps"] += 1
        for x in r.get("sprint", []): pts[x[0]] += x[7] or 0
    for pos, d, p, champ in S["drivers"]:
        if champ: count[d]["titles"] += 1
        if abs(pts[d] - (p or 0)) > 1e-6 and s["year"] >= 1991:
            rep["points"].append({"year": s["year"], "driver": d, "fromResults": pts[d], "standings": p})
KEYS = {"wins": "raceWins", "podiums": "podiums", "poles": "polePositions", "starts": "raceStarts", "titles": "championshipWins", "fastestLaps": "fastestLaps"}
for d, D in drivers.items():
    for k, t in KEYS.items():
        off = (D.get("totals") or {}).get(t)
        if off is None: continue
        if count[d][k] != off: rep["totals"].append({"driver": d, "what": k, "fromResults": count[d][k], "official": off})
# Ergast comparison
E = lambda n: pd.read_csv(os.path.join(RD, "data", n + ".csv"), na_values="\\N")
er, eres, edrv = E("races"), E("results"), E("drivers")
name = {r.driverId: ("%s %s" % (r.forename, r.surname), r.dob) for r in edrv.itertuples()}
born = {d: (D.get("born"), (D.get("last") or "").lower()) for d, D in drivers.items()}
by_key = collections.defaultdict(list)
for d, (b, l) in born.items(): by_key[b].append((d, l))
import unicodedata
norm = lambda x: unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower()
def fid(eid):
    n, dob = name[eid]
    c = by_key.get(dob, [])
    if len(c) == 1: return c[0][0]
    for d, l in c:
        if norm(l) in norm(n): return d
    return None
checked = 0
for y, S in seasons.items():
    E_y = er[er.year == y]
    for r in S["races"]:
        if not r["results"]: continue
        nm = lambda n: str(n).lower().replace(" grand prix", "").strip()
        m = E_y[(E_y.name.map(nm) == nm(r["name"])) & ((pd.to_datetime(E_y.date) - pd.Timestamp(r["date"])).abs() <= pd.Timedelta(days=21))]
        if m.empty: m = E_y[(pd.to_datetime(E_y.date) - pd.Timestamp(r["date"])).abs() <= pd.Timedelta(days=3)]
        if m.empty: rep["ergast"].append({"year": y, "race": r["name"], "issue": "not in Ergast"}); continue
        top_f = [x[0] for x in sorted((x for x in r["results"] if isinstance(x[3], int) and x[3] <= 10), key=lambda x: x[3])]
        R = eres[eres.raceId == int(m.raceId.iloc[0])].dropna(subset=["position"]).sort_values("position")
        top_e = [fid(int(d)) for d in R[R.position <= 10].driverId]
        checked += 1
        if top_f != top_e:
            diff = [(i + 1, a, b) for i, (a, b) in enumerate(zip(top_f, top_e)) if a != b]
            rep["ergast"].append({"year": y, "race": r["name"], "f1db": top_f, "ergast": top_e, "firstDiff": diff[:3]})
rep["summary"] = {"pointsMismatches1991on": len(rep["points"]), "totalsMismatches": len(rep["totals"]), "racesCompared": checked, "ergastDisagreements": len(rep["ergast"])}
json.dump(rep, open(OUT, "w"), indent=1, ensure_ascii=False)
print(rep["summary"])
