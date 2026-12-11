# Brújula Académica 🧭 — a study-path advisor on an embedded Relate graph
https://youtu.be/FUfx27TD0uk
> *Relate by Neo4j Hackathon 2026* · Python · Cypher · MCP · topic: `relate`
> 🇪🇸 Versión en español: [LEEME.md](LEEME.md)
> ## Team
- Segundo Aroni Luis Angel
- Espinoza Quispe Marilyn
- Coraldez Barauna Patrik Miguel

Every semester, university students ask the same questions:
*"What can I enroll in now?"*, *"How many terms until I can take AI?"*,
*"Which courses should I prioritise to become a Data Scientist?"*.

The answers live in **connections**: a course requires other courses, courses
teach skills, jobs need skills, students have passed courses. In a spreadsheet
those are hard questions. In a graph they are one Cypher query each.

**Brújula Académica** ("academic compass") loads a curriculum into **Relate**,
the embedded graph database by Neo4j, and answers those questions for people
(a CLI and an offline HTML map) and for **AI agents** (an MCP server).

![graph](docs/graph.jpg)

---

## Run it in 60 seconds

Requirements: **Python 3.9+** (tested on 3.14, Windows). Nothing else: no server,
no account, no Docker.

```bash
git clone [<this-repo-url>](https://github.com/PatrikCoraldez/brujula-academica.git)
cd brujula-academica
python -m venv .venv
# Windows:  .venv\Scripts\activate      macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt          # installs relate-db (the Relate engine)

python -m brujula demo                   # guided tour of every feature
python -m unittest -v                    # 7 tests against a real Relate graph
```

The graph is **already saved in the repo** (`graph/brujula/`), so `demo` opens it
directly. To rebuild it from the source data: `python -m brujula build`.

### All commands

| Command | Question it answers |
|---|---|
| `python -m brujula available Ana` | What can Ana enroll in now? (ranked by how much each course unlocks) |
| `python -m brujula plan Ana AI801` | Fastest term-by-term route to *AI Agents and Knowledge Graphs* |
| `python -m brujula why Ana AI801` | Every prerequisite chain behind a course, marked `[ok]`/`[pending]` |
| `python -m brujula careers Ana` | % fit with each job role, from skills of passed courses |
| `python -m brujula gap Ana "AI Agent Engineer"` | Missing skills + the *cheapest* course to close each gap |
| `python -m brujula bottlenecks` | Courses that block most of the curriculum if failed |
| `python -m brujula tutors Ana PRG401` | Classmates who passed a course (ranked by courses in common) |
| `python -m brujula cypher "MATCH ..."` | Any read-only Cypher (writes are refused) |
| `python -m brujula viz` | Writes `out/graph.html`, an interactive map (works offline) |
| `python -m brujula mcp` | MCP server over stdio for AI agents |

Students in the sample data: `Ana`, `Bruno`, `Carla`.
Roles: `Data Scientist`, `AI Agent Engineer`, `Backend Developer`, `DevOps Engineer`,
`Security Analyst`, `Mobile Developer`.

Sample output:

```
== Fastest route for Ana to AI801 ==
  Term 1 (12 cr): DB401 Databases II, PRG401 Algorithms Design, MAT301 Probability and Statistics
  Term 2 (7 cr): GRA501 Graph Theory and Graph Databases, AI601 Artificial Intelligence
  Term 3 (4 cr): AI801 AI Agents and Knowledge Graphs

== What Ana needs to become an AI Agent Engineer ==
  Machine Learning   -> take DS501 Data Science Fundamentals (2 pending course(s) incl. prerequisites)
  AI Agents          -> take AI601 Artificial Intelligence (3 pending course(s) incl. prerequisites)
  Cypher             -> take GRA501 Graph Theory and Graph Databases (3 pending course(s) incl. prerequisites)
```

---

## How we use Relate, and why
**Relate mode: directory store** at `graph/brujula/` (persistent, committed to the repo, JSON codec so `graph.json` is readable).
### The graph

```
(:Student {name})-[:PASSED]->(:Course {code, name, credits, cycle})
(:Course)-[:REQUIRES]->(:Course)
(:Course)-[:TEACHES]->(:Skill {name})
(:Role {name})-[:NEEDS]->(:Skill)
```

61 nodes, 132 relationships: 32 courses over 8 cycles, 41 prerequisite edges,
20 skills, 6 job roles, 3 students. Source data: [`data/curriculum.json`](data/curriculum.json).

### Where Relate is used

| File | What Relate does there |
|---|---|
| [`brujula/graph.py`](brujula/graph.py) | `relate.connect("graph/brujula")` creates an **embedded, on-disk store**. The dataset is loaded with parameterised `UNWIND … MERGE` inside **one transaction** (`autocommit = False` → `commit()` / `rollback()`). Uses the **JSON snapshot codec** so the saved graph is readable. Opens read-only (`read_only=True`) for queries. |
| [`brujula/advisor.py`](brujula/advisor.py) | The whole product logic: 8 Cypher queries using **variable-length paths** (`-[:REQUIRES*0..]->`), **list/pattern predicates** (`all(... WHERE (s)-[:PASSED]->(n))`), **`EXISTS {}` subqueries**, **`CALL (x) {}` subqueries**, aggregation and map projections. `read_cypher` uses Relate's **`classify()`** to plan a statement *without running it* and refuse anything that is not a pure read. |
| [`brujula/mcp_server.py`](brujula/mcp_server.py) | Exposes the graph to AI agents through **MCP** with domain tools (`plan_route`, `skill_gap`, …) plus safe `read_cypher`. |
| [`brujula/viz.py`](brujula/viz.py) | Exports query results to a self-contained HTML map. |
| [`tests/`](tests/test_advisor.py) | Tests run against a real in-memory Relate graph (`relate.connect(":memory:")`). |

