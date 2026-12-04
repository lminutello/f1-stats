"""Season race-pace model: team-mate gaps in raw, corrected, clean-air and damage-removed race pace, plus qualifying.
usage: python3 -I analyze.py <season_data_dir> <out_dir> <year> [clean_gap_seconds]
<season_data_dir> holds <Event>/Race/... and <Event>/Qualifying/... from TracingInsights (see fetch.py).
Documented damage / car problems are read from issues/<year>.json next to this script when it exists."""
import json, os, sys, math, collections
import numpy as np, pandas as pd
DATA, OUT, YEAR = sys.argv[1], sys.argv[2], sys.argv[3]
CLEAN_GAP = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
DIRTY_GAP = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
TYPES = {"fast": "High-speed flowing", "power": "Power and braking", "tech": "Technical / street", "mixed": "Mixed"}
EVENT_ID = {"Australian": "AUS", "Chinese": "CHN", "Japanese": "JPN", "Bahrain": "BHR", "Saudi Arabian": "SAU", "Miami": "MIA",
    "Emilia Romagna": "EMI", "Monaco": "MON", "Spanish": "ESP", "Barcelona": "BCN", "Canadian": "CAN", "Austrian": "AUT", "Styrian": "STY",
    "British": "GBR", "70th Anniversary": "70A", "Hungarian": "HUN", "Belgian": "BEL", "Dutch": "NED", "Italian": "ITA", "Tuscan": "TUS",
    "Russian": "SOC", "Brazilian": "BRA", "San Marino": "SMR", "European": "EUR", "Malaysian": "MAL", "German": "GER", "Korean": "KOR", "Indian": "IND", "Mexican": "MEX", "Azerbaijan": "AZE", "Singapore": "SGP", "Turkish": "TUR", "Eifel": "EIF", "Portuguese": "POR", "French": "FRA",
    "United States": "USA", "Mexico City": "MEX", "São Paulo": "BRA", "Las Vegas": "LVG", "Qatar": "QAT", "Abu Dhabi": "ABU", "Sakhir": "SAK"}
CIRCUIT = {  # timing-feed short name -> (display name, track type)
    "Melbourne": ("Albert Park", "mixed"), "Shanghai": ("Shanghai", "mixed"), "Suzuka": ("Suzuka", "fast"), "Sakhir": ("Sakhir", "power"),
    "Sakhir Outer Track": ("Sakhir Outer", "power"), "Jeddah": ("Jeddah", "fast"), "Miami": ("Miami", "mixed"), "Imola": ("Imola", "mixed"),
    "Monte Carlo": ("Monaco", "tech"), "Catalunya": ("Barcelona", "fast"), "Montreal": ("Montreal", "power"), "Spielberg": ("Red Bull Ring", "power"),
    "Silverstone": ("Silverstone", "fast"), "Hungaroring": ("Hungaroring", "tech"), "Spa-Francorchamps": ("Spa", "fast"), "Zandvoort": ("Zandvoort", "tech"),
    "Monza": ("Monza", "power"), "Mugello": ("Mugello", "fast"), "Sochi": ("Sochi", "power"), "Nürburgring": ("Nürburgring", "mixed"),
    "Algarve International Circuit": ("Portimão", "mixed"), "Istanbul": ("Istanbul", "mixed"), "Yas Marina Circuit": ("Yas Marina", "mixed"),
    "Baku": ("Baku", "power"), "Paul Ricard": ("Paul Ricard", "mixed"), "Austin": ("COTA", "fast"), "Mexico City": ("Mexico City", "power"),
    "Interlagos": ("Interlagos", "mixed"), "Losail": ("Lusail", "fast"), "Lusail": ("Lusail", "fast"), "Singapore": ("Marina Bay", "tech"),
    "Las Vegas": ("Las Vegas", "power"), "Madring": ("Madring", "tech"), "Kuala Lumpur": ("Sepang", "fast"),
    "Indianapolis": ("Indianapolis", "power"), "Magny-Cours": ("Magny-Cours", "mixed"), "Hockenheim": ("Hockenheim", "power"),
    "Fuji": ("Fuji", "mixed"), "Valencia": ("Valencia", "tech"), "Yeongam": ("Yeongam", "mixed"), "Buddh": ("Buddh", "fast"),
    "Hockenheimring": ("Hockenheim", "power"), "Sepang": ("Sepang", "fast")}
