"""Points & luck data for a past season (2005-2024), generated from the TracingInsights RaceData archive
(Ergast/Jolpica tables) instead of being written by hand from race reports like 2025 and 2026.
usage: python3 -I legacy_luck.py <racedata_dir> <year> <out data_<year>.js> [--review]

What it does
- top eight of the final standings; their official race and sprint positions ("ABS" when absent)
- points tables, half/double-points rounds and fastest-lap bonus points read back from the archive, so the
  actual totals reproduce the official standings (checked; the script stops if they don't)
- incidents from each non-finish's recorded reason:
    mechanical reasons -> "mech", puncture/tyre -> "tyre", wheel/pit/disqualification -> "team",
    collision -> "contact" (fault not checked, off by default), accident/spun off -> not counted (own error)
  restored to where he was running before it happened (median of his last laps, pit laps skipped);
  confidence from how much of the race was left
- curated.json next to this script overrides or adds incidents (checked against what is widely reported)"""
import json, os, sys
import numpy as np, pandas as pd

RD, YEAR, OUT = sys.argv[1], int(sys.argv[2]), sys.argv[3]
REVIEW = "--review" in sys.argv
HERE = os.path.dirname(os.path.abspath(__file__))
NA = "\\N"
rd = lambda n: pd.read_csv(os.path.join(RD, "data", n + ".csv"), na_values=NA)
RENAME = {tuple(k.split(" ", 1)): v for k, v in json.load(open(os.path.join(HERE, "..", "driver_codes.json")))["codes"].items()}
CUR = json.load(open(os.path.join(HERE, "curated.json"))) if os.path.exists(os.path.join(HERE, "curated.json")) else {}
CUR = CUR.get(str(YEAR), {})

EVENT_ID = {"Australian": "AUS", "Chinese": "CHN", "Japanese": "JPN", "Bahrain": "BHR", "Saudi Arabian": "SAU", "Miami": "MIA",
    "Emilia Romagna": "EMI", "Monaco": "MON", "Spanish": "ESP", "Canadian": "CAN", "Austrian": "AUT", "Styrian": "STY",
    "British": "GBR", "70th Anniversary": "70A", "Hungarian": "HUN", "Belgian": "BEL", "Dutch": "NED", "Italian": "ITA", "Tuscan": "TUS",
    "Russian": "SOC", "Azerbaijan": "AZE", "Singapore": "SGP", "Turkish": "TUR", "Eifel": "EIF", "Portuguese": "POR", "French": "FRA",
    "United States": "USA", "Mexico City": "MEX", "Mexican": "MEX", "São Paulo": "BRA", "Brazilian": "BRA", "Las Vegas": "LVG", "Qatar": "QAT",
    "Abu Dhabi": "ABU", "Sakhir": "SAK", "San Marino": "SMR", "European": "EUR", "Malaysian": "MAL", "German": "GER", "Korean": "KOR",
    "Indian": "IND"}
SHORT = {"United States": "United States", "Emilia Romagna": "Emilia Romagna", "70th Anniversary": "70th Anniversary"}
COUNTRY = {"Australian": "Australia", "Chinese": "China", "Japanese": "Japan", "Bahrain": "Bahrain", "Saudi Arabian": "Saudi Arabia",
    "Spanish": "Spain", "Canadian": "Canada", "Austrian": "Austria", "Styrian": "Styria", "British": "Britain", "Hungarian": "Hungary",
    "Belgian": "Belgium", "Dutch": "Netherlands", "Italian": "Italy", "Tuscan": "Tuscany", "Russian": "Russia", "Turkish": "Turkey",
    "Eifel": "Eifel", "Portuguese": "Portugal", "French": "France", "Mexican": "Mexico", "Brazilian": "Brazil", "San Marino": "San Marino",
    "European": "Europe", "Malaysian": "Malaysia", "German": "Germany", "Korean": "Korea", "Indian": "India"}