### The queries that make it work

**Fastest plan to a course.** For every still-pending prerequisite of the target,
the term in which it can be taken is 1 + the longest chain of *pending*
prerequisites below it. That is a graph question, answered in one statement:

```cypher
MATCH (s:Student {name: $student}), (t:Course {code: $target})
MATCH (t)-[:REQUIRES*0..]->(c:Course)
WHERE NOT (s)-[:PASSED]->(c)
WITH DISTINCT s, c
MATCH chain = (c)-[:REQUIRES*0..]->(:Course)
WHERE all(n IN nodes(chain) WHERE NOT (s)-[:PASSED]->(n))
WITH c, max(length(chain)) + 1 AS term
RETURN term, collect(c.code + ' ' + c.name) AS courses, sum(c.credits) AS credits
ORDER BY term
```

**Cheapest course to close a skill gap.** Several courses teach the same skill,
but they are not equally far away. The cost of a course is how many pending
courses (itself + its pending prerequisite closure) stand between the student
and that skill:

```cypher
MATCH (s:Student {name: $student}), (:Role {name: $role})-[:NEEDS]->(sk:Skill)
WHERE NOT EXISTS { (s)-[:PASSED]->(:Course)-[:TEACHES]->(sk) }
MATCH (c:Course)-[:TEACHES]->(sk)
CALL (s, c) {
  MATCH (c)-[:REQUIRES*0..]->(x:Course) WHERE NOT (s)-[:PASSED]->(x)
  RETURN count(DISTINCT x) AS cost
}
WITH sk, c, cost ORDER BY cost, c.code
WITH sk, collect({code: c.code, name: c.name, cost: cost}) AS options
RETURN sk.name AS skill, options[0] AS best, options[1..] AS alternatives
```

These four-hop questions (student → course → prerequisite\* → skill → role) are
exactly what a relational schema makes painful and a graph makes natural.

### Why Relate (and not a database server)?

See the decision record: [`docs/ADR-001-embedded-graph.md`](docs/ADR-001-embedded-graph.md).
In short:

- **Zero setup for the user.** `pip install relate-db` is the whole database
  installation. A student (or a judge) clones and runs; no Neo4j server, no
  credentials, no Docker.
- **The graph travels with the code.** The store is a folder in the repo.
  With the JSON codec, [`graph/brujula/graph.json`](graph/brujula/graph.json) is
  plain, diff-able JSON you can open in any editor.
- **Full Cypher.** Variable-length paths, subqueries and pattern predicates, the
  same language we would use on Neo4j, so the project can grow into a server
  later without rewriting a single query.
- **Agent-native.** An agent can call the domain tools over MCP, and the same
  process keeps the graph in memory, so every answer is milliseconds away.

---

## For AI agents (MCP)

`python -m brujula mcp` starts an MCP server on stdio (no extra dependencies).
Add it to your MCP client, e.g. Claude Desktop / Claude Code / Cursor:

```json
{
  "mcpServers": {
    "brujula": {
      "command": "<repo>/.venv/Scripts/python",
      "args": ["-m", "brujula", "mcp"],
      "cwd": "<repo>"
    }
  }
}
```

(On macOS/Linux the command is `<repo>/.venv/bin/python`.) A ready-to-edit copy is in
[`mcp.example.json`](mcp.example.json).

Tools: `list_students_and_roles`, `available_courses`, `plan_route`, `why_blocked`,
`career_fit`, `skill_gap`, `bottleneck_courses`, `find_tutors`, `read_cypher`.

Then ask the agent: *"I'm Ana. I want to work on AI agents. Plan my next three
semesters and tell me who can help me with Algorithms."* The agent chains
`career_fit` → `skill_gap` → `plan_route` → `find_tutors`, and every answer comes
from the graph, not from the model's imagination.

Prefer raw Cypher? Relate's own CLI also exposes this store over MCP:
`relate serve --mcp stdio --database graph/brujula` (tools `get_schema`,
`read_cypher`, `write_cypher`).

---

## Inspecting the saved graph

- `graph/brujula/graph.json`: every node and relationship, readable JSON.
- `python -m brujula viz` then open `out/graph.html`: pick a student; green =
  passed, amber = can take now, grey = locked; click a course to trace its
  prerequisite tree in red.
- `python -m brujula cypher "MATCH (c:Course)<-[:REQUIRES*1..]-(d) RETURN c.code AS course, count(DISTINCT d) AS blocks ORDER BY blocks DESC LIMIT 3"`

If the store folder is ever damaged or partially copied, every command
automatically rebuilds it from `data/curriculum.json`.

## Adapting it to your university

Edit [`data/curriculum.json`](data/curriculum.json) (courses, prerequisites,
skills, roles, students) and run `python -m brujula build`. No code changes.

## Project layout

```
brujula/            graph.py · advisor.py · cli.py · mcp_server.py · viz.py
data/               curriculum.json (source of truth for the graph)
graph/brujula/      the saved Relate store (JSON codec)
out/graph.html      generated interactive map
tests/              tests on a real Relate graph
docs/               ADR, devlog, video script, screenshot
```

## License

MIT. Relate is Apache-2.0, by Neo4j.
