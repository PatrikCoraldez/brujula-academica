"""Command line for Brújula Académica.

    python -m brujula build                      # (re)create graph/brujula from data/
    python -m brujula demo                       # guided tour, good for the video
    python -m brujula available Ana
    python -m brujula plan Ana AI801
    python -m brujula why Ana AI801
    python -m brujula careers Ana
    python -m brujula gap Ana "AI Agent Engineer"
    python -m brujula bottlenecks
    python -m brujula tutors Ana PRG401
    python -m brujula cypher "MATCH (c:Course) RETURN c.code, c.name LIMIT 5"
    python -m brujula viz                        # writes out/graph.html
    python -m brujula mcp                        # MCP server (stdio) for AI agents
"""
from __future__ import annotations

import argparse
import json
import sys

from . import advisor, graph

# Windows consoles default to cp1252; make accents and symbols print safely.
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

BOLD, DIM, GREEN, YELLOW, CYAN, RESET = "\033[1m", "\033[2m", "\033[32m", "\033[33m", "\033[36m", "\033[0m"
if not sys.stdout.isatty():
    BOLD = DIM = GREEN = YELLOW = CYAN = RESET = ""


def h(title: str) -> None:
    print(f"\n{BOLD}{CYAN}== {title} =={RESET}")


def bar(pct: int, width: int = 20) -> str:
    full = round(width * pct / 100)
    return f"{GREEN}{'#' * full}{RESET}{DIM}{'.' * (width - full)}{RESET}"


def need_student(conn, name: str) -> None:
    if advisor.student(conn, name) is None:
        sys.exit(f"Unknown student '{name}'. Known: {', '.join(advisor.students(conn))}")


# --- commands -----------------------------------------------------------------

def cmd_build(args) -> None:
    s = graph.build()
    h("Graph built with Relate")
    print(f"Store: {graph.DEFAULT_DB}  (readable snapshot: graph.json)")
    for k, v in s["nodes"].items():
        print(f"  (:{k}) x {v}")
    for k, v in s["relationships"].items():
        print(f"  -[:{k}]-> x {v}")


def cmd_available(conn, name: str) -> None:
    need_student(conn, name)
    st = advisor.student(conn, name)
    h(f"{name}: {st['passed']} courses passed, {st['credits']} credits")
    print("You can enroll now in (sorted by how much of the curriculum each one unlocks):")
    for r in advisor.available(conn, name):
        print(f"  {BOLD}{r['code']:<7}{RESET}{r['name']:<36} {r['credits']} cr   unlocks {YELLOW}{r['unlocks']:>2}{RESET} later courses")


def cmd_plan(conn, name: str, target: str) -> None:
    need_student(conn, name)
    rows = advisor.plan(conn, name, target)
    h(f"Fastest route for {name} to {target}")
    if not rows:
        print(f"  {GREEN}{name} already passed {target} (or it does not exist).{RESET}")
        return
    for r in rows:
        print(f"  {BOLD}Term {r['term']}{RESET} ({r['credits']} cr): " + ", ".join(r["courses"]))
    print(f"{DIM}  Minimum {len(rows)} term(s): the longest chain of pending prerequisites.{RESET}")


def cmd_why(conn, name: str, target: str) -> None:
    need_student(conn, name)
    h(f"Prerequisite chains behind {target} for {name}")
    for chain in advisor.why_blocked(conn, name, target):
        parts = [
            (f"{GREEN}{c}{RESET}" if c.endswith("[ok]") else f"{YELLOW}{c}{RESET}") for c in chain
        ]
        print("  " + " -> ".join(parts))


def cmd_careers(conn, name: str) -> None:
    need_student(conn, name)
    h(f"How close is {name} to each job role (skills from passed courses)")
    for r in advisor.role_fit(conn, name):
        missing = ", ".join(r["missing"]) or "nothing!"
        print(f"  {r['role']:<20} {bar(r['percent'])} {r['percent']:>3}%   missing: {DIM}{missing}{RESET}")


