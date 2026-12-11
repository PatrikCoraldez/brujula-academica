"""Tests run against a real Relate graph (in memory). Run: python -m unittest -v"""
import io
import json
import unittest

from brujula import advisor, graph, mcp_server


class AdvisorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = graph.memory_graph()

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_graph_loaded(self):
        s = graph.stats(self.conn)
        self.assertEqual(s["nodes"]["Course"], 32)
        self.assertEqual(s["relationships"]["REQUIRES"], 41)

    def test_available_respects_prerequisites(self):
        codes = {r["code"] for r in advisor.available(self.conn, "Ana")}
        self.assertIn("PRG401", codes)          # needs PRG301: passed
        self.assertNotIn("GRA501", codes)       # needs PRG401 + DB401: pending
        self.assertNotIn("PRG301", codes)       # already passed

    def test_plan_is_layered_by_longest_chain(self):
        plan = advisor.plan(self.conn, "Ana", "AI801")
        self.assertEqual([p["term"] for p in plan], [1, 2, 3])
        self.assertEqual(plan[-1]["courses"], ["AI801 AI Agents and Knowledge Graphs"])
        first = {c.split()[0] for c in plan[0]["courses"]}
        self.assertEqual(first, {"PRG401", "DB401", "MAT301"})

    def test_bottleneck_is_intro_programming(self):
        self.assertEqual(advisor.bottlenecks(self.conn, 1)[0]["code"], "PRG101")

    def test_role_gap_picks_cheapest_course(self):
        gap = {r["skill"]: r["best"]["code"] for r in advisor.role_gap(self.conn, "Ana", "AI Agent Engineer")}
        self.assertEqual(gap["Machine Learning"], "DS501")   # 2 pending vs ML701's 5

    def test_read_cypher_refuses_writes(self):
        with self.assertRaises(advisor.WriteRefused):
            advisor.read_cypher(self.conn, "CREATE (:Hacker)")
        self.assertEqual(advisor.read_cypher(self.conn, "MATCH (h:Hacker) RETURN count(h) AS n")[0]["n"], 0)

    def test_mcp_round_trip(self):
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "plan_route", "arguments": {"student": "Ana", "course": "ai801"}}},
        ]
        replies = [mcp_server.handle(self.conn, m) for m in msgs]
        self.assertIsNone(replies[1])
        self.assertIn("plan_route", [t["name"] for t in replies[2]["result"]["tools"]])
        plan = json.loads(replies[3]["result"]["content"][0]["text"])
        self.assertEqual(len(plan), 3)


if __name__ == "__main__":
    unittest.main()
