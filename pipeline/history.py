"""World Championship history, 1950 to now, as compact JSON for the site's back end (history/).
Source: F1DB (github.com/f1db/f1db) as mirrored in the TracingInsights RaceData archive.
usage: python3 -I history.py <racedata_dir> <out_dir>
Writes
  <out>/index.json                 seasons, champions, counts, source
  <out>/drivers.json               every driver: name, nationality, dates, official career totals, season-by-season line
  <out>/constructors.json          every constructor: name, country, official totals, seasons
  <out>/seasons/<year>.json        every race: grid, qualifying, race (and sprint) results, retirement reasons,
                                   plus final driver and constructor standings
Column order for result rows is listed in index.json ("columns")."""
import json, os, sys, math
import pandas as pd

RD, OUT = sys.argv[1], sys.argv[2]
F = lambda n: pd.read_csv(os.path.join(RD, "f1db-csv", "f1db-" + n + ".csv"), low_memory=False)
def clean(v):
    if v is None: return None
    if isinstance(v, float):
        if math.isnan(v): return None
        return int(v) if v.is_integer() else round(v, 3)
    if hasattr(v, "item"): return clean(v.item())
    return v

races = F("races").sort_values(["year", "round"])
FIX = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "history_fixes.json")))
for key, fx in FIX.get("raceDate", {}).items():
    y_, gp_ = key.split(":"); m_ = (races.year == int(y_)) & (races.grandPrixId == gp_)
    assert m_.sum() == 1, key
    races.loc[m_, "date"] = fx["date"]; print("fix: %s date -> %s" % (key, fx["date"]))
norm_gp = lambda n: str(n).lower().replace(" grand prix", "").replace("grand prix", "").strip()

def pair_races(fr, er, gps):
    """Pair one season's F1DB races (fr) with Ergast races (er): same Grand Prix name first, then date within 3 days."""
    out, used = [], set()
    fname = {int(r.id): norm_gp(gps.loc[r.grandPrixId, "fullName"]) if r.grandPrixId in gps.index else norm_gp(r.officialName) for r in fr.itertuples()}
    fdate = {int(r.id): pd.Timestamp(r.date) for r in fr.itertuples()}
    rest = []
    for r in er.itertuples():
        hit = [f for f, n in fname.items() if n == norm_gp(r.name) and f not in used and abs((fdate[f] - pd.Timestamp(r.date)).days) <= 21]
        if hit: out.append((int(r.raceId), hit[0])); used.add(hit[0])
        else: rest.append(r)
    for r in rest:
        hit = [f for f, d in fdate.items() if f not in used and abs((d - pd.Timestamp(r.date)).days) <= 3]
        if hit: out.append((int(r.raceId), hit[0])); used.add(hit[0])
    return out
gps = F("grands-prix").set_index("id")
circ = F("circuits").set_index("id")
countries = F("countries").set_index("id")["name"] if os.path.exists(os.path.join(RD, "f1db-csv", "f1db-countries.csv")) else pd.Series(dtype=str)
drivers = F("drivers").set_index("id")
cons = F("constructors").set_index("id")
rr = F("races-race-results")
qr = F("races-qualifying-results")
sp_p = os.path.join(RD, "f1db-csv", "f1db-races-sprint-race-results.csv")
sr = pd.read_csv(sp_p, low_memory=False) if os.path.exists(sp_p) else pd.DataFrame(columns=["raceId"])
dst = F("seasons-driver-standings"); cst = F("seasons-constructor-standings")
ent = F("seasons-entrants-drivers")

RES_COLS = ["driver", "constructor", "entrant", "pos", "posText", "grid", "quali", "laps", "time", "reason", "points", "pole", "fastestLap", "grandSlam"]
Q_COLS = ["driver", "constructor", "pos", "time", "q1", "q2", "q3"]
SP_COLS = ["driver", "constructor", "pos", "posText", "grid", "laps", "reason", "points"]
entrant_of = {(r.year, r.driverId, r.constructorId): r.entrantId for r in ent.itertuples()}

