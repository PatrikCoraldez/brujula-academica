"""A tiny MCP server (stdio, JSON-RPC 2.0) that gives AI agents domain tools
backed by the embedded Relate graph.

No extra dependencies: the protocol is a few JSON messages, one per line.
Register it in any MCP client (Claude Desktop, Claude Code, Cursor...) with:

    {"mcpServers": {"brujula": {"command": "python", "args": ["-m", "brujula", "mcp"],
                                "cwd": "<path to this repo>"}}}

Relate also ships a *generic* MCP server (`relate serve --mcp stdio`) with
get_schema / read_cypher / write_cypher. This one adds advisor-level tools so
the agent asks "what should Ana take next?" instead of writing Cypher, while
still offering read-only Cypher for anything else.
"""
from __future__ import annotations

import json
import sys
import traceback

from . import advisor, graph

PROTOCOL = "2024-11-05"

TOOLS = [
    {
        "name": "list_students_and_roles",
        "description": "List the students and job roles known in the graph. Call this first.",
        "inputSchema": {"type": "object", "properties": {}},
        "fn": lambda c, a: {"students": advisor.students(c), "roles": advisor.roles(c)},
    },
    {
        "name": "available_courses",
        "description": "Courses a student can enroll in now (all prerequisites passed), ranked by how many later courses each unlocks.",
        "inputSchema": {"type": "object", "properties": {"student": {"type": "string"}}, "required": ["student"]},
        "fn": lambda c, a: advisor.available(c, a["student"]),
    },
    {
        "name": "plan_route",
        "description": "Fastest term-by-term plan for a student to reach a target course code (e.g. AI801).",
        "inputSchema": {"type": "object", "properties": {"student": {"type": "string"}, "course": {"type": "string"}},
                        "required": ["student", "course"]},
        "fn": lambda c, a: advisor.plan(c, a["student"], a["course"].upper()),
    },
    {
        "name": "why_blocked",
        "description": "Every prerequisite chain behind a course, each course marked [ok] or [pending] for the student.",
        "inputSchema": {"type": "object", "properties": {"student": {"type": "string"}, "course": {"type": "string"}},
                        "required": ["student", "course"]},
        "fn": lambda c, a: advisor.why_blocked(c, a["student"], a["course"].upper()),
    },
    {
        "name": "career_fit",
        "description": "Percentage of skills each job role needs that the student already has, and what is missing.",
        "inputSchema": {"type": "object", "properties": {"student": {"type": "string"}}, "required": ["student"]},
        "fn": lambda c, a: advisor.role_fit(c, a["student"]),
    },
    {
        "name": "skill_gap",
        "description": "For one job role: each missing skill and the cheapest course that teaches it (cost = pending courses incl. prerequisites).",
        "inputSchema": {"type": "object", "properties": {"student": {"type": "string"}, "role": {"type": "string"}},
                        "required": ["student", "role"]},
        "fn": lambda c, a: advisor.role_gap(c, a["student"], a["role"]),
    },
    {
        "name": "bottleneck_courses",
        "description": "Courses that block the largest part of the curriculum if failed.",
        "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 5}}},
        "fn": lambda c, a: advisor.bottlenecks(c, int(a.get("limit", 5))),
    },
    {
        "name": "find_tutors",
        "description": "Classmates who already passed a course, ranked by courses in common with the student.",
        "inputSchema": {"type": "object", "properties": {"student": {"type": "string"}, "course": {"type": "string"}},
                        "required": ["student", "course"]},
        "fn": lambda c, a: advisor.tutors(c, a["student"], a["course"].upper()),
    },
    {
        "name": "read_cypher",
        "description": ("Run a READ-ONLY Cypher query on the graph. Schema: (:Student {name})-[:PASSED]->"
                        "(:Course {code,name,credits,cycle}); (:Course)-[:REQUIRES]->(:Course); "
                        "(:Course)-[:TEACHES]->(:Skill {name}); (:Role {name})-[:NEEDS]->(:Skill). "
                        "Writes are refused."),
        "inputSchema": {"type": "object", "properties": {"statement": {"type": "string"},
                                                         "parameters": {"type": "object"}},
                        "required": ["statement"]},
        "fn": lambda c, a: advisor.read_cypher(c, a["statement"], a.get("parameters")),
    },
]
BY_NAME = {t["name"]: t for t in TOOLS}


def handle(conn, msg: dict) -> dict | None:
    """Answer one JSON-RPC message. Returns None for notifications."""
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:  # notification (e.g. notifications/initialized)
        return None

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    if method == "initialize":
        return ok({
            "protocolVersion": msg.get("params", {}).get("protocolVersion", PROTOCOL),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "brujula-academica", "version": "1.0.0"},
        })
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{k: v for k, v in t.items() if k != "fn"} for t in TOOLS]})
    if method == "tools/call":
        params = msg.get("params", {})
        tool = BY_NAME.get(params.get("name"))
        if tool is None:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {params.get('name')}"}}
        try:
            data = tool["fn"](conn, params.get("arguments") or {})
            text, is_error = json.dumps(data, ensure_ascii=False, default=str), False
        except Exception as e:  # report to the agent, keep serving
            text, is_error = f"{type(e).__name__}: {e}", True
        return ok({"content": [{"type": "text", "text": text}], "isError": is_error})
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}


def serve(stdin=None, stdout=None) -> None:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    # stdout is reserved for JSON-RPC, so log to stderr only.
    conn = graph.open_saved(log=lambda m: print(m, file=sys.stderr))
    print(f"brujula MCP server ready on stdio (graph: {graph.DEFAULT_DB})", file=sys.stderr)
    try:
        for line in stdin:
            line = line.strip()
            if not line:
                continue
            try:
                reply = handle(conn, json.loads(line))
            except Exception:
                traceback.print_exc(file=sys.stderr)
                reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
            if reply is not None:
                stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
                stdout.flush()
    finally:
        conn.close()