LINE = {"Mercedes": "mercedes", "Red Bull Racing": "red-bull", "Red Bull": "red-bull", "Ferrari": "ferrari", "McLaren": "mclaren",
    "AlphaTauri": "racing-bulls", "RB": "racing-bulls", "Racing Bulls": "racing-bulls", "Toro Rosso": "racing-bulls",
    "Alpine": "alpine", "Renault": "alpine", "Haas F1 Team": "haas", "Haas": "haas",
    "Alfa Romeo": "sauber", "Alfa Romeo Racing": "sauber", "Kick Sauber": "sauber", "Sauber": "sauber", "Audi": "sauber",
    "Williams": "williams", "Racing Point": "aston-martin", "Aston Martin": "aston-martin", "Cadillac": "cadillac",
    # older names, same lineage (legacy seasons and 2018-19)
    "BAR": "mercedes", "Honda": "mercedes", "Brawn": "mercedes", "Minardi": "racing-bulls", "Lotus Renault": "alpine", "Lotus F1": "alpine",
    "Jordan": "aston-martin", "Midland": "aston-martin", "Spyker": "aston-martin", "Force India": "aston-martin",
    "Racing Point Force India": "aston-martin", "BMW Sauber": "sauber", "Alfa Romeo Racing": "sauber",
    "Virgin": "manor", "Marussia": "manor", "Manor Marussia": "manor", "Manor": "manor",
    "Lotus Racing": "caterham", "Team Lotus": "caterham", "Caterham": "caterham", "Toyota": "toyota", "Super Aguri": "super-aguri", "HRT": "hrt"}
POINTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]

def session_info(ev, data=None):
    """The archive's session_info.json; when the archive lacks it (2018 Australia) a stand-in from official.json."""
    data = data or DATA
    p = os.path.join(data, ev, "Race", "session_info.json")
    if os.path.exists(p):
        si = json.load(open(p))
        si["t0_date"] = si.get("t0_date") or si.get("session_info", {}).get("StartDate")
        return si
    o = os.path.join(data, ev, "Race", "official.json")
    m = json.load(open(o)).get("meta") if os.path.exists(o) else None
    if not m: return None
    return {"t0_date": m["date"], "total_laps": m["laps"], "session_info": {"Meeting": {"Circuit": {"ShortName": m["short"]}}}}

def rounds_for(data):
    rows = []
    for ev in os.listdir(data):
        si = session_info(ev, data)
        if not si or not si.get("t0_date") or not os.path.exists(os.path.join(data, ev, "Race", "session_laptimes.json")): continue
        short = si["session_info"]["Meeting"]["Circuit"]["ShortName"]
        name = ev.replace(" Grand Prix", "")
        circ, typ = CIRCUIT.get(short, (short, "mixed"))
        rows.append((si["t0_date"], ev, EVENT_ID.get(name, name[:3].upper()), circ, typ))
    rows.sort()
    return [r[1:] for r in rows]

ROUNDS = rounds_for(DATA)
ip = os.path.join(HERE, "issues", YEAR + ".json")
ISSUES = [(i["d"], i["r"], i["from"], i["to"], i["note"]) for i in json.load(open(ip))] if os.path.exists(ip) else []
SLICKS = {"SOFT", "MEDIUM", "HARD", "HYPERSOFT", "ULTRASOFT", "SUPERSOFT", "SUPERHARD"}   # 2018 used the longer range
DRY = SLICKS | {"UNKNOWN"}            # legacy seasons: dry tyre of unknown compound

def num(col):
    return pd.to_numeric(pd.Series(col).replace("None", np.nan), errors="coerce")

def load_race(ev):
    lt = json.load(open(os.path.join(DATA, ev, "Race", "session_laptimes.json")))
    df = pd.DataFrame({k: lt[k] for k in ["drv", "team", "compound", "status"]})
    for k in ["time", "lap", "stint", "life", "pos", "sesT", "lST", "pin", "pout", "s1T", "s2T"]:
        df[k] = num(lt[k]).values
    df["ff1G"] = [str(x) == "True" for x in lt["ff1G"]]
    df["status"] = df["status"].astype(str)
    df["dNum"] = [str(x) for x in lt.get("dNum", [""] * len(df))]
    # the odd lap with no team name (2018 Monza): use the driver's team from his other laps
    known = df[~df["team"].isin([None, "None", "nan"])].groupby("drv")["team"].agg(lambda s: s.mode().iloc[0])
    df["team"] = df["drv"].map(known).fillna(df["team"])
    df = df.sort_values(["drv", "lap"]).reset_index(drop=True)
    df.attrs["filled"] = fill_from_openf1(df, os.path.join(DATA, ev, "Race", "openf1_stints.json"))
    return df

