"""GOAT ratings from the history back end (history/) and the race-pace data (pace/data/allyears.json).
usage: python3 -I goat.py <history_dir> <allyears.json> <out goat.json>

Results  career achievement with every season scaled to 20 races (a win in a 7-race 1950s season is worth 20/7 wins):
         titles, wins, podiums, poles, points (today's 25-18-15... system applied to every finish), top-3 championship finishes
Talent   one model for every race and every qualifying session since 1950:
             score = driver + driver's form that season + car (constructor + entrant + year)
         race score = finishing position as a normal score (driver-error crashes count as last,
         mechanical failures, collisions and disqualifications are left out); qualifying score = qualifying position,
         same scale. Team-mates in the same car identify the driver part; drivers changing teams chain every era together.
         Ridge priors stop drivers with few races from looking extreme.
Peak     best three consecutive seasons of (driver + that season's form)
Pace     2005+: clean-air race-pace gaps to team-mates (this site's model), chained into one rating by least squares
Depth    an optional modern weighting measured from the data: how spread out driver ratings are in each decade. Shallow
         fields (stars against amateurs and privateers) spread drivers out, so each decade gets
         (spread since 1990 / its own spread), capped at 1, interpolated by year and averaged over a career by starts."""
import json, os, sys, math, collections, unicodedata
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import lsqr
from scipy.stats import norm as _N
# positions on a normal-score scale: P1 vs P2 at the front is a bigger gap than P10 vs P11 in the pack (no ceiling effect
# for drivers in dominant cars, who can only separate by a place or two)
zpos = lambda pos, n: float(_N.ppf(1 - (pos - 0.5) / n))

H, ALLY, OUT = sys.argv[1:4]
idx = json.load(open(os.path.join(H, "index.json"))); DR = json.load(open(os.path.join(H, "drivers.json"))); CO = json.load(open(os.path.join(H, "constructors.json")))
NOSTART = {"DNQ", "DNPQ", "DNS", "EX", "DNP"}
DRIVER_ERR = {"Accident", "Spun off", "Spin", "Accident damage"}
MODERN = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]

race_obs, quali_obs = [], []          # (driver, season, unit, y)
tm = collections.defaultdict(lambda: collections.Counter())   # driver -> counters vs team-mates
tm_pairs = collections.defaultdict(lambda: [0, 0, 0, 0])      # (a,b) sorted -> [race a ahead, race b ahead, quali a ahead, quali b ahead]
res = collections.defaultdict(lambda: collections.defaultdict(float))
seasons = collections.defaultdict(dict)                       # driver -> year -> info
champ_pos = {}; champs = set(); incomplete = {s["year"] for s in idx["seasons"] if s["done"] < s["races"]}
for s in idx["seasons"]:
    y = s["year"]; S = json.load(open(os.path.join(H, "seasons", "%d.json" % y)))
    races = [r for r in S["races"] if r["results"] and "indianapolis" not in r["gp"]]
    R = len(races)
    if not R: continue
    scale = 20.0 / R
    for pos, d, p, ch in S["drivers"]:
        if pos: champ_pos[(d, y)] = pos
        if ch: champs.add((d, y))
    for r in races:
        rows = {}
        for x in r["results"]:
            if x[4] in NOSTART and x[6] is None: continue
            if x[0] not in rows or ((x[3] or 99) < (rows[x[0]][3] or 99)): rows[x[0]] = x     # shared drive: keep his best car
        starters = [x for x in rows.values() if x[4] not in NOSTART]
        N = len(starters)
        qual = [x for x in rows.values() if x[6]]
        NQ = max([x[6] for x in qual] or [0])
        for x in rows.values():
            d, con, ent = x[0], x[1], x[2] or x[1]
            unit = "%d|%s|%s" % (y, con, ent)
            si = seasons[d].setdefault(y, {"teams": [], "starts": 0, "wins": 0, "pod": 0, "poles": 0, "pts": 0.0})
            if con not in si["teams"]: si["teams"].append(con)
            if x[6] and NQ > 1: quali_obs.append((d, y, unit, zpos(min(x[6], NQ), NQ)))
            if x[4] in NOSTART: continue
            si["starts"] += 1
            p = x[3]
            if isinstance(p, int):
                race_obs.append((d, y, unit, zpos(min(p, N), N)))
                if p == 1: si["wins"] += 1
                if p <= 3: si["pod"] += 1
                if p <= 10: si["pts"] += MODERN[p - 1]
            elif x[9] in DRIVER_ERR:
                race_obs.append((d, y, unit, zpos(N, N)))
            if x[11]: si["poles"] += 1
        # team-mate head-to-heads: same constructor and entrant
        by_car = collections.defaultdict(list)
        for x in rows.values(): by_car[(x[1], x[2] or x[1])].append(x)
        for car, xs in by_car.items():
            for i in range(len(xs)):
                for j in range(i + 1, len(xs)):
                    a, b = xs[i], xs[j]; key = tuple(sorted((a[0], b[0]))); A = a if a[0] == key[0] else b; B = b if A is a else a
                    if isinstance(A[3], int) and isinstance(B[3], int) and A[4] not in NOSTART and B[4] not in NOSTART:
                        tm_pairs[key][0 if A[3] < B[3] else 1] += 1
                    if A[6] and B[6]: tm_pairs[key][2 if A[6] < B[6] else 3] += 1
    for d in seasons:
        if y in seasons[d]:
            si = seasons[d][y]; si["R"] = R; si["scale"] = scale; si["pos"] = champ_pos.get((d, y))

