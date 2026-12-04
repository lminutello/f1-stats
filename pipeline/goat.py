"""GOAT ratings from the history back end (history/), the race-pace data (pace/data/) and expert sources (experts.json).
usage: python3 -I goat.py <history_dir> <pace_data_dir> <out goat.json>

Results  career achievement with every season scaled to 20 races: titles, wins, podiums, poles, points (today's
         25-18-15... applied to every finish), top-3 championship finishes
Talent   65% model + 35% expert consensus.
         Model, three measures, each with an age and experience curve fitted from the data (so a driver is rated at his
         prime, not dragged down by rookie or late-career seasons):
           one-lap   qualifying time gaps (% of lap time) between team-mates in the same car, every session since 1950,
                     chained into one rating by least squares
           race      finishing positions (normal scores) = driver + season form + car; driver-error crashes count as
                     last, mechanical failures / collisions / disqualifications are left out
           pace      2005 on: this site's clean-air race-pace gaps between team-mates, race by race, chained the same way
         Experts: all-time lists (drivers' poll, magazines, broadcasters), season polls (team principals 2008+, the
         drivers' own vote 2018+) and published models (Bell et al., F1/AWS). A source only counts for a driver whose
         career it could judge: 60% of his starts before it was published.
Peak     best three consecutive seasons of the model's race + one-lap rating (actual level, no age adjustment)
Depth    optional modern weighting from a direct measurement: the typical qualifying gap between team-mates each year"""
import json, os, sys, math, glob, collections, unicodedata, datetime
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import lsqr
from scipy.stats import norm as _N

H, PACE, OUT = sys.argv[1:4]
PACE_DIR = os.path.dirname(PACE) if PACE.endswith(".json") else PACE
HERE = os.path.dirname(os.path.abspath(__file__))
idx = json.load(open(os.path.join(H, "index.json"))); DR = json.load(open(os.path.join(H, "drivers.json"))); CO = json.load(open(os.path.join(H, "constructors.json")))
EX = json.load(open(os.path.join(HERE, "experts.json")))
NOSTART = {"DNQ", "DNPQ", "DNS", "EX", "DNP"}
DRIVER_ERR = {"Accident", "Spun off", "Spin", "Accident damage"}
MODERN = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]
zpos = lambda pos, n: float(_N.ppf(1 - (pos - 0.5) / n))     # P1 v P2 at the front is a bigger step than P10 v P11

# ---------------- pass 1: every season
race_obs, quali_obs = [], []          # (driver, year, car unit, z) / (a, b, year, gap %, weight)
tm_pairs = collections.defaultdict(lambda: [0, 0, 0, 0])      # (a,b) sorted -> [race a ahead, race b ahead, quali a ahead, quali b ahead]
seasons = collections.defaultdict(dict)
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
        for x in rows.values():
            d, con, ent = x[0], x[1], x[2] or x[1]
            unit = "%d|%s|%s" % (y, con, ent)
            si = seasons[d].setdefault(y, {"teams": [], "starts": 0, "wins": 0, "pod": 0, "poles": 0, "pts": 0.0})
            if con not in si["teams"]: si["teams"].append(con)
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
        # team-mates: same constructor and entrant
        by_car = collections.defaultdict(list)
        for x in rows.values(): by_car[(x[1], x[2] or x[1])].append(x)
        for car, xs in by_car.items():
            for i in range(len(xs)):
                for j in range(i + 1, len(xs)):
                    a, b = xs[i], xs[j]; key = tuple(sorted((a[0], b[0]))); A = a if a[0] == key[0] else b; B = b if A is a else a
                    if isinstance(A[3], int) and isinstance(B[3], int) and A[4] not in NOSTART and B[4] not in NOSTART:
                        tm_pairs[key][0 if A[3] < B[3] else 1] += 1
                    if A[6] and B[6]: tm_pairs[key][2 if A[6] < B[6] else 3] += 1
        # qualifying time gaps between team-mates: deepest segment both set a time in
        car_of = {}
        for x in r["results"]: car_of.setdefault(x[0], (x[1], x[2] or x[1]))
        qt = {q[0]: {"q3": q[6], "q2": q[5], "q1": q[4], "t": q[3]} for q in r["quali"]}
        cars = collections.defaultdict(list)
        for d in qt:
            if d in car_of: cars[car_of[d]].append(d)
        for ds_ in cars.values():
            ds_ = sorted(ds_)
            for i in range(len(ds_)):
                for j in range(i + 1, len(ds_)):
                    a, b = ds_[i], ds_[j]
                    for k in ("q3", "q2", "q1", "t"):
                        ta, tb = qt[a][k], qt[b][k]
                        if ta and tb:
                            g = (tb - ta) / ((ta + tb) / 2) * 100          # positive = a quicker
                            if abs(g) <= 5: quali_obs.append((a, b, y, g, 1.0))
                            break
    for d in seasons:
        if y in seasons[d]:
            si = seasons[d][y]; si["R"] = R; si["scale"] = scale; si["pos"] = champ_pos.get((d, y))