def fill_from_openf1(df, path):
    """Cross-reference: where the archive has no tyre compound or tyre age for a lap, take it from OpenF1's stints
    (written by crossref.py). Returns how many laps were filled."""
    if not os.path.exists(path): return 0
    stints = json.load(open(path)); n = 0
    known = SLICKS | {"INTERMEDIATE", "WET"}
    for st in stints:
        num_, a, b, comp, age0 = str(st.get("driver_number")), st.get("lap_start"), st.get("lap_end"), st.get("compound"), st.get("tyre_age_at_start")
        if a is None or b is None or comp not in known: continue
        m = (df["dNum"] == num_) & (df["lap"] >= a) & (df["lap"] <= b)
        miss_c = m & ~df["compound"].isin(known); miss_l = m & df["life"].isna()
        df.loc[miss_c, "compound"] = comp
        if age0 is not None: df.loc[miss_l, "life"] = age0 + (df.loc[miss_l, "lap"] - a) + 1
        n += int(miss_c.sum() + miss_l.sum())
    return n

def official(ev):
    """Official classification and qualifying times from Jolpica, written by crossref.py (absent = not cross-checked)."""
    p = os.path.join(DATA, ev, "Race", "official.json")
    return json.load(open(p)) if os.path.exists(p) else None

def add_gaps(df):
    """Gap to the car physically ahead at start line, S1, S2 and finish line of each lap."""
    def gaps_at(col, pool_mask):
        pool = df.loc[pool_mask & df[col].notna(), col].values
        pool = np.sort(pool)
        t = df[col].values
        if len(pool) == 0: return np.full(len(t), np.nan)     # legacy seasons have no sector timestamps
        idx = np.searchsorted(pool, t, side="left")  # elements strictly before t
        prev = np.where(idx > 0, pool[np.clip(idx - 1, 0, len(pool) - 1)], np.nan)
        g = t - prev
        g[np.isnan(t)] = np.nan
        return g
    on_track_at_line = df["pin"].isna()                      # in-laps cross the line in the pit lane
    df["g_end"] = gaps_at("sesT", on_track_at_line)
    df["g_start"] = df.groupby("drv")["g_end"].shift(1)
    df["g_s1"] = gaps_at("s1T", pd.Series(True, index=df.index))
    df["g_s2"] = gaps_at("s2T", pd.Series(True, index=df.index))
    df["gapmin"] = df[["g_start", "g_s1", "g_s2", "g_end"]].min(axis=1, skipna=True)
    return df

def base_flags(df, total_laps):
    neutral = df["status"].apply(lambda s: any(c in s for c in "4567"))
    prev_neutral = neutral.groupby(df["drv"]).shift(1, fill_value=False)
    df["neutral"] = neutral
    # last two laps before a retirement are suspect (car failing)
    last = df.groupby("drv")["lap"].transform("max")
    finished = last >= total_laps - 3
    dying = (~finished) & (df["lap"] >= last - 1)
    df["racing"] = (df["time"].notna() & (df["lap"] > 1) & df["pin"].isna() & df["pout"].isna()
                    & ~neutral & ~prev_neutral & ~df["ff1G"] & ~dying
                    & df["compound"].isin(DRY | {"INTERMEDIATE", "WET"}))
    df["green"] = df["racing"] & (df["status"] == "1")
    return df

