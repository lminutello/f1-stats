"""Seasons before the FastF1/TracingInsights era (2005-2017), rebuilt from the TracingInsights RaceData archive
(Ergast/Jolpica tables: lap times from 1996, pit stops, qualifying, safety cars).
usage:
  python3 -I legacy.py season <racedata_dir> <year> <out_dir>   write <out_dir>/<year>/<Event>/{Race,Qualifying}/... in the
                                                                   same layout analyze.py reads (marked "legacy": no tyre
                                                                   compounds, no sector times, gaps only at the finish line)
  python3 -I legacy.py official <racedata_dir> <year> <data_dir>  official.json (classification + Q1/Q2/Q3) for a
                                                                   TracingInsights season, from the same tables
  python3 -I legacy.py odds <racedata_dir> <year> <odds_file>      pre-season 'favourite' file for seasons without
                                                                   archived odds: previous championship position
What the old data lacks: tyre compound (one shared tyre-age term per race), sector timestamps (clean air = 2 s gap at
the line, before and after the lap), track status (safety cars from the archive's SC/VSC tables plus a slow-lap check)."""
import json, os, sys
import numpy as np, pandas as pd

MODE, RD, YEAR, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
NA = "\\N"
rd = lambda name: pd.read_csv(os.path.join(RD, "data", name + ".csv"), na_values=NA, keep_default_na=True)

# The same three letters were reused by different drivers over the years; the earlier one gets another code
# so all-seasons records never mix two people.
RENAME = {("Christijan", "Albers"): "ALS", ("Robert", "Doornbos"): "DRB", ("Rio", "Haryanto"): "HRY",
          ("Michael", "Schumacher"): "SCH", ("Ralf", "Schumacher"): "RSC", ("Giorgio", "Pantano"): "PNT", ("Jean-Éric", "Vergne"): "JEV"}
TEAM_NAME = {"Haas F1 Team": "Haas", "Spyker MF1": "Spyker", "MF1": "Midland", "Alpine F1 Team": "Alpine", "RB F1 Team": "RB"}
TEAM_YEAR_NAME = {("Lotus", 2010): "Lotus Racing", ("Lotus", 2011): "Team Lotus", ("Renault", 2011): "Lotus Renault"}
TEAM_COLOUR = {"Ferrari": "dc0000", "Red Bull": "1e41ff", "Williams": "005aff", "Mercedes": "00d2be", "Brawn": "b8e000",
    "BAR": "b7b7b7", "Honda": "c8c8c8", "Renault": "f2c200", "Lotus Renault": "1a1a1a", "Lotus F1": "b8962e",
    "Toyota": "9e1b32", "Sauber": "4d6a8c", "BMW Sauber": "3d7ad6", "Jordan": "f3d500", "Midland": "e05a1b", "Spyker": "f26522",
    "Force India": "ff8c1a", "Minardi": "3a3a3a", "Toro Rosso": "2b4fb8", "Super Aguri": "e03c3c", "Virgin": "d10a10",
    "Marussia": "8b0000", "Manor Marussia": "ff3d00", "Lotus Racing": "0b6623", "Team Lotus": "0b6623", "Caterham": "0b6623",
    "HRT": "8a8a8a", "Haas": "b6babd"}
def mclaren(y): return "ff8000" if y >= 2017 else "9c9c9c"
CIRCUIT = {  # Ergast circuitRef -> short name analyze.py knows (display name, track type are looked up there)
    "albert_park": "Melbourne", "sepang": "Kuala Lumpur", "bahrain": "Sakhir", "imola": "Imola", "catalunya": "Catalunya",
    "monaco": "Monte Carlo", "nurburgring": "Nürburgring", "villeneuve": "Montreal", "indianapolis": "Indianapolis",
    "magny_cours": "Magny-Cours", "silverstone": "Silverstone", "hockenheimring": "Hockenheim", "hungaroring": "Hungaroring",
    "istanbul": "Istanbul", "monza": "Monza", "spa": "Spa-Francorchamps", "shanghai": "Shanghai", "interlagos": "Interlagos",
    "suzuka": "Suzuka", "fuji": "Fuji", "valencia": "Valencia", "marina_bay": "Singapore", "yas_marina": "Yas Marina Circuit",
    "yeongam": "Yeongam", "buddh": "Buddh", "americas": "Austin", "red_bull_ring": "Spielberg", "sochi": "Sochi",
    "rodriguez": "Mexico City", "baku": "Baku", "ricard": "Paul Ricard"}

races = rd("races")
drivers = rd("drivers")

def codes_for(ids):
    """Driver codes as the timing feed would show them, with the reused codes resolved (see RENAME)."""
    out = {}
    for _, d in drivers[drivers.driverId.isin(ids)].iterrows():
        c = RENAME.get((d.forename, d.surname)) or (d.code if isinstance(d.code, str) else d.surname.upper()[:3])
        out[int(d.driverId)] = c
    dup = [c for c in set(out.values()) if list(out.values()).count(c) > 1]
    if dup: raise SystemExit("two drivers share a code %s: add them to RENAME" % dup)
    return out

