"""All-seasons team-mate gaps: every race two drivers shared a car, across every season processed.
usage: python3 -I combine.py <out.json> <summary_year1.json> [<summary_year2.json> ...]
Output pairs are keyed alphabetically ("HAM-LEC"); positive = the alphabetically first driver quicker."""
import json, sys, math, collections
import numpy as np
out, files = sys.argv[1], sys.argv[2:]
CATS = ["raw", "all", "clean", "fix", "quali"]
def agg(vals):
    if not vals: return None
    p = np.array([v[0] for v in vals]); s = np.array([v[1] for v in vals])
    w = 1.0 / (s ** 2 + 0.15 ** 2); m = float((w * p).sum() / w.sum())
    se = max(math.sqrt(float((w * (p - m) ** 2).sum() / ((len(p) - 1) * w.sum()))), 1 / math.sqrt(w.sum())) if len(p) > 1 else float(s[0])
    return {"m": round(m, 3), "se": round(se, 3), "n": len(p), "med": round(float(np.median(p)), 3), "wA": int((p > 0).sum()), "wB": int((p < 0).sum())}
rows = collections.defaultdict(lambda: collections.defaultdict(list))   # key -> cat -> [(pct, se)]
drows = collections.defaultdict(lambda: collections.defaultdict(list))  # driver -> cat -> [(pct, se)], positive = this driver quicker than his team-mate
dmeta = collections.defaultdict(lambda: {"years": set(), "mates": set(), "teams": set()})
names = {}
legacy = set()
meta = collections.defaultdict(lambda: {"years": set(), "teams": set(), "races": 0, "byYear": collections.defaultdict(lambda: collections.defaultdict(list))})
for f in files:
    S = json.load(open(f)); y = S["year"]
    if S.get("legacy"): legacy.add(y)
    for c, d in S["drivers"].items(): names[c] = {"fn": d.get("fn", ""), "ln": d.get("ln", c), "tc": d.get("tc", "888888"), "last": y}
    for t in S["teams"]:
        for rid, r in t["races"].items():
            a, b = r["A"], r["B"]; key = "-".join(sorted((a, b))); sg = 1 if a < b else -1
            m = meta[key]; m["years"].add(y); m["teams"].add(t["team"]); m["races"] += 1
            for c in CATS:
                v = r.get(c)
                if not v: continue
                x = (sg * v[0], v[1] if c != "quali" else 0.1)
                rows[key][c].append(x); m["byYear"][y][c].append(x)
                drows[a][c].append((v[0], x[1])); drows[b][c].append((-v[0], x[1]))
            for me, mate in ((a, b), (b, a)):
                dm = dmeta[me]; dm["years"].add(y); dm["mates"].add(mate); dm["teams"].add(t["team"])
res = {}
for key, cats in rows.items():
    m = meta[key]
    res[key] = {"years": sorted(m["years"]), "teams": sorted(m["teams"]), "races": m["races"],
                "all": {c: agg(cats.get(c, [])) for c in CATS},
                "byYear": {str(y): {c: (agg(v)["m"] if v else None) for c, v in cs.items()} for y, cs in sorted(m["byYear"].items())}}
drv = {d: {"years": sorted(dmeta[d]["years"]), "mates": sorted(dmeta[d]["mates"]), "teams": sorted(dmeta[d]["teams"]),
          "all": {c: agg(cs.get(c, [])) for c in CATS}} for d, cs in drows.items()}
json.dump({"pairs": res, "drivers": drv, "names": names, "seasons": sorted({y for m in meta.values() for y in m["years"]}), "legacy": sorted(legacy)}, open(out, "w"), separators=(",", ":"))
multi = sorted(((k, v) for k, v in res.items() if len(v["years"]) > 1), key=lambda kv: -kv[1]["races"])
for k, v in multi: print(k, v["years"], v["races"], "clean", v["all"]["clean"] and v["all"]["clean"]["m"], "raw", v["all"]["raw"] and v["all"]["raw"]["m"])
