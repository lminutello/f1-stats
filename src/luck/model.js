// Recompute engine. For each session, build the actual finishing order as a list of
// slots (tracked drivers by code, everyone else as an anonymous placeholder), apply
// the active incidents (remove the driver, optionally remove a substitute, insert the
// driver directly ahead of whoever actually finished at `anchor`), then score.
function buildSession(round, kind) {
  const arr = kind === "S" ? round.sprint : round.race;
  if (!arr) return null;
  const codes = DRIVERS.map(d => d.code);
  const byPos = {};
  const dnf = [];
  const absent = new Set();
  arr.forEach((p, i) => {
    if (p === "ABS") absent.add(codes[i]);
    else if (p === null) dnf.push(codes[i]);
    else byPos[p] = codes[i];
  });
  const maxPos = Math.max(22, ...Object.keys(byPos).map(Number));
  const list = [];
  for (let p = 1; p <= maxPos; p++) {
    list.push({ id: byPos[p] || ("x" + p), orig: p, tracked: !!byPos[p] });
  }
  dnf.forEach(c => list.push({ id: c, orig: 99, tracked: true, dnf: true }));
  return { list, absent };
}

// round.mult: half or double points (Malaysia 2009, Spa 2021, Abu Dhabi 2014); round.fl: fastest-lap or other bonus
// points as actually awarded, kept as they were in every recount
function scoreSession(list, kind, round) {
  const table = kind === "S" ? SPRINT_PTS : RACE_PTS;
  const m = kind === "R" && round && round.mult ? round.mult : 1;
  const out = {};
  list.forEach((el, idx) => {
    if (!el.tracked) return;
    out[el.id] = { pos: el.dnf ? null : idx + 1, pts: el.dnf ? 0 : (table[idx] || 0) * m };
  });
  if (kind === "R" && round && round.fl) Object.entries(round.fl).forEach(([c, v]) => { if (out[c]) out[c].pts += v; });
  return out;
}

function applyIncidents(session, incsIn) {
  // one driver can have several incidents in a session (e.g. grid penalty + VSC): keep the best restore
  const best = {};
  incsIn.forEach(i => { if (!best[i.d] || i.anchor < best[i.d].anchor) best[i.d] = i; });
  const incs = Object.values(best);
  let list = session.list.map(e => ({ ...e }));
  // remove moved drivers + substitutes
  const moved = incs.map(i => i.d);
  const removeOrig = new Set(incs.filter(i => i.remove).map(i => i.remove));
  list = list.filter(e => !moved.includes(e.id) && !removeOrig.has(e.orig));
  // insert, grouped by anchor, sorted by order
  const sorted = [...incs].sort((a, b) => (a.anchor - b.anchor) || ((a.order || 1) - (b.order || 1)));
  const byAnchor = {};
  sorted.forEach(i => { (byAnchor[i.anchor] = byAnchor[i.anchor] || []).push(i); });
  Object.keys(byAnchor).forEach(k => {
    const group = byAnchor[k];
    let idx = list.findIndex(e => e.orig === Number(k) && !moved.includes(e.id));
    if (idx < 0) {
      // anchor was removed (substitute): use the next surviving original position
      idx = list.findIndex(e => e.orig > Number(k) && e.orig !== 99);
      if (idx < 0) idx = list.findIndex(e => e.dnf);
      if (idx < 0) idx = list.length;
    }
    const els = group.map(i => ({ id: i.d, orig: -1, tracked: true }));
    list.splice(idx, 0, ...els);
  });
  return list;
}

// Returns { totals: {code: pts}, rounds: [{id, R:{code:{pos,pts}}, S:...}], cum: [totals after round 1, 2, ...] }
function compute(activeIncidents) {
  const totals = {};
  DRIVERS.forEach(d => totals[d.code] = 0);
  const rounds = [], cum = [];
  ROUNDS.forEach(round => {
    const rr = { id: round.id, name: round.name };
    ["R", "S"].forEach(kind => {
      const sess = buildSession(round, kind);
      if (!sess) return;
      const incs = activeIncidents.filter(i => i.r === round.id && i.s === kind);
      const list = incs.length ? applyIncidents(sess, incs) : sess.list;
      const sc = scoreSession(list, kind, round);
      rr[kind] = sc;
      Object.entries(sc).forEach(([c, v]) => totals[c] += v.pts);
    });
    rounds.push(rr);
    cum.push({ ...totals });
  });
  return { totals, rounds, cum };
}

if (typeof module !== "undefined") module.exports = { compute };
