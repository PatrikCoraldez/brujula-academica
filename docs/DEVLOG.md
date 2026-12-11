# Devlog

## 2026-12-11

**Idea.** Picking courses each term is a graph problem disguised as a
spreadsheet: prerequisites form a DAG, courses teach skills, jobs need skills.
Goal: answer "what next?", "how long until X?" and "what do I need for job Y?"
for people and for AI agents.

**Spike: Relate's Python API.** `pip install relate-db` (1.6.0) ships a
DB-API 2.0 interface over the Rust engine. Verified on Windows / Python 3.14:
- `relate.connect(":memory:")` and `relate.connect("<dir>")` both work.
- Setting `RELATE_SNAPSHOT_FORMAT=json` *before* creating a store makes it
  write a readable `graph.json` instead of Parquet shards → chosen so the saved
  graph can be inspected in the repo.
- `shortestPath`, unbounded `*` paths, `EXISTS {}` and `CALL (x) {}` subqueries,
  pattern predicates inside `all(...)` all work.
- Transactions are `conn.autocommit = False` + `commit()` / `rollback()` (there
  is no `begin()` on the Python `Connection` in 1.6.0, unlike some docs).
- No per-statement `read_only` flag on `execute()` in 1.6.0; instead
  `conn.classify(stmt)` returns the plan's `query_type` (`r`, `w`, `rw`, `s`)
  without executing. We use it to guard the agent's `read_cypher` tool.

**Model.** `Student-PASSED->Course-REQUIRES->Course`, `Course-TEACHES->Skill`,
`Role-NEEDS->Skill`. Data in `data/curriculum.json`; load with parameterised
`UNWIND ... MERGE` in a single transaction.

**Queries.**
- *Available now*: not passed and `all(pre IN [(c)-[:REQUIRES]->(p) | p] WHERE (s)-[:PASSED]->(pre))`;
  ranked by how many later courses each unlocks (`<-[:REQUIRES*1..]-`).
- *Fastest plan*: term = 1 + longest chain of pending prerequisites below a
  course. `shortestPath` is tempting but wrong here: you must
  satisfy *all* prerequisites, so the critical path is the **longest** pending
  chain, not the shortest.
- *Skill gap*: cheapest course per missing skill, where cost = size of the
  pending prerequisite closure, via a `CALL (s, c) {}` subquery.

**Storage gotcha.** The store directory needs its `.relate.lock` marker files;
copying only `graph.json` + `manifest.json` gives "read-only open requires an
existing database". Fixes: commit the whole folder, mark `graph/**` as `-text`
in `.gitattributes` (no CRLF rewriting), and auto-rebuild from
`data/curriculum.json` if the store cannot be opened.

**Agents.** Wrote a dependency-free MCP server (JSON-RPC over stdio) with 9
tools. Tests drive it in-process.

**Viz.** `out/graph.html`: deterministic layout (x = cycle), so the map reads
like a curriculum chart; data comes from Cypher, drawing is vanilla SVG.

**Tests.** 7 unittest cases against a real in-memory Relate graph, including
"writes are refused" and an MCP round trip.

## Next ideas
- Course offerings per term and time-slot conflicts (`(:Section)-[:AT]->(:Slot)`).
- Pull the official curriculum from a university's Neo4j with `relate pull`.
- Vector index on course descriptions + graph traversal (GraphRAG) for
  "courses about X that I can take soon".
