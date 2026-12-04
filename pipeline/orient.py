"""Put each pairing's pre-season title favourite on the left. Gaps keep the rule: positive = left driver quicker.
usage: python3 -I orient.py <summary.json> <odds/<year>.json> <out.json>"""
import json, os, sys
src, oddsf, dst = sys.argv[1:4]
S = json.load(open(src))
O = json.load(open(oddsf)) if os.path.exists(oddsf) else {"source": "no pre-season odds file for this season yet", "odds": {}, "fav": {}}
def dec(s):
    s = s.strip()
    if "/" in s: a, b = s.split("/"); return int(a) / int(b)
    v = int(s); return v / 100 if v > 0 else 100 / -v
neg = lambda x: round(-x, 3) + 0.0
def fa(a):
    if not a: return
    a["m"], a["med"] = neg(a["m"]), neg(a["med"]); a["wA"], a["wB"] = a["wB"], a["wA"]
missing = []
for t in S["teams"]:
    A, B = t["A"], t["B"]; key = "%s-%s" % (A, B)
    oa, ob = O["odds"].get(A), O["odds"].get(B)
    if key in O.get("fav", {}): fav, why = O["fav"][key]
    elif oa and ob and dec(oa) != dec(ob): fav, why = (A if dec(oa) < dec(ob) else B), "shorter pre-season price"
    elif O.get("prev") is not None and A not in O["prev"] and B not in O["prev"] and O.get("starts", {}).get(A, 0) != O.get("starts", {}).get(B, 0):
        sa, sb = O["starts"].get(A, 0), O["starts"].get(B, 0)
        fav = A if sa > sb else B; why = "neither had a %d standing; %d Grand Prix starts before the season vs %d" % (S["year"] - 1, max(sa, sb), min(sa, sb))
    elif O.get("prev") and (A in O["prev"] or B in O["prev"]):
        ra, rb = O["prev"].get(A, 999), O["prev"].get(B, 999)
        fav = A if ra <= rb else B; r = min(ra, rb)
        why = "P%d in the %d championship" % (r, S["year"] - 1) + (", team-mate had no %d standing" % (S["year"] - 1) if max(ra, rb) == 999 else "")
    else: missing.append(key); fav, why = A, ("both rookies, so alphabetical" if O.get("prev") is not None else "no odds found")
    t["fav"] = {"d": fav, "why": why}
    if fav == A: continue
    t["A"], t["B"] = B, A
    for a in t["season"].values(): fa(a)
    for d in t["types"].values():
        for a in d.values(): fa(a)
    for a in t["det"].values(): fa(a)
    for d in t["form"].values():
        for r in d: d[r] = [neg(x) for x in d[r]]
    for row in t["races"].values():
        row["A"], row["B"] = row["B"], row["A"]
        for k in ("raw", "all", "clean", "fix"):
            v = row.get(k)
            if v: v[0], v[2] = neg(v[0]), neg(v[2]); v[3], v[4] = v[4], v[3]
        q = row.get("quali")
        if q: q[0], q[2] = neg(q[0]), neg(q[2])
        for v in row.get("det", {}).values(): v[0] = neg(v[0]); v[2], v[3] = v[3], v[2]
        if row.get("fin"): row["fin"] = row["fin"][::-1]
S["odds"] = O["odds"]; S["oddsSource"] = O["source"]; S["oddsRule"] = O.get("rule", "odds")
json.dump(S, open(dst, "w"), separators=(",", ":"), ensure_ascii=False)
if missing: print("WARNING no favourite rule for", missing)
print(S["year"], [(t["A"], t["B"]) for t in S["teams"]])