# ---------------- age and experience
born = {d: int(D["born"][:4]) for d, D in DR.items() if D.get("born")}
def feats(d, y):
    a = y - born[d] if d in born else 29
    e = sum(1 for yy, v in seasons.get(d, {}).items() if yy < y and v["starts"] >= 5)
    m = y >= 1990          # rookies arrive far better prepared in the modern era, so they get their own terms
    return [max(0, 25 - a), max(0, a - 32), max(0, a - 36), float(e == 0 and not m), float(e == 1 and not m), float(e == 0 and m), float(e == 1 and m)]
FN = ["per year under 25", "per year over 32", "extra per year over 36", "first season (before 1990)", "second season (before 1990)", "first season (1990 on)", "second season (1990 on)"]
NF = len(FN)
def best_point(beta, ds, counts):
    """Each driver is rated at the best point on the age curve he actually raced at (seasons with 5+ observations),
    not at a prime he never showed: no credit for hypothetical years."""
    out = {}
    for (d, y) in ds:
        if counts[(d, y)] < 5: continue
        v = float(np.dot(beta, F(d, y)))
        if d not in out or v > out[d]: out[d] = v
    for (d, y) in ds:
        if d not in out: out[d] = max(float(np.dot(beta, F(d, yy))) for (dd, yy) in ds if dd == d)
    return out
_fc = {}
def F(d, y):
    k = (d, y)
    if k not in _fc: _fc[k] = feats(d, y)
    return _fc[k]

def solve(rows, cols, vals, yv, n_rows, n_cols):
    A = coo_matrix((vals, (rows, cols)), shape=(n_rows, n_cols)).tocsr()
    return lsqr(A, np.array(yv), atol=1e-10, btol=1e-10, iter_lim=30000)[0]

def fit_pos(obs, lam_d=2.6, lam_s=16.0):
    """z = driver + driver-season + car unit + age terms"""
    drivers = sorted({o[0] for o in obs}); ds = sorted({(o[0], o[1]) for o in obs}); units = sorted({o[2] for o in obs})
    di = {d: i for i, d in enumerate(drivers)}; dsi = {k: len(drivers) + i for i, k in enumerate(ds)}; ui = {u: len(drivers) + len(ds) + i for i, u in enumerate(units)}
    P = len(drivers) + len(ds) + len(units)
    rows, cols, vals, yv = [], [], [], []
    for k, (d, y, u, v) in enumerate(obs):
        rows += [k, k, k]; cols += [di[d], dsi[(d, y)], ui[u]]; vals += [1.0, 1.0, 1.0]; yv.append(v)
        for j, f in enumerate(F(d, y)):
            if f: rows.append(k); cols.append(P + j); vals.append(f)
    ym = float(np.mean(yv)); yv = [v - ym for v in yv]; r = len(obs)
    for d in drivers: rows.append(r); cols.append(di[d]); vals.append(math.sqrt(lam_d)); yv.append(0.0); r += 1
    for k in ds: rows.append(r); cols.append(dsi[k]); vals.append(math.sqrt(lam_s)); yv.append(0.0); r += 1
    for u in units: rows.append(r); cols.append(ui[u]); vals.append(0.03); yv.append(0.0); r += 1
    sol = solve(rows, cols, vals, yv, r, P + NF); beta = sol[P:P + NF]
    bp = best_point(beta, ds, collections.Counter((o[0], o[1]) for o in obs))
    th = {d: float(sol[di[d]]) + bp[d] for d in drivers}
    sea = {k: float(sol[di[k[0]]] + sol[dsi[k]] + float(np.dot(beta, F(*k)))) for k in ds}
    return th, sea, collections.Counter(o[0] for o in obs), beta

