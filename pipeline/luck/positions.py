"""Classified finishing positions per race (and sprint) from TracingInsights lap data.
usage: python3 -I positions.py <season_data_dir> <driver codes comma-separated>
Prints a ROUNDS-style table. A driver is classified if he completed >= 90% of the winner's laps (F1 rule);
DSQs are not visible in timing data and must be applied by hand from official results."""
import json, os, sys
data, codes = sys.argv[1], sys.argv[2].split(",")
rows = []
for ev in os.listdir(data):
    p = os.path.join(data, ev, "Race", "session_info.json")
    if os.path.exists(p): rows.append((json.load(open(p))["t0_date"], ev))
def classify(path):
    lt = json.load(open(path)); n = len(lt["drv"]); last = {}
    for i in range(n):
        d = lt["drv"][i]; lap = lt["lap"][i]; pos = lt["pos"][i]
        if lap in (None, "None"): continue
        lap = int(float(lap))
        if d not in last or lap >= last[d][0]: last[d] = (lap, None if pos in (None, "None") else int(float(pos)))
    win = max(l for l, _ in last.values())
    out = {}
    for d in codes:
        if d not in last: out[d] = "ABS"; continue
        lap, pos = last[d]
        out[d] = pos if (lap >= 0.9 * win and pos) else None
    return out
for _, ev in sorted(rows):
    r = classify(os.path.join(data, ev, "Race", "session_laptimes.json"))
    sp = os.path.join(data, ev, "Sprint", "session_laptimes.json")
    s = classify(sp) if os.path.exists(sp) else None
    print("%-26s race %s%s" % (ev[:26], [r[c] for c in codes], ("  sprint %s" % [s[c] for c in codes]) if s else ""))