TEAM_NAME = {"Haas F1 Team": "Haas", "Alpine F1 Team": "Alpine", "RB F1 Team": "RB", "Spyker MF1": "Spyker", "MF1": "Midland"}
COLOUR = {"Ferrari": "#dc0000", "Red Bull": "#1e41ff", "Williams": "#005aff", "Mercedes": "#00a19c", "Brawn": "#9fbf00",
    "BAR": "#8c8c8c", "Honda": "#8c8c8c", "Lotus F1": "#b8962e", "Toyota": "#9e1b32", "Sauber": "#9b0000", "BMW Sauber": "#3d7ad6",
    "Force India": "#ff8c1a", "Racing Point": "#e8559b", "Aston Martin": "#006f62", "Alpine": "#2293d1", "AlphaTauri": "#4e7c9b",
    "Toro Rosso": "#2b4fb8", "RB": "#6692ff", "Alfa Romeo": "#9b0000", "Haas": "#8a8f93", "Jordan": "#e0c000", "Super Aguri": "#e03c3c"}
def colour(team, y):
    if team == "McLaren": return "#ff8000" if y >= 2017 else "#8c8c8c"
    if team == "Renault": return "#e6c200" if y >= 2016 else "#f2a900"
    return COLOUR.get(team, "#888888")
def lighten(h, f=0.45):
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(int(c + (255 - c) * f) for c in (r, g, b))

MECH = {"Engine", "Gearbox", "Brakes", "Suspension", "Hydraulics", "Power Unit", "Electrical", "Driveshaft", "Overheating", "Electronics",
        "Power loss", "Fuel pressure", "Technical", "Throttle", "Transmission", "Exhaust", "Alternator", "Water pressure", "Turbo", "Battery",
        "Fuel leak", "Undertray", "Heat shield fire", "Oil leak", "Mechanical", "Track rod", "Differential", "Vibrations", "Pneumatics",
        "Clutch", "Brake duct", "Seat", "Oil pressure", "Spark plugs", "Radiator", "Fuel pump", "Fuel system", "Water leak", "ERS", "Steering",
        "Wheel bearing", "Halfshaft", "Engine fire", "Fire", "Oil line", "Fuel rig", "Launch control", "Fuel", "Rear wing", "Front wing",
        "Distributor", "Out of fuel", "Engine misfire", "Cooling system", "Drivetrain", "Brake", "Stalled", "Injection", "Magneto", "Water pump",
        "Hydraulic", "Electric", "Debris"}
TYRE = {"Puncture", "Tyre"}
TEAM = {"Wheel", "Wheel nut", "Wheel rim", "Disqualified", "Excluded", "Refuelling"}
CONTACT = {"Collision", "Collision damage", "Damage"}
SELF = {"Accident", "Spun off"}
FINISHED = lambda s: s == "Finished" or (s.startswith("+") and "Lap" in s)

races = rd("races"); ry = races[races.year == YEAR].sort_values("round")
res = rd("results").merge(rd("status"), on="statusId"); res = res[res.raceId.isin(ry.raceId)]
drivers = rd("drivers").set_index("driverId")
con = rd("constructors").set_index("constructorId")["name"]
ds = rd("driver_standings"); ds = ds[ds.raceId == ry.raceId.iloc[-1]].sort_values("position")
lt = rd("lap_times"); lt = lt[lt.raceId.isin(ry.raceId)]
pits = rd("pit_stops"); pits = pits[pits.raceId.isin(ry.raceId)]
sp_path = os.path.join(RD, "data", "sprint_results.csv")
spr = pd.read_csv(sp_path, na_values=NA).merge(rd("status"), on="statusId") if os.path.exists(sp_path) else pd.DataFrame(columns=["raceId"])
spr = spr[spr.raceId.isin(ry.raceId)]

def code(did):
    d = drivers.loc[did]
    return RENAME.get((d.forename, d.surname)) or (d.code if isinstance(d.code, str) else d.surname.upper()[:3])