def field_model(df, mixed):
    """time ~ driver + lap term + compound + compound:age + traffic dummies. Returns per-lap correction."""
    d = df[df["green"]].copy()
    med = d["time"].median()
    d = d[(d["time"] < med * 1.12) & d["life"].notna() & d["lap"].notna()]
    drivers = sorted(d["drv"].unique())
    comps = [c for c, n in d["compound"].value_counts().items() if n >= 12]
    d = d[d["compound"].isin(comps)]
    ref_comp = d["compound"].value_counts().idxmax()
    # a compound's offset is only identifiable if somebody also ran another compound; otherwise it would be
    # indistinguishable from that driver's own pace (e.g. Monza 2018: Magnussen alone on mediums)
    users = {c: set(d.loc[d["compound"] == c, "drv"]) for c in comps}
    level_ok = {c: c == ref_comp or any(users[c] & users[o] for o in comps if o != c) for c in comps}
    lap0 = d["lap"].mean()
    age_ref = {c: d.loc[d["compound"] == c, "life"].median() for c in comps}
    slope_ok = {c: (d.loc[d["compound"] == c, "life"].max() - d.loc[d["compound"] == c, "life"].min() >= 6) for c in comps}
    laps_levels = sorted(d["lap"].unique())

    def design(x):
        cols, names = [], []
        for dr in drivers:
            cols.append((x["drv"] == dr).astype(float).values); names.append("d:" + dr)
        if mixed:
            for L in laps_levels[1:]:
                cols.append((x["lap"] == L).astype(float).values); names.append("L:%d" % L)
        else:
            cols.append((x["lap"] - lap0).values); names.append("lap")
        for c in comps:
            if c != ref_comp and level_ok[c]:
                cols.append((x["compound"] == c).astype(float).values); names.append("c:" + c)
            if slope_ok[c]:
                cols.append(((x["compound"] == c) * (x["life"] - age_ref[c])).astype(float).values); names.append("a:" + c)
        cols.append((x["gapmin"] < DIRTY_GAP).astype(float).values); names.append("tr1")
        cols.append(((x["gapmin"] >= DIRTY_GAP) & (x["gapmin"] < CLEAN_GAP)).astype(float).values); names.append("tr2")
        return np.column_stack(cols), names

    keep = np.ones(len(d), bool)
    beta = None
    for it in range(4):
        X, names = design(d[keep])
        y = d.loc[keep, "time"].values
        w = np.ones(len(y))
        for _ in range(6):                      # Huber IRLS
            b, *_ = np.linalg.lstsq(X * w[:, None], y * w, rcond=None)
            r = y - X @ b
            s = 1.4826 * np.median(np.abs(r - np.median(r))) + 1e-6
            w = np.sqrt(np.minimum(1.0, 1.345 * s / np.maximum(np.abs(r), 1e-9)))
        beta = dict(zip(names, b))
        Xall, _ = design(d)
        res = d["time"].values - Xall @ b
        s = 1.4826 * np.median(np.abs(res[keep] - np.median(res[keep])))
        new_keep = res < max(1.5, 4 * s)        # only slow outliers (errors, being lapped, fights)
        if (new_keep == keep).all(): break
        keep = new_keep

    def correction(x):
        """Seconds to subtract from a lap to bring it to: mean lap number, reference compound at its reference age."""
        c = np.zeros(len(x))
        if mixed:
            c += x["lap"].map(lambda L: beta.get("L:%d" % L, np.nan if L not in laps_levels else 0.0)).values
        else:
            c += beta["lap"] * (x["lap"] - lap0).values
        for comp in comps:
            m = (x["compound"] == comp).values
            c[m] += beta.get("c:" + comp, 0.0)
            if slope_ok[comp]:
                c[m] += beta["a:" + comp] * (x.loc[m, "life"] - age_ref[comp]).values
        c[~x["compound"].isin(comps).values] = np.nan
        return c

    df["corr"] = df["time"] - correction(df)
    traffic = np.where(df["gapmin"] < DIRTY_GAP, beta["tr1"], np.where(df["gapmin"] < CLEAN_GAP, beta["tr2"], 0.0))
    df["corr_tr"] = df["corr"] - traffic
    drv_eff = df["drv"].map(lambda dr: beta.get("d:" + dr, np.nan))
    df["resid"] = df["corr_tr"] - drv_eff
    s = 1.4826 * np.nanmedian(np.abs(df.loc[df["green"], "resid"] - np.nanmedian(df.loc[df["green"], "resid"])))
    df["outlier"] = df["resid"] > max(1.5, 4 * s)
    info = {"ref": float(med), "fuel": None if mixed else round(float(beta["lap"]), 4),
            "deg": {c: round(float(beta["a:" + c]), 4) for c in comps if slope_ok[c]},
            "comp": {c: round(float(beta.get("c:" + c, 0.0)), 3) for c in comps}, "refComp": ref_comp,
            "tr1": round(float(beta["tr1"]), 3), "tr2": round(float(beta["tr2"]), 3), "mixed": bool(mixed)}
    return df, info

def stat(a, b, ref):
    """A-vs-B gap in % of lap time; positive = A faster. Returns (pct, se, sec, nA, nB)."""
    nA, nB = len(a), len(b)
    if nA == 0 or nB == 0: return None
    sec = float(np.mean(b) - np.mean(a))
    va = np.var(a, ddof=1) if nA > 1 else 0.25
    vb = np.var(b, ddof=1) if nB > 1 else 0.25
    se = math.sqrt(va / nA + vb / nB)
    return [round(sec / ref * 100, 3), round(se / ref * 100, 3), round(sec, 3), nA, nB]