def fit_pair(obs, lam_d, lam_s, clip):
    """gap(a over b) = (driver_a + season_a + age_a) - (driver_b + season_b + age_b)"""
    drivers = sorted({o[0] for o in obs} | {o[1] for o in obs}); ds = sorted({(o[0], o[2]) for o in obs} | {(o[1], o[2]) for o in obs})
    di = {d: i for i, d in enumerate(drivers)}; dsi = {k: len(drivers) + i for i, k in enumerate(ds)}
    P = len(drivers) + len(ds)
    rows, cols, vals, yv = [], [], [], []
    for k, (a, b, y, g, w) in enumerate(obs):
        sw = math.sqrt(w)
        rows += [k] * 4; cols += [di[a], di[b], dsi[(a, y)], dsi[(b, y)]]; vals += [sw, -sw, sw, -sw]; yv.append(sw * max(-clip, min(clip, g)))
        fa, fb = F(a, y), F(b, y)
        for j in range(NF):
            if fa[j] != fb[j]: rows.append(k); cols.append(P + j); vals.append(sw * (fa[j] - fb[j]))
    r = len(obs)
    for d in drivers: rows.append(r); cols.append(di[d]); vals.append(math.sqrt(lam_d)); yv.append(0.0); r += 1
    for k in ds: rows.append(r); cols.append(dsi[k]); vals.append(math.sqrt(lam_s)); yv.append(0.0); r += 1
    sol = solve(rows, cols, vals, yv, r, P + NF); beta = sol[P:P + NF]
    cy = collections.Counter()
    for a, b, y, *_ in obs: cy[(a, y)] += 1; cy[(b, y)] += 1
    bp = best_point(beta, ds, cy)
    th = {d: float(sol[di[d]]) + bp[d] for d in drivers}
    sea = {k: float(sol[di[k[0]]] + sol[dsi[k]] + float(np.dot(beta, F(*k)))) for k in ds}
    cnt = collections.Counter()
    for a, b, *_ in obs: cnt[a] += 1; cnt[b] += 1
    return th, sea, cnt, beta

# ---------------- clean-air pace, race by race (2005 on)
norm = lambda x: unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower().replace("-", " ")
def code_to_id(info, year):
    ln = norm(info.get("ln", "")).split(". ")[-1]; fn = norm(info.get("fn", ""))
    cand = [d for d, D in DR.items() if (norm(D.get("last")) == ln or norm(D.get("last")).startswith(ln + " ")) and str(year) in D.get("seasons", {})]
    if len(cand) > 1 and fn: cand = [d for d in cand if norm(DR[d].get("first", "")).split()[0] == fn.split()[0]] or cand
    return cand[0] if len(cand) == 1 else None
pace_obs, unmatched = [], set()
for f in sorted(glob.glob(os.path.join(PACE_DIR, "*", "summary.json"))):
    S = json.load(open(f)); y = S["year"]; ids = {c: code_to_id(v, y) for c, v in S["drivers"].items()}
    for t in S["teams"]:
        for rid, r in t["races"].items():
            v = r.get("clean")
            if not v: continue
            a, b = ids.get(r["A"]), ids.get(r["B"])
            if not a or not b: unmatched.add((y, r["A"] if not a else r["B"])); continue
            pace_obs.append((a, b, y, v[0], 1.0 / (v[1] ** 2 + 0.15 ** 2)))