top = [int(x) for x in ds.driverId[:8]]
codes = [code(d) for d in top]
assert len(set(codes)) == 8, codes
RACE_PTS = [10, 8, 6, 5, 4, 3, 2, 1] if YEAR < 2010 else [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]
SPRINT_PTS = [3, 2, 1] if YEAR == 2021 else [8, 7, 6, 5, 4, 3, 2, 1]

# team: the one he drove most races for
team_of = {}
for d in top:
    t = res[res.driverId == d].constructorId.value_counts().idxmax()
    team_of[d] = TEAM_NAME.get(con[t], con[t])
DRV, seen = [], {}
surn = [drivers.loc[d].surname for d in top]
for d, c in zip(top, codes):
    dd = drivers.loc[d]; t = team_of[d]
    col = colour(t, YEAR); col = lighten(col) if t in seen else col; seen[t] = 1
    sname = {"Pablo Montoya": "Montoya"}.get(dd.surname, dd.surname)
    fname = "Juan Pablo" if sname == "Montoya" else dd.forename
    e = {"code": c, "name": "%s %s" % (fname, sname), "team": t, "color": col}
    if surn.count(dd.surname) > 1: e["short"] = "%s. %s" % (fname[0], sname)
    DRV.append(e)
OFFICIAL = {c: float(ds[ds.driverId == d].points.iloc[0]) for d, c in zip(top, codes)}

def mult_and_fl(rows, table):
    """Points multiplier for the round (0.5 / 1 / 2) and any bonus point (fastest lap) per tracked driver."""
    best, fl = 1.0, {}
    exp = {}
    for r in rows.itertuples():
        p = int(r.position) if pd.notna(r.position) else None
        exp[r.driverId] = table[p - 1] if p and p <= len(table) else 0
    for m in (1.0, 0.5, 2.0):
        miss = sum(1 for r in rows.itertuples() if abs(r.points - m * exp[r.driverId]) > 1e-6)
        if miss <= 1 and any(exp.values()): best = m; break
    for r in rows.itertuples():
        extra = r.points - best * exp[r.driverId]
        if abs(extra) > 1e-6 and r.driverId in top: fl[code(r.driverId)] = round(float(extra), 1)
    return best, fl