def agg(vals):
    """Combine per-race [pct, se] into a season number. Random-effects style weights so no race dominates."""
    v = [(p, s) for p, s in vals if p is not None]
    if not v: return None
    p = np.array([x[0] for x in v]); s = np.array([x[1] for x in v])
    w = 1.0 / (s ** 2 + 0.15 ** 2)
    m = float((w * p).sum() / w.sum())
    if len(p) > 1:
        se = math.sqrt(float((w * (p - m) ** 2).sum() / ((len(p) - 1) * w.sum())))
        se = max(se, 1.0 / math.sqrt(w.sum()))
    else:
        se = float(s[0])
    return {"m": round(m, 3), "se": round(se, 3), "n": len(p), "med": round(float(np.median(p)), 3),
            "wA": int((p > 0).sum()), "wB": int((p < 0).sum())}

races, laps_out, team_rows = [], {}, collections.defaultdict(dict)
team_pts = collections.Counter()
drv_info, field_rows = {}, collections.defaultdict(dict)
issue_idx = collections.defaultdict(list)
for d, r, a, b, note in ISSUES: issue_idx[(d, r)].append((a, b, note))

for ev, rid, circuit, ttype in ROUNDS:
    df = load_race(ev)
    si = session_info(ev)
    total = int(float(si["total_laps"]))
    for dd in json.load(open(os.path.join(DATA, ev, "Race", "drivers.json")))["drivers"]:
        if dd.get("ln"): drv_info.setdefault(dd["driver"], {"fn": dd.get("fn", ""), "ln": dd["ln"], "tc": dd.get("tc") or "888888"})
    df = add_gaps(df)
    df = base_flags(df, total)
    if df["green"].sum() < 150:                 # e.g. Spa 2021: no real racing laps
        print(rid, "skipped: only", int(df["green"].sum()), "green-flag laps"); continue
    wet_share = float((df["compound"].isin(["INTERMEDIATE", "WET"]) & df["racing"]).sum()) / max(1, df["racing"].sum())
    LEGACY = bool(si.get("legacy"))
    mixed = wet_share > 0.04 or LEGACY      # legacy: no compound data, so every lap gets its own term (fuel, evolution, weather)
    df, info = field_model(df, mixed)
    ref = info["ref"]
    # issue flags
    df["issue"] = False
    for (d, r), spans in issue_idx.items():
        if r != rid: continue
        for a, b, _ in spans:
            df.loc[(df["drv"] == d) & (df["lap"] >= a) & (df["lap"] <= b), "issue"] = True
    slick = df["compound"].isin(DRY)
    ok = df["green"] & ~df["outlier"] & df["corr"].notna() & slick
    df["m_all"] = ok
    df["m_clean"] = ok & (df["gapmin"] >= CLEAN_GAP)
    df["m_cleanfix"] = df["m_clean"] & ~df["issue"]
    df["m_allfix"] = ok & ~df["issue"]
    df["m_raw"] = df["racing"] & (df["resid"].isna() | (df["resid"] < 5))
    info.update({"id": rid, "name": ev.replace(" Grand Prix", ""), "circuit": circuit, "type": ttype, "laps": total,
                 "cleanShare": round(float(df["m_clean"].sum()) / max(1, ok.sum()), 3)})
    # qualifying
    qpath = os.path.join(DATA, ev, "Qualifying", "session_laptimes.json")
    qbest = {}; q = {}
    if os.path.exists(qpath):
        q = json.load(open(qpath))
        qd = pd.DataFrame({"drv": q["drv"], "qs": q["qs"] if "qs" in q else ["best"] * len(q["drv"]), "time": num(q["time"]).values,
                           "del": [str(x) == "True" for x in q["del"]], "comp": q["compound"]})
        qd = qd[qd["time"].notna() & ~qd["del"]]
        info["qWet"] = bool(qd["comp"].isin(["INTERMEDIATE", "WET"]).mean() > 0.3)
        for (dr, seg), g in qd.groupby(["drv", "qs"]): qbest[(dr, seg)] = float(g["time"].min())
    OFF = official(ev)
    if OFF and OFF.get("quali") and "qs" not in q:      # archive has no segment labels: use the official Q1/Q2/Q3 times
        qbest = {(dr, seg): t for dr, segs in OFF["quali"].items() for seg, t in segs.items() if t}
        info["qSource"] = "official"
    info["filled"] = df.attrs.get("filled", 0)
    info["checked"] = bool(OFF)
    if LEGACY: info["legacy"] = True
    races.append(info)

    # per-driver field pace (gap to the fastest car in each category)
    for cat, mk in [("all", "m_all"), ("clean", "m_clean"), ("fix", "m_cleanfix")]:
        means = {dr: (float(g["corr"].mean()), len(g)) for dr, g in df[df[mk]].groupby("drv")}
        elig = [v[0] for v in means.values() if v[1] >= 8]
        if not elig: continue
        best = min(elig)
        for dr, (m, n) in means.items():
            if n >= 5: field_rows[dr].setdefault(rid, {})[cat] = [round((m - best) / ref * 100, 3), n]
    raw_means = {dr: (float(g["time"].mean()), len(g)) for dr, g in df[df["m_raw"]].groupby("drv")}

    # team-mate comparisons
    for team, g in df.groupby("team"):
        drs = sorted(g["drv"].unique())
        if len(drs) != 2: continue
        A, B = drs
        a, b = g[g["drv"] == A], g[g["drv"] == B]
        row = {"A": A, "B": B}
        # actual: same lap numbers, raw times
        pa = a[a["m_raw"]].set_index("lap")["time"]; pb = b[b["m_raw"]].set_index("lap")["time"]
        common = pa.index.intersection(pb.index)
        if len(common) >= 8:
            diff = (pb[common] - pa[common]).values
            row["raw"] = [round(float(diff.mean()) / ref * 100, 3), round(float(diff.std(ddof=1) / math.sqrt(len(diff))) / ref * 100, 3),
                          round(float(diff.mean()), 3), len(common), len(common)]
        for cat, mk, need in [("all", "m_all", 8), ("clean", "m_clean", 5)]:
            xa, xb = a.loc[a[mk], "corr"].values, b.loc[b[mk], "corr"].values
            if len(xa) >= need and len(xb) >= need: row[cat] = stat(xa, xb, ref)
        # clean air with documented issues removed; fall back to traffic-adjusted laps when clean laps run out
        has_issue = bool(a["issue"].any() or b["issue"].any())
        xa, xb = a.loc[a["m_cleanfix"], "corr"].values, b.loc[b["m_cleanfix"], "corr"].values
        if len(xa) >= 5 and len(xb) >= 5:
            row["fix"] = stat(xa, xb, ref) + [0]
        else:
            xa, xb = a.loc[a["m_allfix"], "corr_tr"].values, b.loc[b["m_allfix"], "corr_tr"].values
            if len(xa) >= 8 and len(xb) >= 8: row["fix"] = stat(xa, xb, ref) + [1]     # 1 = estimated
        row["issue"] = [n for d in (A, B) for (_, _, n) in [(0, 0, "%s: %s" % (d, s[2])) for s in issue_idx.get((d, rid), [])]]
        # qualifying: deepest segment both set a time in
        for seg in ("Q3", "Q2", "Q1", "best"):           # "best" = archive has no segment labels for this session
            if (A, seg) in qbest and (B, seg) in qbest:
                ta, tb = qbest[(A, seg)], qbest[(B, seg)]
                pct = (tb - ta) / ((ta + tb) / 2) * 100
                if abs(pct) > 1.5: continue          # one of them had no representative lap in this segment
                row["quali"] = [round(pct, 3), 0.0, round(tb - ta, 3), seg]
                break
        # detail splits on corrected laps (all green laps, issues removed)
        det = {}
        base = lambda x: x[x["m_allfix"]]
        ba, bb = base(a), base(b)
        def split(name, fa, fb, col="corr", need=4):
            xa, xb = ba.loc[fa, col].values, bb.loc[fb, col].values
            if len(xa) >= need and len(xb) >= need: det[name] = stat(xa, xb, ref)[:2] + [len(xa), len(xb)]
        def stint_frac(x):
            n = x.groupby("stint")["lap"].transform("count"); k = x.groupby("stint").cumcount()
            return (k + 0.5) / n
        if len(ba) and len(bb):
            fa, fb = stint_frac(ba), stint_frac(bb)
            split("early", (fa <= 0.5).values, (fb <= 0.5).values, "corr_tr")
            split("late", (fa > 0.5).values, (fb > 0.5).values, "corr_tr")
            split("traffic", (ba["gapmin"] < CLEAN_GAP).values, (bb["gapmin"] < CLEAN_GAP).values)
            split("free", (ba["gapmin"] >= CLEAN_GAP).values, (bb["gapmin"] >= CLEAN_GAP).values)
            half = total / 2
            split("heavy", (ba["lap"] <= half).values, (bb["lap"] <= half).values, "corr_tr")
            split("light", (ba["lap"] > half).values, (bb["lap"] > half).values, "corr_tr")
            for comp in ("SOFT", "MEDIUM", "HARD"):
                split("c_" + comp, (ba["compound"] == comp).values, (bb["compound"] == comp).values, "corr_tr", 5)
        row["det"] = det
        row["n"] = {A: [int(a["m_all"].sum()), int(a["m_clean"].sum())], B: [int(b["m_all"].sum()), int(b["m_clean"].sum())]}
        def fin(x):
            code = x["drv"].iloc[0]
            if OFF and code in OFF.get("race", {}): return OFF["race"][code].get("pos")      # official: DSQs and penalties applied
            return int(x["pos"].dropna().iloc[-1]) if x["lap"].max() >= total - 3 and x["pos"].notna().any() else None
        row["fin"] = [fin(a), fin(b)]
        team_rows[team][rid] = row

    # rough constructors' order: points from race finishing positions only
    for dr, g in df.groupby("drv"):
        if g["lap"].max() >= total - 3 and g["pos"].notna().any():
            p_ = int(g["pos"].dropna().iloc[-1])
            if 1 <= p_ <= 10: team_pts[g["team"].iloc[-1]] += POINTS[p_ - 1]

    # lap-level export
    lr = {}
    for dr, g in df.groupby("drv"):
        g = g[g["time"].notna()]
        flag = (g["m_all"].astype(int) + 2 * g["m_clean"].astype(int) + 4 * g["issue"].astype(int)
                + 8 * (g["outlier"] & g["green"]).astype(int) + 16 * g["neutral"].astype(int)
                + 32 * (g["pin"].notna() | g["pout"].notna()).astype(int))
        lr[dr] = {"l": [int(x) for x in g["lap"]], "t": [round(float(x), 3) for x in g["time"]],
                  "c": [None if pd.isna(x) else round(float(x), 3) for x in g["corr"]],
                  "g": [None if pd.isna(x) else round(float(min(x, 99)), 1) for x in g["gapmin"]],
                  "f": [int(x) for x in flag], "k": [{"HYPERSOFT": "Y", "ULTRASOFT": "U", "SUPERSOFT": "P", "SUPERHARD": "X", "UNKNOWN": "?"}.get(str(x), str(x)[0]) for x in g["compound"]], "s": [int(x) if not pd.isna(x) else 0 for x in g["stint"]]}
    laps_out[rid] = lr
    print(rid, "ref %.2f" % ref, "mixed" if mixed else "dry", "fuel", info["fuel"], "deg", info["deg"], "tr", info["tr1"], info["tr2"], "clean %.0f%%" % (100 * info["cleanShare"]))