# ---------------- talent model
def fit(obs, lam_d=2.6, lam_s=16.0):
    drivers = sorted({o[0] for o in obs}); ds = sorted({(o[0], o[1]) for o in obs}); units = sorted({o[2] for o in obs})
    di = {d: i for i, d in enumerate(drivers)}; dsi = {k: len(drivers) + i for i, k in enumerate(ds)}; ui = {u: len(drivers) + len(ds) + i for i, u in enumerate(units)}
    n = len(obs); P = len(drivers) + len(ds) + len(units)
    rows, cols, vals, yv = [], [], [], []
    for k, (d, y, u, v) in enumerate(obs):
        rows += [k, k, k]; cols += [di[d], dsi[(d, y)], ui[u]]; vals += [1.0, 1.0, 1.0]; yv.append(v)
    ymean = float(np.mean(yv)); yv = [v - ymean for v in yv]
    r = n
    for d in drivers: rows.append(r); cols.append(di[d]); vals.append(math.sqrt(lam_d)); yv.append(0.0); r += 1
    for k in ds: rows.append(r); cols.append(dsi[k]); vals.append(math.sqrt(lam_s)); yv.append(0.0); r += 1
    for u in units: rows.append(r); cols.append(ui[u]); vals.append(0.03); yv.append(0.0); r += 1
    A = coo_matrix((vals, (rows, cols)), shape=(r, P)).tocsr()
    sol = lsqr(A, np.array(yv), atol=1e-10, btol=1e-10, iter_lim=20000)[0]
    th = {d: float(sol[di[d]]) for d in drivers}
    sea = {k: float(sol[di[k[0]]] + sol[dsi[k]]) for k in ds}
    cnt = collections.Counter(o[0] for o in obs)
    return th, sea, cnt

thR, seaR, nR = fit(race_obs)
thQ, seaQ, nQ = fit(quali_obs)
print("fitted: race obs", len(race_obs), "quali obs", len(quali_obs))

# ---------------- pace network (2005+)
ALL = json.load(open(ALLY))
norm = lambda x: unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower().replace("-", " ")
def code_to_id(code):
    n = ALL["names"].get(code, {}); ln, fn, last = norm(n.get("ln", "")).split(". ")[-1], norm(n.get("fn", "")), n.get("last")
    cand = [d for d, D in DR.items() if (norm(D.get("last")) == ln or norm(D.get("last")).startswith(ln + " ")) and str(last) in D.get("seasons", {})]
    if len(cand) > 1: cand = [d for d in cand if norm(DR[d].get("first", "")).split()[0] == fn.split()[0]] or cand
    return cand[0] if cand else None
pid = {c: code_to_id(c) for c in ALL["names"]}
pairs = [(k.split("-")[0], k.split("-")[1], v["all"]["clean"]["m"], v["all"]["clean"]["n"]) for k, v in ALL["pairs"].items() if v["all"].get("clean")]
pc = sorted({c for a, b, _, _ in pairs for c in (a, b)}); pi = {c: i for i, c in enumerate(pc)}
M = np.zeros((len(pairs) + len(pc), len(pc))); yv = np.zeros(len(pairs) + len(pc))
for k, (a, b, m, n) in enumerate(pairs):
    w = math.sqrt(n); M[k, pi[a]] = w; M[k, pi[b]] = -w; yv[k] = w * m
for i in range(len(pc)): M[len(pairs) + i, i] = math.sqrt(4.0)
ps = np.linalg.lstsq(M, yv, rcond=None)[0]
pace_n = collections.Counter()
for a, b, m, n in pairs: pace_n[a] += n; pace_n[b] += n
pace = {}
for c in pc:
    d = pid.get(c)
    if d and pace_n[c] >= 15: pace[d] = {"v": round(float(ps[pi[c]]), 3), "n": pace_n[c], "code": c}
missing = [c for c in pc if not pid.get(c)]
if missing: print("pace codes not matched to a driver:", missing)