# ---- F1DB releases lag the season: fill rounds it has no results for from the Ergast/Jolpica tables in the same archive
E = lambda n: pd.read_csv(os.path.join(RD, "data", n + ".csv"), na_values="\\N")
eraces, eres, est = E("races"), E("results"), E("status").set_index("statusId")["status"]
eq, edrv, edst = E("qualifying"), E("drivers"), E("driver_standings")
esp = E("sprint_results") if os.path.exists(os.path.join(RD, "data", "sprint_results.csv")) else pd.DataFrame(columns=["raceId"])
filled = []
ecirc = E("circuits").set_index("circuitId")["circuitRef"]
for y in sorted(races.year.unique()):
    # races F1DB doesn't list yet (relocated or added late) but that were run: add them, then renumber rounds by date
    er = eraces[eraces.year == y]
    paired = {e for e, _ in pair_races(races[races.year == y], er, gps)}
    for r in er.itertuples():
        if r.raceId in paired or not (eres.raceId == r.raceId).any(): continue
        win = eres[(eres.raceId == r.raceId) & (eres.positionOrder == 1)]
        cref = str(ecirc.get(r.circuitId, "")).replace("_", "-")
        races = pd.concat([races, pd.DataFrame([{"id": int(races.id.max()) + 1, "year": y, "round": 0, "date": r.date,
                     "grandPrixId": r.name.lower().replace(" grand prix", "").replace(" ", "-"), "officialName": r.name,
                     "circuitId": cref, "laps": int(win.laps.iloc[0]) if len(win) else None}])], ignore_index=True)
        print("added race missing from F1DB:", y, r.name, r.date)
    races = races.sort_values(["year", "date"]).reset_index(drop=True)
    races.loc[races.year == y, "round"] = range(1, int((races.year == y).sum()) + 1)
    # pair the two databases' races by date (round numbers differ when a race is cancelled)
    fr = races[races.year == y]
    pairs = pair_races(fr, er, gps)
    have_f = set(rr[rr.year == y].raceId)
    todo = [(e, f) for e, f in pairs if f not in have_f and (eres.raceId == e).any()]
    if not todo: continue
    dmap, cmap = {}, {}
    for e, f in pairs:
        if f not in have_f: continue
        a = rr[rr.raceId == f].dropna(subset=["positionNumber"]); b = eres[eres.raceId == e].dropna(subset=["position"])
        for (p1, d1, c1), (p2, d2, c2) in zip(sorted(zip(a.positionNumber, a.driverId, a.constructorId)), sorted(zip(b.position, b.driverId, b.constructorId))):
            if p1 == p2: dmap.setdefault(int(d2), d1); cmap.setdefault(int(c2), c1)
    for x in edrv.itertuples():
        if x.driverId in dmap: continue
        m = drivers[(drivers.dateOfBirth == x.dob) & (drivers.lastName.str.lower() == str(x.surname).lower())]
        if len(m): dmap[x.driverId] = m.index[0]
    # drivers F1DB doesn't have yet (late-season debutants): add them from the Ergast record
    import unicodedata
    for x in edrv[edrv.driverId.isin(eres[eres.raceId.isin([e for e, _ in todo])].driverId)].itertuples():
        if x.driverId in dmap: continue
        slug = unicodedata.normalize("NFKD", "%s-%s" % (x.forename, x.surname)).encode("ascii", "ignore").decode().lower().replace(" ", "-")
        drivers.loc[slug] = {c: None for c in drivers.columns} | {"name": "%s %s" % (x.forename, x.surname), "firstName": x.forename, "lastName": x.surname,
                             "fullName": "%s %s" % (x.forename, x.surname), "abbreviation": x.code, "dateOfBirth": x.dob, "nationalityCountryId": x.nationality}
        dmap[x.driverId] = slug; print("added driver missing from F1DB:", slug)
    round_of = {int(r.id): int(r.round) for r in fr.itertuples()}
    new_r, new_q, new_s = [], [], []
    for erid, fid in todo:
        rnd = round_of[fid]
        Q = eq[eq.raceId == erid]
        qpos = {int(q.driverId): int(q.position) for q in Q.itertuples() if pd.notna(q.position)}
        ms = lambda t: (lambda p: int(round((float(p[0]) * 60 + float(p[1])) * 1000)) if len(p) == 2 else None)(str(t).split(":")) if isinstance(t, str) and ":" in t else None
        for q in Q.itertuples():
            best = min([v for v in (ms(q.q1), ms(q.q2), ms(q.q3)) if v] or [None]) if any((ms(q.q1), ms(q.q2), ms(q.q3))) else None
            new_q.append({"raceId": fid, "year": y, "round": rnd, "positionDisplayOrder": q.position, "positionNumber": q.position, "driverId": dmap.get(int(q.driverId)),
                          "constructorId": cmap.get(int(q.constructorId)), "timeMillis": best, "q1Millis": ms(q.q1), "q2Millis": ms(q.q2), "q3Millis": ms(q.q3)})
        for x in eres[eres.raceId == erid].itertuples():
            st = est.get(x.statusId, ""); fin = st == "Finished" or (st.startswith("+") and "Lap" in st)
            pt = {"R": "DNF", "D": "DSQ", "W": "DNS", "N": "NC", "E": "EX", "F": "DNQ"}.get(str(x.positionText), str(x.positionText))
            new_r.append({"raceId": fid, "year": y, "round": rnd, "positionDisplayOrder": x.positionOrder, "positionNumber": x.position, "positionText": pt,
                          "driverId": dmap.get(int(x.driverId)), "constructorId": cmap.get(int(x.constructorId)), "laps": x.laps, "time": x.time,
                          "reasonRetired": None if fin else st, "points": x.points, "polePosition": qpos.get(int(x.driverId)) == 1,
                          "qualificationPositionNumber": qpos.get(int(x.driverId)), "gridPositionNumber": x.grid if x.grid else None,
                          "fastestLap": str(x.rank) == "1" or x.rank == 1, "grandSlam": False})
        for x in esp[esp.raceId == erid].itertuples():
            st = est.get(x.statusId, ""); fin = st == "Finished" or (st.startswith("+") and "Lap" in st)
            new_s.append({"raceId": fid, "year": y, "round": rnd, "positionDisplayOrder": x.positionOrder, "positionNumber": x.position,
                          "positionText": {"R": "DNF", "D": "DSQ", "W": "DNS"}.get(str(x.positionText), str(x.positionText)), "driverId": dmap.get(int(x.driverId)),
                          "constructorId": cmap.get(int(x.constructorId)), "gridPositionNumber": x.grid, "laps": x.laps, "reasonRetired": None if fin else st, "points": x.points})
    miss = {d for d in (r["driverId"] for r in new_r) if d is None}
    bad = [(r["round"], r["positionNumber"]) for r in new_r if not r["driverId"] or not r["constructorId"]]
    assert not bad, ("unmapped ids", y, bad[:5], [x for x in eres[eres.raceId.isin([e for e, _ in todo])].driverId.unique() if int(x) not in dmap])
    rr = pd.concat([rr, pd.DataFrame(new_r)], ignore_index=True)
    qr = pd.concat([qr, pd.DataFrame(new_q)], ignore_index=True)
    if new_s: sr = pd.concat([sr, pd.DataFrame(new_s)], ignore_index=True)
    # standings after the last round from Ergast
    done_e = er[er.raceId.isin(edst.raceId)].sort_values("round")
    L = edst[edst.raceId == int(done_e.raceId.iloc[-1])].sort_values("position")
    dst = pd.concat([dst[dst.year != y], pd.DataFrame([{"year": y, "positionDisplayOrder": x.position, "positionNumber": x.position, "driverId": dmap.get(int(x.driverId)),
                     "points": x.points, "championshipWon": False} for x in L.itertuples()])], ignore_index=True)
    filled.append((int(y), sorted(round_of[f] for _, f in todo)))