ROUNDS, INC, EXC, REV = [], [], [], []
ids = set()
for x in ry.itertuples():
    nm = x.name.replace(" Grand Prix", "")
    rid = EVENT_ID.get(nm, nm[:3].upper())
    assert rid not in ids, rid; ids.add(rid)
    R = res[res.raceId == x.raceId]
    def arr(T):
        out = []
        for d in top:
            r = T[T.driverId == d]
            if r.empty: out.append("ABS")
            else: out.append(int(r.position.iloc[0]) if pd.notna(r.position.iloc[0]) else None)
        return out
    rnd = {"id": rid, "name": COUNTRY.get(nm, SHORT.get(nm, nm)), "race": arr(R)}
    m, fl = mult_and_fl(R, RACE_PTS)
    if m != 1: rnd["mult"] = m
    if fl: rnd["fl"] = fl
    S = spr[spr.raceId == x.raceId]
    if len(S):
        rnd["sprint"] = arr(S)
        sm, sfl = mult_and_fl(S, SPRINT_PTS)
        assert sm == 1 and not sfl, (rid, sm, sfl)
    ROUNDS.append(rnd)
    total = int(R[R.positionOrder == 1].laps.iloc[0])
    L = lt[lt.raceId == x.raceId]; P = pits[pits.raceId == x.raceId]
    for d, c in zip(top, codes):
        r = R[R.driverId == d]
        if r.empty: REV.append((rid, c, "ABSENT", "", "")); continue
        r = r.iloc[0]; st = str(r.status)
        if FINISHED(st): continue
        laps = int(r.laps) if pd.notna(r.laps) else 0
        mine = L[L.driverId == d].sort_values("lap")
        pitlaps = set(P[P.driverId == d].lap) | set(P[P.driverId == d].lap + 1)
        tail = mine[(mine.lap > max(0, laps - 5)) & ~mine.lap.isin(pitlaps)]
        if len(tail): run = int(np.median(tail.position))
        elif len(mine): run = int(mine.position.iloc[-1])
        else: run = int(r.grid) if pd.notna(r.grid) and r.grid > 0 else None
        if st in ("Disqualified", "Excluded") and len(mine): run = int(mine.position.iloc[-1])
        frac = laps / max(total, 1)
        classified = int(r.position) if pd.notna(r.position) else None
        key = "%s-%s" % (c, rid)
        cur = CUR.get(key)
        REV.append((rid, c, st, "lap %d/%d" % (laps, total), "running P%s" % run))
        if cur and cur.get("exclude"):
            EXC.append({"d": c, "r": rid, "why": cur["exclude"]}); continue
        if st in MECH: cat = "mech"
        elif st in TYRE: cat = "tyre"
        elif st in TEAM: cat = "team"
        elif st in CONTACT: cat = "contact"
        elif st in SELF:
            if not cur: EXC.append({"d": c, "r": rid, "why": "Crashed out (archive: %s, lap %d of %d). Treated as his own error." % (st.lower(), laps, total)}); continue
            cat = "hit"
        else:
            if not cur: EXC.append({"d": c, "r": rid, "why": "%s (lap %d of %d); the archive gives no cause, so it isn't counted." % (st, laps, total)}); continue
            cat = "mech"
        if run is None and not (cur and cur.get("anchor")): continue
        anchor = (cur or {}).get("anchor") or run
        if run is None: run = anchor
        if classified and anchor >= classified: continue          # was classified at least as high: nothing lost
        conf = "high" if frac >= 0.6 else "med" if frac >= 0.3 else "low"
        if cat == "tyre" and conf == "high": conf = "med"
        if cat == "contact": conf = "low"
        if cat == "team" and st in ("Disqualified", "Excluded"): conf = "med"
        o = lambda n: {1: "1st", 2: "2nd", 3: "3rd"}.get(n, "%dth" % n)
        what = {"mech": st.lower() + " failure" if st not in ("Technical", "Mechanical", "Power loss", "Overheating", "Vibrations", "Out of fuel") else st.lower(),
                "tyre": st.lower(), "team": "disqualified" if st in ("Disqualified", "Excluded") else st.lower() + " problem",
                "contact": "collision", "hit": "taken out", "mech_": ""}[cat]
        what = what.replace("failure failure", "failure").replace("fire failure", "fire").replace("leak failure", "leak")
        title = ("%s while %s" % (what[0].upper() + what[1:], o(run)) if cat != "team" or st not in ("Disqualified", "Excluded")
                 else "Disqualified from %s" % o(run))
        if laps <= 1 and st not in ("Disqualified", "Excluded"): title = ("%s on lap 1 (from %s on the grid)" if not len(mine) else "%s on lap 1, while %s") % (what[0].upper() + what[1:], o(run))
        if laps == 0 and st in MECH and not len(mine): title = "%s, didn't start the race" % (what[0].upper() + what[1:])
        note = ("Out on lap %d of %d (archive reason: %s), running %s over his last laps. Restored to %s." % (laps, total, st.lower(), o(run), o(anchor))
                if st not in ("Disqualified", "Excluded") else "Finished %s on the road, then disqualified. Restored to %s." % (o(run), o(anchor)))
        if cat == "contact": note += " Who was at fault isn't checked, so this category is off by default."
        inc = {"d": c, "r": rid, "s": "R", "anchor": int(anchor), "cat": cat, "conf": conf, "title": title, "note": note, "auto": True}
        if cur: inc.update({k: v for k, v in cur.items() if k in ("cat", "conf", "title", "note", "anchor", "order", "remove")}); inc["auto"] = False
        INC.append(inc)
    if len(S):
        for d, c in zip(top, codes):
            r = S[S.driverId == d]
            if r.empty: continue
            r = r.iloc[0]; st = str(r.status)
            if FINISHED(st): continue
            REV.append((rid + " sprint", c, st, "lap %s" % r.laps, "grid P%s" % r.grid))

