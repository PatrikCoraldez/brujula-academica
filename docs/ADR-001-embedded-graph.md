# ADR-001: Embedded graph (Relate) instead of a database server

- **Status:** Accepted
- **Date:** 2026-12-11
- **Context:** Relate by Neo4j Hackathon, Brújula Académica

## Context

Brújula Académica answers questions whose answers are *paths*: prerequisite
chains of arbitrary depth, skills reached through courses, jobs reached through
skills. We need a graph model and Cypher. The question is **where the graph lives**.

Constraints:

1. Users are students and university advisors, not DBAs. Judges must be able to
   clone and run with no questions asked.
2. The data set is small (one curriculum: tens to a few thousand nodes) and
   changes once per term.
3. AI agents must be able to query it (MCP), with low latency.
4. The graph itself has to be inspectable and versionable alongside the code.

## Options considered

| | A. Neo4j server (Aura / Docker) | B. Relational DB (SQLite) + recursive CTEs | **C. Relate, embedded** |
|---|---|---|---|
| Install | Server or cloud account, credentials | None (stdlib) | `pip install relate-db` |
| Query language | Cypher | SQL, recursive CTEs for paths | Cypher |
| Multi-hop questions | Natural | Verbose, error-prone | Natural |
| Graph lives in the repo | No | Yes (binary `.db`) | Yes (readable `graph.json`) |
| Concurrent writers / many users | Yes | Limited | Single process |
| MCP for agents | Separate server | Custom | Built-in (`relate serve --mcp`) or in-process |

## Decision

Use **Relate embedded in the Python process** (option C), with a directory
store committed to the repo and the **JSON snapshot codec** so the stored graph
is human-readable.

- The CLI and the MCP server open the store **read-only**.
- Writes happen only in `python -m brujula build`, inside one transaction, from
  `data/curriculum.json`, which stays the source of truth.
- Agents get domain tools plus a `read_cypher` tool guarded by
  `Connection.classify()`, so only statements Relate plans as pure reads execute.

## Consequences

**Positive**
- Zero infrastructure: clone → `pip install` → run. Satisfies constraint 1.
- Cypher everywhere: the same queries would run on a Neo4j server if we ever
  need multi-user writes, so there is no lock-in to the embedded mode.
- The graph is reviewable in pull requests (`graph.json` diff).
- In-process queries: milliseconds, no network hop, good for agent tool loops.

**Negative / accepted risks**
- One writer process at a time and the working set must fit in RAM. Fine for a
  curriculum; a university-wide system with live enrolment would revisit this
  (→ Neo4j server, same Cypher).
- Relate is young (v1.x); we pin `relate-db==1.6.0` in `requirements.txt`.
- The committed store must be copied intact (`graph/** -text` in
  `.gitattributes` prevents line-ending changes). As a safety net every command
  rebuilds the store from `data/curriculum.json` if it cannot be opened.

## When to revisit

Many concurrent editors (e.g. advisors updating student records live), data
that outgrows memory, or a need for access control per user.