if unmatched: print("pace codes not matched to a driver:", sorted(unmatched))
mw = float(np.mean([o[4] for o in pace_obs])); pace_obs = [(a, b, y, g, w / mw) for a, b, y, g, w in pace_obs]

# qualifying gaps in modern-equivalent % of lap time: team-mates were 1-2% apart in the 1950s and 0.3% now, so each gap
# is scaled by (typical team-mate gap 2015 on) / (typical team-mate gap within three years of that season)
by_y = collections.defaultdict(list)
for a, b, y, g, w in quali_obs: by_y[y].append(abs(g))
typ = {y: float(np.median([v for yy in range(y - 3, y + 4) for v in by_y.get(yy, [])])) for y in by_y}
q_ref = float(np.median([v for y, vs in by_y.items() if y >= 2015 for v in vs]))
quali_obs = [(a, b, y, g * q_ref / typ[y], w) for a, b, y, g, w in quali_obs]
print("typical team-mate qualifying gap (%):", {y: round(typ[y], 2) for y in sorted(typ) if y % 10 == 5}, "reference", round(q_ref, 3))

thR, seaR, nR, bR = fit_pos(race_obs)
thQ, seaQ, nQ, bQ = fit_pair(quali_obs, 2.5, 14.0, 1.5)
thP, seaP, nP, bP = fit_pair(pace_obs, 2.0, 12.0, 1.5)
print("fitted: race obs", len(race_obs), "quali gaps", len(quali_obs), "pace gaps", len(pace_obs))
for nm, b in (("race (z)", bR), ("one-lap (%)", bQ), ("pace (%)", bP)): print("  age curve,", nm, [round(float(v), 3) for v in b])

# ---------------- per-driver assembly
out = []
for d, D in DR.items():
    sea = seasons.get(d)
    if not sea: continue
    yrs = sorted(sea); starts = sum(v["starts"] for v in sea.values())
    if starts == 0: continue
    titles = sum(1 for y in yrs if (d, y) in champs)
    top3 = sum(1 for y in yrs if champ_pos.get((d, y)) in (1, 2, 3) and y not in incomplete)
    eq = {k: round(sum(v[f] * v["scale"] for v in sea.values()), 2) for k, f in (("wins", "wins"), ("podiums", "pod"), ("poles", "poles"), ("points", "pts"), ("starts", "starts"))}
    raw = {k: sum(v[f] for v in sea.values()) for k, f in (("wins", "wins"), ("podiums", "pod"), ("poles", "poles"))}
    h2h = collections.Counter()
    for (a, b), v in tm_pairs.items():
        if d == a: h2h["rw"] += v[0]; h2h["rl"] += v[1]; h2h["qw"] += v[2]; h2h["ql"] += v[3]
        elif d == b: h2h["rw"] += v[1]; h2h["rl"] += v[0]; h2h["qw"] += v[3]; h2h["ql"] += v[2]
    T = D.get("totals", {})
    out.append({"id": d, "name": D["name"], "nat": D.get("nat"), "born": D.get("born"), "died": D.get("died"), "years": [yrs[0], yrs[-1]],
                "starts": starts, "titles": titles, "wins": raw["wins"], "podiums": raw["podiums"], "poles": raw["poles"],
                "fl": T.get("fastestLaps"), "points": T.get("points") or T.get("championshipPoints"), "top3": top3, "eq": eq,
                "nRace": nR.get(d, 0), "nQuali": nQ.get(d, 0), "h2h": dict(h2h), "mates": len({b if a == d else a for (a, b) in tm_pairs if d in (a, b)})})