print("filled from Ergast:", filled)
rnd_of = dict(zip(races.id, races["round"]))
for T in (rr, qr, sr):
    if len(T): T["round"] = T.raceId.map(rnd_of)

os.makedirs(os.path.join(OUT, "seasons"), exist_ok=True)
index = {"source": "F1DB (github.com/f1db/f1db) via the TracingInsights RaceData archive; rounds F1DB hasn't published yet come from the Ergast/Jolpica tables in the same archive", "columns": {"race": RES_COLS, "quali": Q_COLS, "sprint": SP_COLS},
         "seasons": []}
dseason = {}   # driver -> year -> {teams, races, ...}
cseason = {}
for y, yr in races.groupby("year"):
    out = {"year": int(y), "races": []}
    for r in yr.itertuples():
        g = gps.loc[r.grandPrixId] if r.grandPrixId in gps.index else None
        R = rr[rr.raceId == r.id].sort_values("positionDisplayOrder")
        rows = []
        for x in R.itertuples():
            rows.append([x.driverId, x.constructorId, entrant_of.get((y, x.driverId, x.constructorId)), clean(x.positionNumber), str(x.positionText),
                         clean(x.gridPositionNumber), clean(x.qualificationPositionNumber), clean(x.laps), clean(x.time) if isinstance(x.time, str) else None,
                         clean(x.reasonRetired) if isinstance(x.reasonRetired, str) else None, clean(x.points), bool(x.polePosition == True),
                         bool(x.fastestLap == True), bool(x.grandSlam == True)])
            d = dseason.setdefault(x.driverId, {}).setdefault(int(y), {"teams": [], "entries": 0, "starts": 0})
            if x.constructorId not in d["teams"]: d["teams"].append(x.constructorId)
            d["entries"] += 1
            if str(x.positionText) not in ("DNQ", "DNPQ", "DNS", "EX", "DNP"): d["starts"] += 1
            cs = cseason.setdefault(x.constructorId, set()); cs.add(int(y))
        Q = qr[qr.raceId == r.id].sort_values("positionDisplayOrder")
        qrows = [[x.driverId, x.constructorId, clean(x.positionNumber), clean(x.timeMillis), clean(x.q1Millis), clean(x.q2Millis), clean(x.q3Millis)] for x in Q.itertuples()]
        race = {"round": int(r.round), "id": int(r.id), "gp": r.grandPrixId, "name": (g["fullName"] if g is not None else r.officialName), "short": (g["shortName"] if g is not None else None),
                "date": r.date, "circuit": r.circuitId, "circuitName": circ.loc[r.circuitId, "name"] if r.circuitId in circ.index else r.circuitId,
                "laps": clean(r.laps), "distance": clean(r.distance), "results": rows, "quali": qrows}
        S = sr[sr.raceId == r.id] if len(sr) else []
        if len(S):
            S = S.sort_values("positionDisplayOrder")
            race["sprint"] = [[x.driverId, x.constructorId, clean(x.positionNumber), str(x.positionText), clean(x.gridPositionNumber), clean(x.laps),
                               clean(x.reasonRetired) if isinstance(x.reasonRetired, str) else None, clean(x.points)] for x in S.itertuples()]
        out["races"].append(race)
    D = dst[dst.year == y].sort_values("positionDisplayOrder")
    out["drivers"] = [[clean(x.positionNumber), x.driverId, clean(x.points), bool(x.championshipWon == True)] for x in D.itertuples()]
    C = cst[cst.year == y].sort_values("positionDisplayOrder") if len(cst) else []
    out["constructors"] = [[clean(x.positionNumber), x.constructorId, clean(x.points), bool(getattr(x, "championshipWon", False) == True)] for x in C.itertuples()] if len(C) else []
    for x in D.itertuples():
        d = dseason.setdefault(x.driverId, {}).setdefault(int(y), {"teams": [], "entries": 0, "starts": 0})
        d["pos"], d["pts"], d["champ"] = clean(x.positionNumber), clean(x.points), bool(x.championshipWon == True)
    champ = [x[1] for x in out["drivers"] if x[3]]
    index["seasons"].append({"year": int(y), "races": len(out["races"]), "champion": champ[0] if champ else None,
                             "done": sum(1 for r in out["races"] if r["results"]),
                             "constructorsChampion": next((x[1] for x in out["constructors"] if x[3]), None)})
    json.dump(out, open(os.path.join(OUT, "seasons", "%d.json" % y), "w"), separators=(",", ":"), ensure_ascii=False, allow_nan=False)