def cmd_gap(conn, name: str, role: str) -> None:
    need_student(conn, name)
    if role not in advisor.roles(conn):
        sys.exit(f"Unknown role '{role}'. Known: {', '.join(advisor.roles(conn))}")
    article = "an" if role[0].upper() in "AEIOU" else "a"
    h(f"What {name} needs to become {article} {role}")
    rows = advisor.role_gap(conn, name, role)
    if not rows:
        print(f"  {GREEN}All required skills are covered.{RESET}")
    for r in rows:
        b = r["best"]
        print(f"  {r['skill']:<18} -> take {BOLD}{b['code']}{RESET} {b['name']} "
              f"({b['cost']} pending course(s) incl. prerequisites)")


def cmd_bottlenecks(conn, limit: int) -> None:
    h("Bottleneck courses (failing one blocks the most of the curriculum)")
    for r in advisor.bottlenecks(conn, limit):
        print(f"  {BOLD}{r['code']:<7}{RESET}{r['name']:<36} blocks {YELLOW}{r['unlocks']:>2}{RESET} courses")


def cmd_tutors(conn, name: str, course: str) -> None:
    need_student(conn, name)
    h(f"Classmates who passed {course} and could help {name}")
    rows = advisor.tutors(conn, name, course)
    if not rows:
        print("  Nobody yet.")
    for r in rows:
        print(f"  {r['tutor']:<10} ({r['courses_in_common']} courses in common)")


def cmd_cypher(conn, statement: str) -> None:
    try:
        rows = advisor.read_cypher(conn, statement)
    except advisor.WriteRefused as e:
        sys.exit(f"Refused: {e}")
    print(json.dumps(rows, indent=2, ensure_ascii=False, default=str))


def cmd_demo(conn) -> None:
    print(f"{BOLD}Brújula Académica{RESET} - a study-path advisor on an embedded Relate graph")
    print(f"{DIM}Graph: {graph.DEFAULT_DB}{RESET}")
    cmd_available(conn, "Ana")
    cmd_plan(conn, "Ana", "AI801")
    cmd_why(conn, "Ana", "AI801")
    cmd_careers(conn, "Ana")
    cmd_gap(conn, "Ana", "AI Agent Engineer")
    cmd_bottlenecks(conn, 5)
    cmd_tutors(conn, "Ana", "PRG401")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="brujula", description="Study-path advisor on a Relate graph")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="(re)create the graph from data/curriculum.json")
    sub.add_parser("demo", help="guided tour of every feature")
    a = sub.add_parser("available", help="courses a student can take now"); a.add_argument("student")
    a = sub.add_parser("plan", help="term-by-term route to a course"); a.add_argument("student"); a.add_argument("course")
    a = sub.add_parser("why", help="prerequisite chains behind a course"); a.add_argument("student"); a.add_argument("course")
    a = sub.add_parser("careers", help="fit with every job role"); a.add_argument("student")
    a = sub.add_parser("gap", help="skills missing for one role"); a.add_argument("student"); a.add_argument("role")
    a = sub.add_parser("bottlenecks", help="courses that block the most"); a.add_argument("--limit", type=int, default=5)
    a = sub.add_parser("tutors", help="classmates who passed a course"); a.add_argument("student"); a.add_argument("course")
    a = sub.add_parser("cypher", help="run a read-only Cypher query"); a.add_argument("statement")
    sub.add_parser("viz", help="write out/graph.html")
    sub.add_parser("mcp", help="serve the graph to AI agents over MCP (stdio)")
    args = p.parse_args(argv)

    if args.cmd == "build":
        return cmd_build(args)
    if args.cmd == "mcp":
        from . import mcp_server
        return mcp_server.serve()

    conn = graph.open_saved(log=lambda m: print(m, file=sys.stderr))
    try:
        if args.cmd == "demo": cmd_demo(conn)
        elif args.cmd == "available": cmd_available(conn, args.student)
        elif args.cmd == "plan": cmd_plan(conn, args.student, args.course.upper())
        elif args.cmd == "why": cmd_why(conn, args.student, args.course.upper())
        elif args.cmd == "careers": cmd_careers(conn, args.student)
        elif args.cmd == "gap": cmd_gap(conn, args.student, args.role)
        elif args.cmd == "bottlenecks": cmd_bottlenecks(conn, args.limit)
        elif args.cmd == "tutors": cmd_tutors(conn, args.student, args.course.upper())
        elif args.cmd == "cypher": cmd_cypher(conn, args.statement)
        elif args.cmd == "viz":
            from . import viz
            out = viz.write(conn)
            print(f"Wrote {out} - open it in any browser (works offline).")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