byid = {x["id"]: x for x in out}
pool = [x for x in out if x["starts"] >= 40 or x["titles"] >= 1]
tal_pool = [x for x in pool if x["id"] in thR and x["id"] in thQ and x["nRace"] >= 20 and x["nQuali"] >= 20]
sdR = float(np.std([thR[x["id"]] for x in tal_pool])); sdQ = float(np.std([thQ[x["id"]] for x in tal_pool]))
pace_ids = [x["id"] for x in pool if nP.get(x["id"], 0) >= 15]
sdP = float(np.std([thP[d] for d in pace_ids]))
for x in tal_pool:
    d = x["id"]; x["zR"] = thR[d] / sdR; x["zQ"] = thQ[d] / sdQ; x["m2"] = 0.5 * x["zR"] + 0.5 * x["zQ"]
    if d in pace_ids: x["zP"] = thP[d] / sdP; x["m3"] = 0.35 * x["zQ"] + 0.35 * x["zR"] + 0.30 * x["zP"]
# adding pace as a third measure averages out noise and would shrink modern drivers toward the middle: keep their spread
pp = [x for x in tal_pool if "m3" in x]
k3 = float(np.std([x["m2"] for x in pp]) / np.std([x["m3"] for x in pp])); m2m = float(np.mean([x["m2"] for x in pp])); m3m = float(np.mean([x["m3"] for x in pp]))
for x in tal_pool: x["model"] = m2m + k3 * (x["m3"] - m3m) if "m3" in x else x["m2"]
# season level (actual, age included) and peak
for x in out:
    d = x["id"]; sea = seasons[d]; ss = {}
    for y in sea:
        a, b = seaR.get((d, y)), seaQ.get((d, y))
        if sea[y]["starts"] >= 4 and (a is not None or b is not None):
            a = a if a is not None else b * sdR / sdQ; b = b if b is not None else a * sdQ / sdR
            ss[y] = 0.5 * a / sdR + 0.5 * b / sdQ
    peak, pk = None, None; ys = sorted(ss)
    for i in range(len(ys)):
        win = [ys[i]]
        for j in range(i + 1, len(ys)):
            if ys[j] - win[-1] <= 2 and len(win) < 3: win.append(ys[j])
        if len(win) == 3 or (len(ys) < 3 and i == 0):
            v = float(np.mean([ss[k] for k in win]))
            if peak is None or v > peak: peak, pk = v, [win[0], win[-1]]
    x["peak"], x["peakYears"] = peak, pk
    x["seasons"] = [[y, sea[y]["teams"], sea[y]["starts"], sea[y]["wins"], sea[y]["pod"], sea[y]["poles"], sea[y].get("pos"), None if y not in ss else round(ss[y], 4), sea[y]["R"]] for y in sorted(sea)]