# ---------------- field depth by decade (from the fitted ratings of regular drivers)
def mid_year(sea): n = sum(v["starts"] for v in sea.values()); return sum(y * v["starts"] for y, v in sea.items()) / max(n, 1)
dec_vals = collections.defaultdict(list)
for d, sea in seasons.items():
    if d in thR and d in thQ and nR.get(d, 0) >= 20 and sum(v["starts"] for v in sea.values()) >= 40:
        dec_vals[int(mid_year(sea) // 10 * 10)].append(0.5 * thR[d] + 0.5 * thQ[d])
dec_sd = {k: float(np.std(v)) for k, v in dec_vals.items() if len(v) >= 8}
ref = float(np.median([v for k, v in dec_sd.items() if k >= 1990]))
dec_f = {k: (1.0 if k >= 1990 else min(1.0, ref / v)) for k, v in dec_sd.items()}   # 1990 on is the reference era (the 2020s look wide only because careers are unfinished)
xs = sorted(dec_f); mids = [k + 5 for k in xs]
depth_f = lambda y: float(np.interp(y, mids, [dec_f[k] for k in xs]))
print("field depth factors by decade:", {k: round(v, 2) for k, v in dec_f.items()}, "spreads", {k: round(v, 3) for k, v in dec_sd.items()})

# ---------------- per-driver assembly
out = []
for d, D in DR.items():
    sea = seasons.get(d)
    if not sea: continue
    yrs = sorted(sea)
    starts = sum(v["starts"] for v in sea.values())
    if starts == 0: continue
    titles = sum(1 for y in yrs if (d, y) in champs)
    top3 = sum(1 for y in yrs if champ_pos.get((d, y)) in (1, 2, 3) and y not in incomplete)
    eq = {k: round(sum(v[f] * v["scale"] for v in sea.values()), 2) for k, f in (("wins", "wins"), ("podiums", "pod"), ("poles", "poles"), ("points", "pts"), ("starts", "starts"))}
    raw = {k: sum(v[f] for v in sea.values()) for k, f in (("wins", "wins"), ("podiums", "pod"), ("poles", "poles"))}
    era = sum(depth_f(y) * sea[y]["starts"] for y in yrs) / starts
    t = {"race": thR.get(d), "quali": thQ.get(d), "nRace": nR.get(d, 0), "nQuali": nQ.get(d, 0)}
    tal = None
    if t["race"] is not None and t["quali"] is not None: tal = 0.5 * t["race"] + 0.5 * t["quali"]
    elif t["race"] is not None: tal = t["race"]
    # season skill and peak
    ss = {}
    for y in yrs:
        a, b = seaR.get((d, y)), seaQ.get((d, y))
        if sea[y]["starts"] >= 4 and (a is not None or b is not None):
            ss[y] = 0.5 * (a if a is not None else b) + 0.5 * (b if b is not None else a)
    peak, peak_yrs = None, None
    ys = sorted(ss)
    for i in range(len(ys)):
        win = [ys[i]]
        for j in range(i + 1, len(ys)):
            if ys[j] - win[-1] <= 2 and len(win) < 3: win.append(ys[j])
        if len(win) == 3 or (len(ys) < 3 and i == 0):
            v = float(np.mean([ss[k] for k in win]))
            if peak is None or v > peak: peak, peak_yrs = v, [win[0], win[-1]]
    h2h = collections.Counter()
    for (a, b), v in tm_pairs.items():
        if d == a: h2h["rw"] += v[0]; h2h["rl"] += v[1]; h2h["qw"] += v[2]; h2h["ql"] += v[3]
        elif d == b: h2h["rw"] += v[1]; h2h["rl"] += v[0]; h2h["qw"] += v[3]; h2h["ql"] += v[2]
    mates = sorted({b if a == d else a for (a, b) in tm_pairs if d in (a, b)})
    T = D.get("totals", {})
    out.append({"id": d, "name": D["name"], "nat": D.get("nat"), "born": D.get("born"), "died": D.get("died"), "years": [yrs[0], yrs[-1]],
                "starts": starts, "titles": titles, "wins": raw["wins"], "podiums": raw["podiums"], "poles": raw["poles"],
                "fl": T.get("fastestLaps"), "points": T.get("points") or T.get("championshipPoints"), "top3": top3,
                "eq": eq, "era": round(era, 3), "talent": None if tal is None else round(tal, 4),
                "tRace": None if t["race"] is None else round(t["race"], 4), "tQuali": None if t["quali"] is None else round(t["quali"], 4),
                "nRace": t["nRace"], "nQuali": t["nQuali"],
                "peak": None if peak is None else round(peak, 4), "peakYears": peak_yrs,
                "h2h": dict(h2h), "mates": len(mates),
                "pace": pace.get(d),
                "seasons": [[y, sea[y]["teams"], sea[y]["starts"], sea[y]["wins"], sea[y]["pod"], sea[y]["poles"], sea[y].get("pos"), None if y not in ss else round(ss[y], 4), sea[y]["R"]] for y in yrs]})

# ---------------- scores (0-100) on the ranked pool
pool = [x for x in out if x["starts"] >= 40 or x["titles"] >= 1]
def scale(vals):
    v = [x for x in vals if x is not None]
    lo, hi = min(v), max(v)
    return lambda x: None if x is None else round(100 * (x - lo) / (hi - lo), 2)
W = {"titles": 0.30, "wins": 0.22, "podiums": 0.12, "poles": 0.10, "points": 0.16, "top3": 0.10}
mx = {"titles": max(x["titles"] for x in pool), "top3": max(x["top3"] for x in pool), **{k: max(x["eq"][k] for x in pool) for k in ("wins", "podiums", "poles", "points")}}
for x in pool:
    comp = {"titles": x["titles"] / mx["titles"], "top3": x["top3"] / mx["top3"], **{k: x["eq"][k] / mx[k] for k in ("wins", "podiums", "poles", "points")}}
    x["sResults"] = round(100 * sum(W[k] * comp[k] for k in W), 2)
tal_pool = [x for x in pool if x["talent"] is not None and x["nRace"] >= 20 and x["nQuali"] >= 20]
st, sp = scale([x["talent"] for x in tal_pool]), scale([x["peak"] for x in tal_pool])
for x in pool:
    ok = x in tal_pool
    x["sTalent"] = st(x["talent"]) if ok else None
    x["sPeak"] = sp(x["peak"]) if ok and x["peak"] is not None else None
    parts = [(0.40, x["sResults"]), (0.35, x["sTalent"]), (0.25, x["sPeak"])]
    x["sOverall"] = round(sum(w * v for w, v in parts if v is not None) / sum(w for w, v in parts if v is not None), 2) if ok else None
pace_pool = [x for x in pool if x["pace"]]
spc = scale([x["pace"]["v"] for x in pace_pool]) if pace_pool else (lambda v: None)
for x in pool: x["sPace"] = spc(x["pace"]["v"]) if x["pace"] else None
for x in out: x["ranked"] = x in pool
# modern weighting (field depth): ratings scaled by the depth factor, results score scaled the same way
twp = [x for x in tal_pool]
stw = scale([x["talent"] * x["era"] for x in twp]); spw = scale([x["peak"] * x["era"] for x in twp if x["peak"] is not None])
for x in pool:
    ok = x in tal_pool
    x["wResults"] = round(x["sResults"] * x["era"], 2)
    x["wTalent"] = stw(x["talent"] * x["era"]) if ok else None
    x["wPeak"] = spw(x["peak"] * x["era"]) if ok and x["peak"] is not None else None
    parts = [(0.40, x["wResults"]), (0.35, x["wTalent"]), (0.25, x["wPeak"])]
    x["wOverall"] = round(sum(w * v for w, v in parts if v is not None) / sum(w for w, v in parts if v is not None), 2) if ok else None

meta = {"weights": {"results": W, "overall": {"results": 0.40, "talent": 0.35, "peak": 0.25}},
        "depth": {"factor": {str(k): round(v, 3) for k, v in sorted(dec_f.items())}, "spread": {str(k): round(v, 3) for k, v in sorted(dec_sd.items())}, "n": {str(k): len(v) for k, v in sorted(dec_vals.items())}, "reference": round(ref, 3)},
        "pool": "40+ starts or a world title; talent and peak need 20+ races and 20+ qualifying sessions in the model",
        "season": idx["seasons"][-1], "built": __import__("datetime").date.today().isoformat(),
        "constructors": {c: CO[c]["name"] for c in {t for x in out if x["ranked"] for s in x["seasons"] for t in s[1]} if c in CO},
        "teammates": {"%s|%s" % k: v for k, v in tm_pairs.items() if sum(v) >= 5 and all(DR.get(z) for z in k)}}
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
json.dump({"meta": meta, "drivers": [x for x in out if x["ranked"]]}, open(OUT, "w"), separators=(",", ":"), ensure_ascii=False, allow_nan=False)
top = lambda k, n=15: [(x["name"], x[k]) for x in sorted((x for x in pool if x.get(k) is not None), key=lambda x: -x[k])[:n]]
for k in ("wOverall", "sOverall", "wTalent", "sTalent", "wPeak", "wResults", "sPace"): print(k, top(k, 12))
print("pool", len(pool), "talent pool", len(tal_pool), "pace", len(pace_pool), "size", os.path.getsize(OUT))