# ---- a team renamed mid-season (Force India -> Racing Point 2018, Midland -> Spyker 2006) is one entry
first_race = {}
for team, rows in team_rows.items():
    first_race[team] = min(rows_i for rows_i, (_, rid, *_x) in enumerate(ROUNDS) if rid in rows) if rows else 99
by_line = collections.defaultdict(list)
for team in team_rows: by_line[LINE.get(team, team.lower().replace(" ", "-"))].append(team)
for line_, names_ in by_line.items():
    if len(names_) < 2: continue
    names_.sort(key=lambda n: first_race[n])
    merged = " / ".join(names_); rows = {}
    for n in names_:
        rows.update(team_rows.pop(n)); team_pts[merged] += team_pts.pop(n, 0)
    team_rows[merged] = rows; LINE[merged] = line_
    print("merged", names_, "->", merged)

# ---- season aggregation per team (main pairing = two drivers with most shared races)
order = [r[1] for r in ROUNDS]
rtype = {r[1]: r[3] for r in ROUNDS}
CATS = ["raw", "all", "clean", "fix", "quali"]
teams_out = []
pred_log = collections.defaultdict(list)
for team, rows in team_rows.items():
  pairs = collections.Counter((r["A"], r["B"]) for r in rows.values())
  ranked = pairs.most_common()
  line = LINE.get(team, team.lower().replace(" ", "-"))
  for pi, ((A, B), npair) in enumerate(ranked):
    if pi > 0 and npair < 4: continue          # one-off stand-ins stay in the "others" list
    others = [{"race": rid, "A": r["A"], "B": r["B"]} for rid, r in rows.items() if (r["A"], r["B"]) != (A, B)]
    main = {rid: rows[rid] for rid in order if rid in rows and (rows[rid]["A"], rows[rid]["B"]) == (A, B)}
    slug = line if pi == 0 else "%s-%s-%s" % (line, A.lower(), B.lower())
    out = {"team": team, "line": line, "slug": slug, "main": pi == 0, "A": A, "B": B, "races": main, "others": others,
           "season": {}, "types": {}, "det": {}, "form": {}}
    for cat in CATS:
        vals = [(main[r][cat][0], main[r][cat][1] if cat != "quali" else 0.1) for r in main if cat in main[r]]
        out["season"][cat] = agg(vals)
        out["types"][cat] = {t: agg([(main[r][cat][0], main[r][cat][1] if cat != "quali" else 0.1) for r in main if cat in main[r] and rtype[r] == t]) for t in TYPES}
        # expectation from form: long-term (all previous races) and recent (last three)
        hist, form = [], {}
        for rid in order:
            if rid not in main or cat not in main[rid]: continue
            act = main[rid][cat][0]
            if len(hist) >= 3:
                lt = float(np.mean(hist)); rc = float(np.mean(hist[-3:])); ex = (lt + rc) / 2
                form[rid] = [round(lt, 3), round(rc, 3), round(ex, 3), round(act - ex, 3)]
                pred_log[cat].append((act, lt, rc, ex, main[rid].get("quali", [None])[0]))
            hist.append(act)
        out["form"][cat] = form
    # detail splits pooled over the season
    keys = set(k for r in main.values() for k in r["det"])
    for k in keys:
        out["det"][k] = agg([(r["det"][k][0], r["det"][k][1]) for r in main.values() if k in r["det"]])
    teams_out.append(out)