rorder = {r["id"]: i for i, r in enumerate(ROUNDS)}
used = {"%s-%s" % (i["d"], i["r"]) for i in INC} | {"%s-%s" % (e["d"], e["r"]) for e in EXC}
for k in CUR:
    if k != "_add" and k not in used: print("WARNING curated key matched nothing:", YEAR, k)
# curated additions (finished-but-unlucky, injuries, race control)
for key, cur in CUR.items():
    if "add" in cur:
        for a in cur["add"]:
            assert a["d"] in codes and a["r"] in rorder, (YEAR, a["d"], a["r"])
            INC.append({**a, "auto": False})
# order incidents by driver order then round order
INC.sort(key=lambda i: (codes.index(i["d"]), rorder[i["r"]]))
EXC.sort(key=lambda i: (codes.index(i["d"]), rorder[i["r"]]))

# actual totals must reproduce the standings
tot = {c: 0.0 for c in codes}
for rnd in ROUNDS:
    for kind, table in (("race", RACE_PTS), ("sprint", SPRINT_PTS)):
        if kind not in rnd: continue
        for i, p in enumerate(rnd[kind]):
            if isinstance(p, int) and p <= len(table): tot[codes[i]] += table[p - 1] * (rnd.get("mult", 1) if kind == "race" else 1)
    for c, v in rnd.get("fl", {}).items(): tot[c] += v
bad = {c: (tot[c], OFFICIAL[c]) for c in codes if abs(tot[c] - OFFICIAL[c]) > 1e-6}
if bad: raise SystemExit("%d totals don't reproduce the standings: %s" % (YEAR, bad))

if REVIEW:
    for r in REV: print(YEAR, *r)
    sys.exit()

num = lambda v: int(v) if float(v).is_integer() else v
champ = DRV[0]["name"]
js = ["// %d F1 season, generated by pipeline/luck/legacy_luck.py from the TracingInsights RaceData archive (Ergast/Jolpica tables)." % YEAR,
      "// Official classification; actual totals reproduce the final standings (checked). Incidents marked auto come from the",
      "// archive's retirement reasons and running positions, not from race reports; curated ones are in pipeline/luck/curated.json.",
      "const SEASON = %s;" % json.dumps({"year": YEAR, "after": ROUNDS[-1]["name"], "done": len(ROUNDS), "total": len(ROUNDS), "final": True, "auto": True,
           "goodLuck": "a rival's failure that promoted him, for example", "remaining": ""}, ensure_ascii=False),
      "const DRIVERS = %s;" % json.dumps(DRV, ensure_ascii=False, indent=1),
      "const OFFICIAL = %s;" % json.dumps({c: num(v) for c, v in OFFICIAL.items()}),
      "const RACE_PTS = %s;" % json.dumps(RACE_PTS), "const SPRINT_PTS = %s;" % json.dumps(SPRINT_PTS),
      "const ROUNDS = %s;" % json.dumps(ROUNDS, ensure_ascii=False),
      "const CATEGORIES = %s;" % json.dumps({
          "mech": {"label": "Mechanical failure / DNS", "on": True},
          "tyre": {"label": "Puncture / tyre failure", "on": True},
          "team": {"label": "Pit-stop / strategy / car-legality blunder", "on": True},
          "hit": {"label": "Taken out by another driver (checked)", "on": True},
          "sc": {"label": "Safety car / race control", "on": True},
          "injury": {"label": "Injury or illness (missed races)", "on": True},
          "contact": {"label": "Collision, fault not checked", "on": False}}, indent=1),
      "const INCIDENTS = %s;" % json.dumps(INC, ensure_ascii=False, indent=1),
      "const EXCLUDED = %s;" % json.dumps(EXC, ensure_ascii=False, indent=1)]
open(OUT, "w").write("\n".join(js) + "\n")
print(YEAR, "top8", codes, "incidents", len(INC), "(auto %d)" % sum(i["auto"] for i in INC), "excluded", len(EXC))
