"""Add a one-line takeaway to every pairing. Hand-written lines in takeaways/<year>.json (keyed by team name or slug) win;
otherwise a rule-based line is generated from the numbers.  usage: python3 -I takeaways.py <summary.json> <year>"""
import json, os, sys
path, year = sys.argv[1], sys.argv[2]
S = json.load(open(path))
hand_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "takeaways", year + ".json")
HAND = json.load(open(hand_p)) if os.path.exists(hand_p) else {}
ln = lambda c: S["drivers"].get(c, {}).get("ln", c)
pc = lambda x: "%.2f%%" % abs(x)
sig = lambda a: a and abs(a["m"]) >= a["se"]
def auto(t):
    A, B, s = t["A"], t["B"], t["season"]
    c = s.get("clean") or s.get("all") or s.get("raw"); view = "in clean air" if s.get("clean") else "on corrected pace"
    if not c: return "Not enough comparable race laps to call this pairing."
    f, sl = (A, B) if c["m"] > 0 else (B, A); won = c["wA"] if c["m"] > 0 else c["wB"]
    head = ("Too close to call: %s apart %s; %s quicker in %d races, %s in %d." % (pc(c["m"]), view, ln(A), c["wA"], ln(B), c["wB"]) if not sig(c)
            else "%s quicker by %s %s, ahead in %d of %d races." % (ln(f), pc(c["m"]), view, won, c["n"]))
    extra = []
    fav = t.get("fav", {}).get("d")
    if fav and sig(c) and ((fav == A and c["m"] < 0) or (fav == B and c["m"] > 0)):
        extra.append((3, "%s was the outsider on pre-season odds and still came out on top." % ln(sl if fav == sl else f) if False else
                      "%s, the outsider on pre-season odds, came out on top." % ln(f)))
    r, q = s.get("raw"), s.get("quali")
    if r and c is not r:
        if sig(r) and sig(c) and (r["m"] > 0) != (c["m"] > 0):
            extra.append((2, "Raw race pace points the other way (%s for %s), so traffic and strategy hide the real order." % (pc(r["m"]), ln(A if r["m"] > 0 else B))))
        elif (r["m"] > 0) == (c["m"] > 0) and abs(r["m"]) - abs(c["m"]) >= 0.12:
            extra.append((1, "Raw race pace shows %s; about %d%% of that is traffic, tyres and strategy rather than speed." % (pc(r["m"]), round((1 - abs(c["m"]) / abs(r["m"])) * 100))))
        elif abs(c["m"]) - abs(r["m"]) >= 0.12:
            extra.append((1, "The gap grows once traffic is stripped out (only %s on raw pace)." % pc(r["m"])))
    if q and c:
        if sig(q) and sig(c) and (q["m"] > 0) != (c["m"] > 0):
            extra.append((2, "%s is quicker over one lap (%s in qualifying), %s on race pace." % (ln(A if q["m"] > 0 else B), pc(q["m"]), ln(f))))
        elif abs(q["m"]) - abs(c["m"]) >= 0.15:
            extra.append((1, "Qualifying is more one-sided (%s, %d–%d)." % (pc(q["m"]), q["wA"], q["wB"])))
        elif abs(c["m"]) - abs(q["m"]) >= 0.15 and sig(c):
            extra.append((1, "Qualifying is much closer (%s), so %s does the damage over a stint." % (pc(q["m"]), ln(f))))
    extra.sort(key=lambda x: -x[0])
    return head + (" " + extra[0][1] if extra else "")
for t in S["teams"]:
    t["take"] = HAND.get(t["slug"]) or (HAND.get(t["team"]) if t.get("main") else None) or auto(t)
    t["takeHand"] = bool(HAND.get(t["slug"]) or (HAND.get(t["team"]) if t.get("main") else None))
json.dump(S, open(path, "w"), separators=(",", ":"), ensure_ascii=False)
for t in S["teams"]: print(year, t["slug"], "|", t["take"])