pred = {}
for cat, rows in pred_log.items():
    a = np.array([[x if x is not None else np.nan for x in r] for r in rows], float)
    mae = lambda col: round(float(np.nanmean(np.abs(a[:, 0] - a[:, col]))), 3)
    sign = lambda col: round(float(np.nanmean(np.sign(a[:, 0]) == np.sign(a[:, col]))), 3)
    pred[cat] = {"n": len(rows), "maeLT": mae(1), "maeRC": mae(2), "maeEX": mae(3), "maeQ": mae(4), "maeZero": round(float(np.mean(np.abs(a[:, 0]))), 3),
                 "signLT": sign(1), "signRC": sign(2), "signQ": sign(4)}

field = {}
for dr, rr in field_rows.items():
    field[dr] = {cat: (lambda v: {"m": round(float(np.mean([x[0] for x in v])), 3), "n": len(v)} if v else None)([rr[r][cat] for r in rr if cat in rr[r]]) for cat in ("all", "clean", "fix")}
    field[dr]["by"] = rr

teams_out.sort(key=lambda t: -team_pts.get(t["team"], 0))
summary = {"year": int(YEAR), "races": races, "teams": teams_out, "drivers": drv_info, "types": TYPES, "pred": pred, "field": field,
           "issues": [{"d": d, "r": r, "from": a, "to": b, "note": n} for d, r, a, b, n in ISSUES], "cleanGap": CLEAN_GAP,
           "damageList": bool(ISSUES), "legacy": any(r.get("legacy") for r in races)}
os.makedirs(OUT, exist_ok=True)
json.dump(summary, open(os.path.join(OUT, "summary.json"), "w"), separators=(",", ":"))
json.dump(laps_out, open(os.path.join(OUT, "laps.json"), "w"), separators=(",", ":"))
print("\nSEASON (positive = first-named driver faster, % of lap time)")
for t in teams_out:
    s = t["season"]
    print("%-16s %s v %s  " % (t["team"][:16], t["A"], t["B"]) + "  ".join("%s %+.3f±%.3f (n%d %d-%d)" % (c, s[c]["m"], s[c]["se"], s[c]["n"], s[c]["wA"], s[c]["wB"]) if s.get(c) else c + " -" for c in CATS))
print(json.dumps(pred, indent=0)[:900])
print("sizes", os.path.getsize(os.path.join(OUT, "summary.json")), os.path.getsize(os.path.join(OUT, "laps.json")))