TOT = ["totalChampionshipWins", "totalRaceEntries", "totalRaceStarts", "totalRaceWins", "totalPodiums", "totalPolePositions", "totalFastestLaps",
       "totalPoints", "totalChampionshipPoints", "totalGrandSlams", "totalDriverOfTheDay", "totalSprintRaceStarts", "totalSprintRaceWins", "totalRaceLaps"]
short = lambda k: k[5].lower() + k[6:]
# career counts from the results (a shared drive counts once per race); used instead of F1DB's totals for drivers
# whose results F1DB hasn't caught up with (anyone in a season filled from Ergast above)
filled_years = {y for y, _ in filled}
cnt = {}
for (did, rid), g in rr.groupby(["driverId", "raceId"]):
    c = cnt.setdefault(did, {"raceEntries": 0, "raceStarts": 0, "raceWins": 0, "podiums": 0, "polePositions": 0, "fastestLaps": 0, "points": 0.0})
    c["raceEntries"] += 1
    pt = set(g.positionText.astype(str)); pn = set(g.positionNumber.dropna())
    if not pt <= {"DNQ", "DNPQ", "DNS", "EX", "DNP"}: c["raceStarts"] += 1
    if 1 in pn: c["raceWins"] += 1
    if pn & {1, 2, 3}: c["podiums"] += 1
    if (g.polePosition == True).any(): c["polePositions"] += 1
    if (g.fastestLap == True).any(): c["fastestLaps"] += 1
    c["points"] += float(g.points.fillna(0).sum())
