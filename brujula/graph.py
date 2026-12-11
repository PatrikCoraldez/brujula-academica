"""Opening and building the Relate graph.

Relate is embedded: there is no server to start. `relate.connect(path)` opens
(or creates) a store that lives in a plain directory inside this repository.
We use the JSON snapshot codec so the saved graph (`graph/brujula/graph.json`)
is human-readable and can be inspected by anyone without running code.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

# Must be set before the store is created so Relate writes graph.json
# instead of binary Parquet shards. Harmless for an existing JSON store.
os.environ.setdefault("RELATE_SNAPSHOT_FORMAT", "json")

import relate  # noqa: E402  (import after the env var on purpose)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "graph" / "brujula"
DATA_FILE = ROOT / "data" / "curriculum.json"


def connect(path: str | os.PathLike | None = None, read_only: bool = False) -> relate.Connection:
    """Open the embedded graph. Use ':memory:' for a throwaway in-RAM graph."""
    target = str(path) if path is not None else str(DEFAULT_DB)
    if read_only:
        return relate.connect(target, read_only=True)
    return relate.connect(target)


# --- Schema -----------------------------------------------------------------
#   (:Student {name})-[:PASSED]->(:Course {code, name, credits, cycle})
#   (:Course)-[:REQUIRES]->(:Course)          prerequisite edge
#   (:Course)-[:TEACHES]->(:Skill {name})
#   (:Role {name})-[:NEEDS]->(:Skill)
# -----------------------------------------------------------------------------

LOAD_STEPS = [
    ("courses",
     "UNWIND $rows AS r "
     "MERGE (c:Course {code: r.code}) "
     "SET c.name = r.name, c.credits = r.credits, c.cycle = r.cycle"),
    ("requires",
     "UNWIND $rows AS r "
     "MATCH (c:Course {code: r[0]}), (p:Course {code: r[1]}) "
     "MERGE (c)-[:REQUIRES]->(p)"),
    ("skills",
     "UNWIND $rows AS name MERGE (:Skill {name: name})"),
    ("teaches",
     "UNWIND $rows AS r "
     "MATCH (c:Course {code: r[0]}), (s:Skill {name: r[1]}) "
     "MERGE (c)-[:TEACHES]->(s)"),
    ("roles",
     "UNWIND $rows AS r "
     "MERGE (role:Role {name: r.name}) "
     "WITH role, r UNWIND r.needs AS skill "
     "MATCH (s:Skill {name: skill}) "
     "MERGE (role)-[:NEEDS]->(s)"),
    ("students",
     "UNWIND $rows AS r "
     "MERGE (st:Student {name: r.name}) "
     "WITH st, r UNWIND r.passed AS code "
     "MATCH (c:Course {code: code}) "
     "MERGE (st)-[:PASSED]->(c)"),
]


def load(conn: relate.Connection, data: dict) -> dict:
    """Load the curriculum dataset into the graph inside a single transaction."""
    conn.autocommit = False          # the first statement opens a transaction
    try:
        for key, cypher in LOAD_STEPS:
            conn.execute(cypher, {"rows": data[key]})
        conn.commit()                # all-or-nothing load
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.autocommit = True
    return stats(conn)


def stats(conn: relate.Connection) -> dict:
    nodes = conn.execute(
        "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label"
    ).fetchall()
    rels = conn.execute(
        "MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS n ORDER BY type"
    ).fetchall()
    return {
        "nodes": {r["label"]: r["n"] for r in nodes},
        "relationships": {r["type"]: r["n"] for r in rels},
    }


def build(path: str | os.PathLike | None = None, data_file: Path = DATA_FILE) -> dict:
    """(Re)create the store on disk from data/curriculum.json."""
    target = Path(path) if path is not None else DEFAULT_DB
    if str(target) != ":memory:":
        shutil.rmtree(target, ignore_errors=True)
        target.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(Path(data_file).read_text(encoding="utf-8"))
    conn = connect(target)
    try:
        conn.execute("CREATE INDEX course_code IF NOT EXISTS FOR (c:Course) ON (c.code)")
        result = load(conn, data)
        conn.flush()
    finally:
        conn.close()
    return result


def open_saved(log=print) -> relate.Connection:
    """Open the committed store read-only; rebuild it from data/ if it is
    missing or unreadable (e.g. a partial copy). Judges never need a setup step."""
    try:
        return connect(read_only=True)
    except relate.Error as e:
        log(f"Saved graph not usable ({e}); rebuilding it from {DATA_FILE.name}...")
        build()
        return connect(read_only=True)


def memory_graph() -> relate.Connection:
    """A fresh in-memory graph with the dataset loaded (used by the tests)."""
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    conn = relate.connect(":memory:")
    load(conn, data)
    return conn
