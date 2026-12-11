"""Export the Relate graph to a single offline HTML page (out/graph.html).

All data on the page comes from Cypher queries against the embedded graph;
the page itself only draws it (plain SVG + vanilla JS, no CDN, no server).
"""
from __future__ import annotations

import json
from pathlib import Path

from . import advisor, graph

OUT = graph.ROOT / "out" / "graph.html"


def collect(conn) -> dict:
    q = lambda s, **p: [r.data() for r in conn.execute(s, p)]
    data = {
        "courses": q("MATCH (c:Course) RETURN c.code AS code, c.name AS name, c.cycle AS cycle, "
                     "c.credits AS credits ORDER BY c.cycle, c.code"),
        "requires": q("MATCH (a:Course)-[:REQUIRES]->(b:Course) RETURN a.code AS from, b.code AS to"),
        "skills": q("MATCH (s:Skill) RETURN s.name AS name ORDER BY name"),
        "teaches": q("MATCH (c:Course)-[:TEACHES]->(s:Skill) RETURN c.code AS from, s.name AS to"),
        "roles": q("MATCH (r:Role) RETURN r.name AS name ORDER BY name"),
        "needs": q("MATCH (r:Role)-[:NEEDS]->(s:Skill) RETURN r.name AS from, s.name AS to"),
        "students": {},
    }
    for name in advisor.students(conn):
        data["students"][name] = {
            "passed": [r["code"] for r in q(
                "MATCH (:Student {name: $name})-[:PASSED]->(c) RETURN c.code AS code", name=name)],
            "available": [r["code"] for r in advisor.available(conn, name)],
            "fit": advisor.role_fit(conn, name),
        }
    return data


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Brújula Académica - curriculum graph (Relate)</title>
<style>
  :root { --bg:#fafaf9; --ink:#1c1917; --muted:#78716c; --line:#d6d3d1;
          --passed:#15803d; --avail:#d97706; --locked:#a8a29e; --skill:#2563eb; --role:#7c3aed; --hi:#dc2626; }
  * { box-sizing:border-box } body { margin:0; font:14px/1.45 system-ui,Segoe UI,sans-serif; color:var(--ink); background:var(--bg) }
  header { padding:16px 24px; border-bottom:1px solid var(--line); display:flex; gap:24px; align-items:center; flex-wrap:wrap }
  h1 { font-size:18px; margin:0 } .muted { color:var(--muted) }
  select { font:inherit; padding:4px 8px }
  .legend span { display:inline-flex; align-items:center; gap:6px; margin-right:14px }
  .dot { width:10px; height:10px; border-radius:50% }
  main { display:grid; grid-template-columns: 1fr 300px; min-height:calc(100vh - 66px) }
  #wrap { overflow:auto } svg { display:block }
  aside { border-left:1px solid var(--line); padding:16px; overflow:auto; background:#fff }
  aside h2 { font-size:14px; margin:16px 0 8px } .fit { display:grid; grid-template-columns:1fr 40px; gap:2px 8px; font-size:13px }
  .meter { height:6px; background:#e7e5e4; border-radius:3px; grid-column:1/3; margin-bottom:6px }
  .meter i { display:block; height:100%; background:var(--role); border-radius:3px }
  .node text { font-size:11px; pointer-events:none } .node { cursor:pointer }
  .edge { fill:none; stroke:var(--line); stroke-width:1.2 } .edge.hi { stroke:var(--hi); stroke-width:2.2 }
  .node.dim, .edge.dim { opacity:.18 }
</style></head><body>
<header>
  <div><h1>Brújula Académica</h1><div class="muted">Curriculum graph served from an embedded Relate store</div></div>
  <label>Student <select id="student"></select></label>
  <div class="legend">
    <span><i class="dot" style="background:var(--passed)"></i>passed</span>
    <span><i class="dot" style="background:var(--avail)"></i>can take now</span>
    <span><i class="dot" style="background:var(--locked)"></i>locked</span>
    <span><i class="dot" style="background:var(--skill)"></i>skill</span>
    <span><i class="dot" style="background:var(--role)"></i>job role</span>
  </div>
  <div class="muted">Click a course to trace its prerequisites (red).</div>
</header>
<main><div id="wrap"><svg id="g"></svg></div><aside id="side"></aside></main>
<script>
const D = __DATA__;
const COLW = 150, ROWH = 46, PAD = 40, NODE_W = 120;
const pos = {};
D.courses.forEach(c => {
  const col = D.courses.filter(x => x.cycle === c.cycle);
  pos[c.code] = { x: PAD + (c.cycle - 1) * COLW, y: PAD + 30 + col.indexOf(c) * ROWH * 1.6, kind: "course", label: c.code, sub: c.name };
});
const skillX = PAD + 8 * COLW + 40, roleX = skillX + 190;
D.skills.forEach((s, i) => pos["S:" + s.name] = { x: skillX, y: PAD + 30 + i * 30, kind: "skill", label: s.name });
D.roles.forEach((r, i) => pos["R:" + r.name] = { x: roleX, y: PAD + 80 + i * 90, kind: "role", label: r.name });

const edges = [
  ...D.requires.map(e => ({ a: e.from, b: e.to, t: "req" })),
  ...D.teaches.map(e => ({ a: e.from, b: "S:" + e.to, t: "teach" })),
  ...D.needs.map(e => ({ a: "R:" + e.from, b: "S:" + e.to, t: "need" })),
];
const W = roleX + 200, H = Math.max(...Object.values(pos).map(p => p.y)) + 80;
const svg = document.getElementById("g"); svg.setAttribute("width", W); svg.setAttribute("height", H);
const NS = "http://www.w3.org/2000/svg";
const el = (n, a, p = svg) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); p.appendChild(e); return e; };

for (let c = 1; c <= 8; c++) { const t = el("text", { x: PAD + (c - 1) * COLW, y: 24, "font-size": 12, fill: "#78716c" }); t.textContent = "Cycle " + c; }
const tS = el("text", { x: skillX, y: 24, "font-size": 12, fill: "#78716c" }); tS.textContent = "Skills";
const tR = el("text", { x: roleX, y: 24, "font-size": 12, fill: "#78716c" }); tR.textContent = "Job roles";

const anchor = (k, side) => { const p = pos[k]; const w = p.kind === "course" ? NODE_W : 0;
  return side === "r" ? [p.x + w, p.y] : [p.x, p.y]; };
edges.forEach(e => {
  let [x1, y1] = e.t === "need" ? anchor(e.b, "r") : anchor(e.b, e.t === "req" ? "r" : "l");
  let [x2, y2] = e.t === "need" ? anchor(e.a, "l") : anchor(e.a, e.t === "req" ? "l" : "r");
  if (e.t === "teach") [x1, y1, x2, y2] = [...anchor(e.a, "r"), ...anchor(e.b, "l")];
  const mx = (x1 + x2) / 2;
  e.el = el("path", { class: "edge", d: `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}` });
});
Object.entries(pos).forEach(([k, p]) => {
  const g = el("g", { class: "node", transform: `translate(${p.x},${p.y})` }); p.el = g;
  if (p.kind === "course") {
    p.box = el("rect", { x: 0, y: -15, width: NODE_W, height: 30, rx: 6, fill: "#fff", stroke: "#a8a29e", "stroke-width": 2 }, g);
    const t = el("text", { x: 8, y: -2, "font-weight": 600 }, g); t.textContent = p.label;
    const s = el("text", { x: 8, y: 10, fill: "#78716c", "font-size": 9 }, g); s.textContent = p.sub.length > 22 ? p.sub.slice(0, 21) + "…" : p.sub;
    g.addEventListener("click", () => trace(k));
  } else {
    el("circle", { r: 6, fill: p.kind === "skill" ? "var(--skill)" : "var(--role)" }, g);
    const t = el("text", { x: 10, y: 4 }, g); t.textContent = p.label;
  }
});

function trace(code) {
  const up = new Set([code]), stack = [code];
  while (stack.length) { const c = stack.pop(); D.requires.filter(e => e.from === c).forEach(e => { if (!up.has(e.to)) { up.add(e.to); stack.push(e.to); } }); }
  edges.forEach(e => { const on = e.t === "req" && up.has(e.a) && up.has(e.b); e.el.classList.toggle("hi", on); e.el.classList.toggle("dim", !on); });
  Object.entries(pos).forEach(([k, p]) => p.el.classList.toggle("dim", !up.has(k)));
  svg.onclick = ev => { if (ev.target === svg) { edges.forEach(e => e.el.classList.remove("hi", "dim")); Object.values(pos).forEach(p => p.el.classList.remove("dim")); } };
}

const sel = document.getElementById("student");
Object.keys(D.students).forEach(n => { const o = document.createElement("option"); o.textContent = n; sel.appendChild(o); });
function paint() {
  const s = D.students[sel.value];
  D.courses.forEach(c => {
    const col = s.passed.includes(c.code) ? "var(--passed)" : s.available.includes(c.code) ? "var(--avail)" : "var(--locked)";
    pos[c.code].box.setAttribute("stroke", col);
    pos[c.code].box.setAttribute("fill", s.passed.includes(c.code) ? "#f0fdf4" : s.available.includes(c.code) ? "#fffbeb" : "#fff");
  });
  const side = document.getElementById("side");
  side.innerHTML = `<h2>${sel.value}</h2><div class="muted">${s.passed.length} passed · ${s.available.length} available now</div>
    <h2>Career fit</h2><div class="fit">` + s.fit.map(f => `<span>${f.role}</span><b>${f.percent}%</b>
    <div class="meter"><i style="width:${f.percent}%"></i></div>`).join("") + `</div>
    <h2>Can take now</h2><div>${s.available.join(", ") || "—"}</div>`;
}
sel.onchange = paint; paint();
</script></body></html>
"""


def write(conn, out: Path = OUT) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(collect(conn), ensure_ascii=False).replace("</", "<\\/")
    out.write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")
    return out