def team_name(name, y): return TEAM_YEAR_NAME.get((name, y), TEAM_NAME.get(name, name))

def secs(t):
    if not isinstance(t, str) or not t.strip(): return None
    p = t.split(":"); v = 0.0
    for x in p: v = v * 60 + float(x)
    return v

if MODE == "odds":
    # previous season's final championship order; drivers who did not score a classification then go to the right
    st = rd("driver_standings").merge(races[["raceId", "year", "round"]], on="raceId")
    prev = st[st.year == YEAR - 1]
    last = prev[prev["round"] == prev["round"].max()]
    cur_ids = rd("results").merge(races[["raceId", "year"]], on="raceId").query("year == @YEAR").driverId.unique()
    cm = codes_for(list(last.driverId) + list(cur_ids))
    rank = {cm[int(r.driverId)]: int(r.position) for r in last.itertuples() if int(r.driverId) in cm}
    # current-season codes keep the timing feed's spelling where it differs (2018+ comes from TracingInsights)
    allres = rd("results").merge(races[["raceId", "year"]], on="raceId")
    before = allres[(allres.year < YEAR) & allres.driverId.isin(cur_ids)].groupby("driverId").raceId.nunique()
    starts = {cm[int(i)]: int(n) for i, n in before.items()}
    doc = {"starts": starts, "source": "no pre-season odds archived for %d; the left side is the better finisher in the %d championship" % (YEAR, YEAR - 1),
           "rule": "prev", "prev": rank, "odds": {}, "fav": {}}
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    json.dump(doc, open(OUT, "w"), indent=1, ensure_ascii=False)
    print(YEAR, "prev-season order for", len(rank), "drivers")
    sys.exit()

ry = races[races.year == YEAR].sort_values("round")
res = rd("results"); res = res[res.raceId.isin(ry.raceId)]
qual = rd("qualifying"); qual = qual[qual.raceId.isin(ry.raceId)]
con = rd("constructors").set_index("constructorId")["name"]
circ = rd("circuits").set_index("circuitId")["circuitRef"]
cm = codes_for(res.driverId.unique())

def official_doc(rid):
    r = res[res.raceId == rid]; q = qual[qual.raceId == rid]
    race = {cm[int(x.driverId)]: {"pos": int(x.position) if pd.notna(x.position) else None, "laps": int(x.laps),
                                  "text": str(x.positionText)} for x in r.itertuples()}
    qr = {cm[int(x.driverId)]: {s: secs(getattr(x, s.lower())) for s in ("Q1", "Q2", "Q3")} for x in q.itertuples()}
    x = ry[ry.raceId == rid].iloc[0]; win = r[r.positionOrder == 1]
    meta = {"date": "%s %s" % (x.date, x.time if isinstance(x.time, str) else "12:00:00"), "laps": int(win.laps.iloc[0]) if len(win) else None,
            "short": CIRCUIT.get(circ[x.circuitId], circ[x.circuitId])}
    return {"race": race, "quali": qr, "meta": meta, "source": "Ergast/Jolpica tables (TracingInsights RaceData archive)"}

if MODE == "official":
    # match the archive's event folders by name
    n = 0
    for x in ry.itertuples():
        d = os.path.join(OUT, str(YEAR), x.name, "Race")
        if not os.path.isdir(d): print("no archive folder for", x.name); continue
        json.dump(official_doc(x.raceId), open(os.path.join(d, "official.json"), "w")); n += 1
    print(YEAR, "official results written for", n, "races"); sys.exit()

