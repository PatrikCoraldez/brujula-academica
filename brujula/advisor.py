"""The academic advisor: every answer is one Cypher query over the Relate graph.

Each function takes an open `relate.Connection` and returns plain Python data
(lists / dicts) so the same logic serves the CLI, the MCP server for agents
and the tests.
"""
from __future__ import annotations

import relate

# 1. What can I enroll in right now? -----------------------------------------
AVAILABLE = """
MATCH (s:Student {name: $student}), (c:Course)
WHERE NOT (s)-[:PASSED]->(c)
  AND all(pre IN [(c)-[:REQUIRES]->(p) | p] WHERE (s)-[:PASSED]->(pre))
CALL (c) {
  OPTIONAL MATCH (c)<-[:REQUIRES*1..]-(later:Course)
  RETURN count(DISTINCT later) AS unlocks
}
RETURN c.code AS code, c.name AS name, c.credits AS credits,
       c.cycle AS cycle, unlocks
ORDER BY unlocks DESC, cycle, code
"""

# 2. Shortest plan (term by term) to reach a target course -------------------
# For every prerequisite of the target that is still pending, the term in which
# it can be taken = 1 + longest chain of *pending* prerequisites below it.
PLAN = """
MATCH (s:Student {name: $student}), (t:Course {code: $target})
MATCH (t)-[:REQUIRES*0..]->(c:Course)
WHERE NOT (s)-[:PASSED]->(c)
WITH DISTINCT s, c
MATCH chain = (c)-[:REQUIRES*0..]->(:Course)
WHERE all(n IN nodes(chain) WHERE NOT (s)-[:PASSED]->(n))
WITH c, max(length(chain)) + 1 AS term
RETURN term, collect(c.code + ' ' + c.name) AS courses, sum(c.credits) AS credits
ORDER BY term
"""

# 3. Bottleneck courses: failing them blocks the most of the curriculum ------
BOTTLENECKS = """
MATCH (c:Course)
OPTIONAL MATCH (c)<-[:REQUIRES*1..]-(later:Course)
WITH c, count(DISTINCT later) AS unlocks
RETURN c.code AS code, c.name AS name, c.cycle AS cycle, unlocks
ORDER BY unlocks DESC, cycle, code
LIMIT $limit
"""

# 4. Career fit: how close is each student to each job role? -----------------
ROLE_FIT = """
MATCH (s:Student {name: $student}), (r:Role)-[:NEEDS]->(sk:Skill)
WITH s, r, sk, EXISTS { (s)-[:PASSED]->(:Course)-[:TEACHES]->(sk) } AS has
WITH r, count(sk) AS needed, sum(CASE WHEN has THEN 1 ELSE 0 END) AS have,
     collect(CASE WHEN has THEN null ELSE sk.name END) AS missing
RETURN r.name AS role, have, needed,
       round(100.0 * have / needed) AS percent, missing
ORDER BY percent DESC, role
"""

# 5. Skill gap for one role, with the cheapest course to close each gap ------
# "cost" = how many pending courses (the course itself + pending prerequisites)
# the student must pass before owning that skill.
ROLE_GAP = """
MATCH (s:Student {name: $student}), (:Role {name: $role})-[:NEEDS]->(sk:Skill)
WHERE NOT EXISTS { (s)-[:PASSED]->(:Course)-[:TEACHES]->(sk) }
MATCH (c:Course)-[:TEACHES]->(sk)
CALL (s, c) {
  MATCH (c)-[:REQUIRES*0..]->(x:Course)
  WHERE NOT (s)-[:PASSED]->(x)
  RETURN count(DISTINCT x) AS cost
}
WITH sk, c, cost ORDER BY cost, c.code
WITH sk, collect({code: c.code, name: c.name, cost: cost}) AS options
RETURN sk.name AS skill, options[0] AS best, options[1..] AS alternatives
ORDER BY best.cost, skill
"""

# 6. Why can't I take X yet? Every prerequisite chain down to the roots -------
WHY_BLOCKED = """
MATCH (s:Student {name: $student}), (t:Course {code: $target})
MATCH chain = (t)-[:REQUIRES*1..]->(root:Course)
WHERE NOT (root)-[:REQUIRES]->()
RETURN [n IN nodes(chain) |
          n.code + CASE WHEN (s)-[:PASSED]->(n) THEN ' [ok]' ELSE ' [pending]' END
       ] AS chain
ORDER BY size(chain) DESC
"""

# 7. Who can tutor me? Classmates who already passed a course ---------------
TUTORS = """
MATCH (me:Student {name: $student}), (c:Course {code: $course})
MATCH (other:Student)-[:PASSED]->(c)
WHERE other <> me
OPTIONAL MATCH (other)-[:PASSED]->(shared:Course)<-[:PASSED]-(me)
RETURN other.name AS tutor, count(shared) AS courses_in_common
ORDER BY courses_in_common DESC, tutor
"""

STUDENT = """
MATCH (s:Student {name: $student})
OPTIONAL MATCH (s)-[:PASSED]->(c:Course)
RETURN s.name AS name, count(c) AS passed, coalesce(sum(c.credits), 0) AS credits
"""


def _rows(conn: relate.Connection, query: str, **params) -> list[dict]:
    return [row.data() for row in conn.execute(query, params)]


def students(conn) -> list[str]:
    return [r["name"] for r in _rows(conn, "MATCH (s:Student) RETURN s.name AS name ORDER BY name")]


def roles(conn) -> list[str]:
    return [r["name"] for r in _rows(conn, "MATCH (r:Role) RETURN r.name AS name ORDER BY name")]


def student(conn, name: str) -> dict | None:
    rows = _rows(conn, STUDENT, student=name)
    return rows[0] if rows and rows[0]["name"] is not None else None


def available(conn, student: str) -> list[dict]:
    return _rows(conn, AVAILABLE, student=student)


def plan(conn, student: str, target: str) -> list[dict]:
    return _rows(conn, PLAN, student=student, target=target)


def bottlenecks(conn, limit: int = 5) -> list[dict]:
    return _rows(conn, BOTTLENECKS, limit=limit)


def role_fit(conn, student: str) -> list[dict]:
    rows = _rows(conn, ROLE_FIT, student=student)
    for r in rows:
        r["missing"] = [m for m in r["missing"] if m is not None]
        r["percent"] = int(r["percent"])
    return rows


def role_gap(conn, student: str, role: str) -> list[dict]:
    return _rows(conn, ROLE_GAP, student=student, role=role)


def why_blocked(conn, student: str, target: str) -> list[list[str]]:
    return [r["chain"] for r in _rows(conn, WHY_BLOCKED, student=student, target=target)]


def tutors(conn, student: str, course: str) -> list[dict]:
    return _rows(conn, TUTORS, student=student, course=course)


class WriteRefused(ValueError):
    """Raised when an agent sends a statement that would modify the graph."""


def read_cypher(conn, statement: str, parameters: dict | None = None, max_rows: int = 100) -> list[dict]:
    """Free read-only Cypher for agents.

    Relate's `classify()` plans the statement *without running it* and tells
    us whether it reads (r), writes (w/rw) or touches schema (s). Only pure
    reads are executed, so an agent can explore but never damage the graph.
    """
    kind = conn.classify(statement, parameters or {}).query_type
    if kind != "r":
        raise WriteRefused(f"only read queries are allowed (Relate classified this one as '{kind}')")
    cur = conn.execute(statement, parameters or {})
    return [row.data() for row in cur.fetchmany(max_rows)]