# ---------------- field depth, measured: how far apart team-mates in the same car qualified.
# 1.6% in the mid-1950s, 0.7% in the mid-1990s, 0.35% now. Not all of that is driver depth (cars within a team were less
# equal, sessions less controlled), so the weighting takes the cube root of the ratio: a judgement call, and a toggle.
DEPTH_EXP = 1.0 / 3.0
depth_y = {y: min(1.0, (q_ref / typ[y]) ** DEPTH_EXP) for y in typ}
depth_f = lambda y: depth_y.get(y, 1.0)
dec_f = {dec: float(np.mean([v for y, v in depth_y.items() if y // 10 * 10 == dec])) for dec in sorted({y // 10 * 10 for y in depth_y})}
print("field depth factors by decade:", {k: round(v, 2) for k, v in dec_f.items()})
for x in out: x["era"] = round(sum(depth_f(y) * v["starts"] for y, v in seasons[x["id"]].items()) / x["starts"], 3)

# ---------------- expert consensus
pts = lambda r: 100.0 / (1 + (r - 1) / 6.0)          # 1st 100, 2nd 86, 5th 60, 10th 40, 20th 24, 40th 13
SEASON_CAL = 0.6                                      # five seasons voted the best on the grid scores like 5th on an all-time list
def st_between(d, a, b): return sum(v["starts"] for y, v in seasons[d].items() if a <= y <= b)
poll_years = sorted({int(y) for p in EX["season"].values() for y in p["years"]})
for x in pool:
    d = x["id"]; tot = x["starts"]; notes = []
    # all-time lists
    num = den = 0.0
    for L in EX["alltime"]:
        if st_between(d, 0, L["year"]) / tot < 0.6: continue
        rk = next((r for r, n in L["ranks"] if n == d), None)
        num += L["weight"] * (pts(rk) if rk else 0.0); den += L["weight"]
        if rk: notes.append("%s #%d" % (L["short"], rk))
    A = num / den if den else None; WA = den
    # published models
    cs = []
    for M in EX["models"]:
        a, b = M["window"]; n_in = st_between(d, a, b)
        if n_in < 40 or n_in / tot < 0.5 or st_between(d, 0, b) / tot < 0.6: continue
        rk = next((r for r, n in M["ranks"] if n == d), None)
        cs.append(pts(rk) if rk else 0.0)
        if rk: notes.append("%s #%d" % (M["short"], rk))
    C = float(np.mean(cs)) if cs else None
    # season polls
    B = None; firsts = collections.Counter()
    if st_between(d, poll_years[0], poll_years[-1]) / tot >= 0.5:
        ys = []
        for y in poll_years:
            sc = []
            for pid, p in EX["season"].items():
                rk_list = p["years"].get(str(y))
                if rk_list is None: continue
                rk = next((r for r, n in rk_list if n == d), None)
                if rk is not None:
                    sc.append((11 - rk) * 10.0)
                    if rk == 1: firsts[p["short"]] += 1
                elif str(y) not in p.get("partial", {}) and seasons[d].get(y, {}).get("starts", 0) >= 8: sc.append(0.0)
            if sc: ys.append(float(np.mean(sc)))
        if len(ys) >= 3:
            best = sorted(ys, reverse=True)[:5]; B = SEASON_CAL * sum(best) / max(len(best), 3)
    for k, v in firsts.items(): notes.append("%s #1 ×%d" % (k, v))
    parts = [(0.45 * min(1.0, WA / 4.0), A), (0.30, B), (0.25 * min(1.0, len(cs) / 2.0), C)]
    wsum = sum(w for w, v in parts if v is not None and w > 0)
    x["ex"] = {"A": None if A is None else round(A, 1), "B": None if B is None else round(B, 1), "C": None if C is None else round(C, 1),
               "E": round(sum(w * v for w, v in parts if v is not None) / wsum, 1) if wsum else None, "notes": notes}

# ---------------- scores (0-100)
def scale(vals):
    v = [x for x in vals if x is not None]; lo, hi = min(v), max(v)
    return lambda x: None if x is None else round(100 * (x - lo) / (hi - lo), 2)
W = {"titles": 0.30, "wins": 0.22, "podiums": 0.12, "poles": 0.10, "points": 0.16, "top3": 0.10}
MIX = {"model": 0.65, "experts": 0.35}
mx = {"titles": max(x["titles"] for x in pool), "top3": max(x["top3"] for x in pool), **{k: max(x["eq"][k] for x in pool) for k in ("wins", "podiums", "poles", "points")}}
for x in pool:
    comp = {"titles": x["titles"] / mx["titles"], "top3": x["top3"] / mx["top3"], **{k: x["eq"][k] / mx[k] for k in ("wins", "podiums", "poles", "points")}}
    x["sResults"] = round(100 * sum(W[k] * comp[k] for k in W), 2); x["wResults"] = round(x["sResults"] * x["era"], 2)
intp = set(id(x) for x in tal_pool)
# drivers too new for any expert source: stand-in = what experts typically give a driver with that model score
_sm = scale([x["model"] for x in tal_pool])
_have = [(_sm(x["model"]), x["ex"]["E"]) for x in tal_pool if x["ex"]["E"] is not None]
_b, _a = np.polyfit([m for m, e in _have], [e for m, e in _have], 1)
for x in tal_pool:
    if x["ex"]["E"] is None: x["ex"]["E"] = round(max(0.0, float(_a + _b * _sm(x["model"]))), 1); x["ex"]["est"] = True
print("experts stand-in for new drivers: E = %.1f + %.2f x model score; applied to" % (_a, _b), [x["name"] for x in tal_pool if x["ex"].get("est")])
for pre, f in (("s", lambda x: 1.0), ("w", lambda x: x["era"])):
    sm = scale([x["model"] * f(x) for x in tal_pool]); sp = scale([x["peak"] * f(x) for x in tal_pool if x["peak"] is not None])
    sq = scale([x["zQ"] * f(x) for x in tal_pool]); sr = scale([x["zR"] * f(x) for x in tal_pool])
    for x in pool:
        ok = id(x) in intp
        x[pre + "Model"] = sm(x["model"] * f(x)) if ok else None
        x[pre + "Speed"] = sq(x["zQ"] * f(x)) if ok else None
        x[pre + "Race"] = sr(x["zR"] * f(x)) if ok else None
        x[pre + "Peak"] = sp(x["peak"] * f(x)) if ok and x["peak"] is not None else None
        E = x["ex"]["E"]
        x[pre + "Talent"] = None if not ok else round(x[pre + "Model"] if E is None else MIX["model"] * x[pre + "Model"] + MIX["experts"] * E, 2)
        parts = [(0.40, x[pre + "Results"]), (0.35, x[pre + "Talent"]), (0.25, x[pre + "Peak"])]
        x[pre + "Overall"] = round(sum(w * v for w, v in parts if v is not None) / sum(w for w, v in parts if v is not None), 2) if ok else None
spc = scale([thP[d] for d in pace_ids])
for x in pool:
    d = x["id"]
    x["sPace"] = spc(thP[d]) if d in pace_ids else None
    x["pace"] = {"v": round(thP[d], 3), "n": nP[d]} if d in pace_ids else None
    x["sExperts"] = None if x["ex"].get("est") else x["ex"]["E"]
    x["qGap"] = round(thQ[d], 3) if d in thQ else None
    for k in ("zR", "zQ", "zP", "m2", "m3", "model", "peak"):
        if k in x and x[k] is not None: x[k] = round(x[k], 4)

src = lambda s: {"name": s["name"], "short": s["short"], "kind": s.get("kind", ""), "year": s.get("year"), "url": s.get("url") or (s.get("urls") or [None])[0]}
meta = {"weights": {"results": W, "overall": {"results": 0.40, "talent": 0.35, "peak": 0.25}, "talent": MIX},
        "quali": {"reference": round(q_ref, 3), "typical": {str(y): round(typ[y], 3) for y in sorted(typ) if y % 5 == 0}},
        "depth": {"factor": {str(k): round(v, 3) for k, v in sorted(dec_f.items())}, "byYear": {str(y): round(v, 3) for y, v in sorted(depth_y.items())}, "exp": round(DEPTH_EXP, 3)},
        "age": {"labels": FN, "race": [round(float(v), 3) for v in bR], "onelap": [round(float(v), 3) for v in bQ], "pace": [round(float(v), 3) for v in bP]},
        "experts": {"alltime": [src(s) for s in EX["alltime"]], "models": [src(s) for s in EX["models"]], "season": [src(s) for s in EX["season"].values()], "seasonCal": SEASON_CAL},
        "pool": "40+ starts or a world title; talent and peak need 20+ races and 20+ qualifying comparisons",
        "season": idx["seasons"][-1], "built": datetime.date.today().isoformat(),
        "constructors": {c: CO[c]["name"] for c in {t for x in pool for s in x["seasons"] for t in s[1]} if c in CO},
        "teammates": {"%s|%s" % k: v for k, v in tm_pairs.items() if sum(v) >= 5 and k[0] in byid and k[1] in byid}}
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
json.dump({"meta": meta, "drivers": pool}, open(OUT, "w"), separators=(",", ":"), ensure_ascii=False, allow_nan=False)
top = lambda k, n=14: [(x["name"].split()[-1], x[k]) for x in sorted((x for x in pool if x.get(k) is not None), key=lambda x: -x[k])[:n]]
for k in ("wOverall", "wTalent", "sTalent", "sModel", "wModel", "sExperts", "sSpeed", "sRace", "sPace", "wPeak"): print(k, top(k))
print("pool", len(pool), "talent pool", len(tal_pool), "pace", len(pace_ids), "size", os.path.getsize(OUT))