# ---- MODE == "season"
lt = rd("lap_times"); lt = lt[lt.raceId.isin(ry.raceId)]
pits = rd("pit_stops"); pits = pits[pits.raceId.isin(ry.raceId)]
sc = pd.read_csv(os.path.join(RD, "data", "safety_cars.csv"), na_values=NA)
vsc_p = os.path.join(RD, "data", "virtual_safety_cars.csv")
vsc = pd.read_csv(vsc_p, na_values=NA) if os.path.exists(vsc_p) else pd.DataFrame(columns=["Race", "Deployed", "Retreated"])
rf_p = os.path.join(RD, "data", "red_flags.csv")
rflag = pd.read_csv(rf_p, na_values=NA) if os.path.exists(rf_p) else pd.DataFrame()
written = 0
for x in ry.itertuples():
    rid, ev = x.raceId, x.name
    L = lt[lt.raceId == rid].copy()
    R = res[res.raceId == rid]
    if L.empty: print("no lap times:", ev); continue
    team_of = {int(r.driverId): team_name(con[r.constructorId], YEAR) for r in R.itertuples()}
    L["drv"] = L.driverId.map(cm); L["team"] = L.driverId.map(team_of)
    L = L.sort_values(["driverId", "lap"])
    L["time"] = L.milliseconds / 1000.0
    L["sesT"] = L.groupby("driverId").time.cumsum()
    P = pits[pits.raceId == rid]
    pin = set(zip(P.driverId, P.lap)); pout = set(zip(P.driverId, P.lap + 1))
    L["pin"] = [1.0 if (d, l) in pin else np.nan for d, l in zip(L.driverId, L.lap)]
    L["pout"] = [1.0 if (d, l) in pout else np.nan for d, l in zip(L.driverId, L.lap)]
    stint, life = [], []
    for d, g in L.groupby("driverId", sort=False):
        stops = sorted(P[P.driverId == d].lap)
        for l in g.lap:
            k = sum(1 for s in stops if s < l); last = max([s for s in stops if s < l], default=0)
            stint.append(k + 1); life.append(l - last)
    L["stint"], L["life"] = stint, life
    # neutralised laps: archive SC / VSC / red-flag tables, plus any lap where the whole field is >15% off its pace
    neutral = set()
    title = "%d %s" % (YEAR, ev)
    for tab in (sc, vsc):
        for r in tab[tab.Race == title].itertuples():
            a = int(r.Deployed); b = int(r.Retreated) if pd.notna(r.Retreated) else int(L.lap.max())
            neutral.update(range(a, b + 2))
    if len(rflag) and "Race" in rflag:
        for r in rflag[rflag.Race == title].itertuples():
            lap = getattr(r, "Lap", None)
            if pd.notna(lap): neutral.update(range(int(lap) - 1, int(lap) + 2))
    med_by_lap = L[L.lap > 1].groupby("lap").time.median()
    base = med_by_lap.median()
    neutral.update(int(l) for l, v in med_by_lap.items() if v > base * 1.15)
    L["status"] = ["4" if l in neutral else "1" for l in L.lap]
    n = len(L)
    js = {"drv": list(L.drv), "team": list(L.team), "compound": ["UNKNOWN"] * n, "status": list(L.status),
          "time": [float(v) for v in L.time], "lap": [int(v) for v in L.lap], "stint": [int(v) for v in L.stint],
          "life": [int(v) for v in L.life], "pos": [int(v) for v in L.position], "sesT": [float(v) for v in L.sesT],
          "lST": ["None"] * n, "pin": ["None" if pd.isna(v) else v for v in L.pin], "pout": ["None" if pd.isna(v) else v for v in L.pout],
          "s1T": ["None"] * n, "s2T": ["None"] * n, "ff1G": ["False"] * n, "dNum": [str(int(v)) for v in L.driverId]}
    d = os.path.join(OUT, str(YEAR), ev, "Race"); os.makedirs(d, exist_ok=True)
    json.dump(js, open(os.path.join(d, "session_laptimes.json"), "w"))
    win = R[R.positionOrder == 1]
    total = int(win.laps.iloc[0]) if len(win) else int(L.lap.max())
    short = CIRCUIT.get(circ[x.circuitId], circ[x.circuitId])
    json.dump({"t0_date": "%s %s" % (x.date, x.time if isinstance(x.time, str) else "12:00:00"), "total_laps": total, "legacy": True,
               "session_info": {"Meeting": {"Circuit": {"ShortName": short}}}}, open(os.path.join(d, "session_info.json"), "w"))
    dj = []
    season_ids = res.driverId.unique()
    sn = drivers[drivers.driverId.isin(season_ids)].surname.value_counts()
    for r in R.itertuples():
        dd = drivers[drivers.driverId == r.driverId].iloc[0]; tn = team_of[int(r.driverId)]
        surname = {"Pablo Montoya": "Montoya"}.get(dd.surname, dd.surname)
        lname = surname if sn.get(dd.surname, 0) < 2 else "%s. %s" % (dd.forename[0], surname)   # M. / R. Schumacher
        dj.append({"driver": cm[int(r.driverId)], "fn": "Juan Pablo" if surname == "Montoya" else dd.forename, "ln": lname, "team": tn,
                   "tc": mclaren(YEAR) if tn == "McLaren" else TEAM_COLOUR.get(tn, "888888")})
    json.dump({"drivers": dj}, open(os.path.join(d, "drivers.json"), "w"), ensure_ascii=False)
    json.dump(official_doc(rid), open(os.path.join(d, "official.json"), "w"))
    Q = qual[qual.raceId == rid]
    if len(Q):
        rows = [(cm[int(q.driverId)], s, secs(getattr(q, s.lower()))) for q in Q.itertuples() for s in ("Q1", "Q2", "Q3")]
        rows = [r for r in rows if r[2]]
        qd = os.path.join(OUT, str(YEAR), ev, "Qualifying"); os.makedirs(qd, exist_ok=True)
        json.dump({"drv": [r[0] for r in rows], "qs": [r[1] for r in rows], "time": [r[2] for r in rows],
                   "del": ["False"] * len(rows), "compound": ["UNKNOWN"] * len(rows)}, open(os.path.join(qd, "session_laptimes.json"), "w"))
    written += 1
print(YEAR, "legacy races written:", written, "of", len(ry))