for x in sr.itertuples() if len(sr) else []:
    if x.driverId in cnt and pd.notna(x.points): cnt[x.driverId]["points"] += float(x.points)
titles = dst[dst.championshipWon == True].groupby("driverId").size().to_dict()
dj = {}
for did, d in drivers.iterrows():
    dj[did] = {"name": d["name"], "first": d["firstName"], "last": d["lastName"], "full": d["fullName"], "abbr": clean(d["abbreviation"]) if isinstance(d["abbreviation"], str) else None,
               "number": clean(d["permanentNumber"]), "nat": countries.get(d["nationalityCountryId"], d["nationalityCountryId"]),
               "born": clean(d["dateOfBirth"]) if isinstance(d["dateOfBirth"], str) else None, "died": d["dateOfDeath"] if isinstance(d["dateOfDeath"], str) else None,
               "best": {"championship": clean(d["bestChampionshipPosition"]), "grid": clean(d["bestStartingGridPosition"]), "race": clean(d["bestRaceResult"])},
               "totals": {short(k): clean(d[k]) for k in TOT if k in d}, "seasons": {str(y): v for y, v in sorted(dseason.get(did, {}).items())}}
    if any(int(y) in filled_years for y in dseason.get(did, {})) or pd.isna(d["totalRaceEntries"]):
        c = cnt.get(did, {})
        dj[did]["totals"].update({k: (round(v, 1) if isinstance(v, float) else v) for k, v in c.items()})
        dj[did]["totals"]["championshipWins"] = int(titles.get(did, 0))
        dj[did]["totalsSource"] = "counted from the results (F1DB's snapshot predates the latest races)"
cj = {}
CTOT = ["totalChampionshipWins", "totalRaceEntries", "totalRaceStarts", "totalRaceWins", "total1And2Finishes", "totalPodiums", "totalPolePositions", "totalFastestLaps", "totalPoints"]
for cid, c in cons.iterrows():
    cj[cid] = {"name": c["name"], "full": c["fullName"], "country": countries.get(c["countryId"], c["countryId"]), "totals": {short(k): clean(c[k]) for k in CTOT if k in c},
               "seasons": sorted(cseason.get(cid, []))}
json.dump(dj, open(os.path.join(OUT, "drivers.json"), "w"), separators=(",", ":"), ensure_ascii=False, allow_nan=False)
json.dump(cj, open(os.path.join(OUT, "constructors.json"), "w"), separators=(",", ":"), ensure_ascii=False, allow_nan=False)
index["fixes"] = FIX
index["counts"] = {"seasons": len(index["seasons"]), "races": int(sum(s["races"] for s in index["seasons"])), "drivers": len(dj), "constructors": len(cj),
                   "raceResults": int(len(rr)), "qualifyingResults": int(len(qr))}
json.dump(index, open(os.path.join(OUT, "index.json"), "w"), indent=1, ensure_ascii=False, allow_nan=False)
print(index["counts"], "first", index["seasons"][0]["year"], "last", index["seasons"][-1])
