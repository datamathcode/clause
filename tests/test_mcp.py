"""MCP stdio server: handshake, tool listing, tool calls."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

from support import EXAMPLES, ROOT

from clause.mcp import LATEST_PROTOCOL, serve

ALL_TOOLS = ["clause_check", "clause_fmt", "clause_diff", "clause_reference",
             "clause_errors", "clause_holes", "clause_fill", "clause_migrate"]


def rpc(method, params=None, mid=1):
    msg = {"jsonrpc": "2.0", "id": mid, "method": method}
    if params is not None:
        msg["params"] = params
    return msg


def exchange(*messages):
    lines = "\n".join(json.dumps(m) for m in messages) + "\n"
    out = io.StringIO()
    serve(io.StringIO(lines), out)
    return [json.loads(line) for line in out.getvalue().splitlines()]


def call(name, arguments):
    return exchange(rpc("tools/call", {"name": name, "arguments": arguments}, 9))[0]["result"]


def payload(result):
    return json.loads(result["content"][0]["text"])


class TestMcp(unittest.TestCase):
    def _write(self, text):
        fh = tempfile.NamedTemporaryFile("w", suffix=".clause", delete=False)
        fh.write(text)
        fh.close()
        return fh.name

    def test_initialize_negotiates_the_clients_version(self):
        [resp] = exchange(rpc("initialize", {"protocolVersion": "2025-03-26"}))
        self.assertEqual(resp["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(resp["result"]["serverInfo"]["name"], "clause")
        self.assertIn("tools", resp["result"]["capabilities"])

    def test_initialize_unknown_version_falls_back(self):
        [resp] = exchange(rpc("initialize", {"protocolVersion": "1999-01-01"}))
        self.assertEqual(resp["result"]["protocolVersion"], LATEST_PROTOCOL)

    def test_tools_list(self):
        [resp] = exchange(rpc("tools/list"))
        names = [t["name"] for t in resp["result"]["tools"]]
        self.assertEqual(names, ALL_TOOLS)
        for t in resp["result"]["tools"]:
            self.assertEqual(t["inputSchema"]["type"], "object")
            self.assertTrue(t["description"])

    def test_reference_tool(self):
        p = payload(call("clause_reference", {}))
        self.assertEqual(p["exit_code"], 0)
        self.assertEqual(json.loads(p["stdout"])["schema"], "reference/v1")

    def test_errors_tool(self):
        p = payload(call("clause_errors", {}))
        self.assertEqual(p["exit_code"], 0)
        self.assertEqual(json.loads(p["stdout"])["schema"], "errors/v1")

    def test_check_tool_with_request(self):
        p = payload(call("clause_check", {"file": os.path.join(EXAMPLES, "has-sop-001.clause"),
                                          "request": os.path.join(EXAMPLES, "request-allow.json")}))
        self.assertEqual(p["exit_code"], 0)
        self.assertEqual(json.loads(p["stdout"])["verdict"], "allow")

    def test_check_tool_reports_needs_approval(self):
        p = payload(call("clause_check", {"file": os.path.join(EXAMPLES, "change-approval.clause"),
                                          "request": os.path.join(EXAMPLES, "request-change-pending.json")}))
        self.assertEqual(p["exit_code"], 1)
        self.assertEqual(json.loads(p["stdout"])["verdict"], "needs_approval")

    def test_check_tool_compile_error_is_exit_3(self):
        path = self._write("lang 1\nprogram t\nrecord R { f: Txet }\n"
                           "export rule decide(r: R): Verdict = Allow;\n")
        try:
            p = payload(call("clause_check", {"file": path}))
            self.assertEqual(p["exit_code"], 3)
            self.assertIn("E2003", p["stderr"])
        finally:
            os.unlink(path)

    def test_check_tool_fix_and_dry_run(self):
        path = self._write("lang 1\nprogram t\nrecord R { f: Txet }\n"
                           "export rule decide(r: R): Verdict = Allow;\n")
        try:
            p = payload(call("clause_check", {"file": path, "fix": True, "dry_run": True}))
            self.assertEqual(p["exit_code"], 0)
            self.assertEqual(json.loads(p["stdout"])["schema"], "fix/v1")
            with open(path, encoding="utf-8") as fh:
                self.assertIn("Txet", fh.read())  # dry run wrote nothing
            p = payload(call("clause_check", {"file": path, "fix": True}))
            self.assertEqual(p["exit_code"], 0)
            with open(path, encoding="utf-8") as fh:
                self.assertIn("f: Text", fh.read())
        finally:
            os.unlink(path)

    def test_holes_and_fill_tools(self):
        path = self._write("lang 1\nprogram t\nrecord R { n: Int }\n"
                           "export rule decide(r: R): Verdict =\n"
                           "  if _ then Allow else Allow;\n")
        try:
            p = payload(call("clause_holes", {"file": path}))
            self.assertEqual(p["exit_code"], 0)
            doc = json.loads(p["stdout"])
            self.assertEqual(doc["schema"], "holes/v1")
            self.assertEqual(doc["holes"][0]["id"], "h1")
            p = payload(call("clause_fill", {"file": path, "hole": "h1", "expr": "r.n > 0"}))
            self.assertEqual(p["exit_code"], 0)
            with open(path, encoding="utf-8") as fh:
                self.assertIn("r.n > 0", fh.read())
        finally:
            os.unlink(path)

    def test_fmt_tool(self):
        path = self._write("lang 1\nprogram t\nrecord R { f: Text, }\n"
                           "export rule decide(r: R): Verdict = Allow;\n")
        try:
            p = payload(call("clause_fmt", {"file": path, "check": True}))
            self.assertEqual(p["exit_code"], 1)
            p = payload(call("clause_fmt", {"file": path}))
            self.assertEqual(p["exit_code"], 0)
            self.assertIn("f: Text\n", p["stdout"])
        finally:
            os.unlink(path)

    def test_diff_tool(self):
        ex = os.path.join(EXAMPLES, "has-sop-001.clause")
        p = payload(call("clause_diff", {"old": ex, "new": ex}))
        self.assertEqual(p["exit_code"], 0)
        self.assertIn("No semantic differences", p["stdout"])

    def test_migrate_tool_if_lang1_needs_approval(self):
        path = self._write("lang 1\nprogram t\nrecord R { n: Int }\n"
                           "export rule decide(r: R): Verdict =\n"
                           "  NeedsApproval { reason: Reason { clause: \"n\", text: \"t\", evidence: [] } };\n")
        try:
            p = payload(call("clause_migrate", {"file": path, "to": 2}))
            self.assertEqual(p["exit_code"], 0, p)
            with open(path, encoding="utf-8") as fh:
                body = fh.read()
            self.assertIn("lang 2", body)
            self.assertIn("[approval]", body)
        finally:
            os.unlink(path)

    def test_unknown_tool_is_a_protocol_error(self):
        [resp] = exchange(rpc("tools/call", {"name": "nope", "arguments": {}}, 9))
        self.assertEqual(resp["error"]["code"], -32602)

    def test_missing_argument_is_a_tool_error(self):
        result = call("clause_check", {})
        self.assertTrue(result.get("isError"))

    def test_notifications_have_no_response(self):
        resps = exchange({"jsonrpc": "2.0", "method": "notifications/initialized"},
                         rpc("ping", mid=2))
        self.assertEqual([r["id"] for r in resps], [2])
        self.assertEqual(resps[0]["result"], {})

    def test_parse_error_and_method_not_found(self):
        out = io.StringIO()
        serve(io.StringIO("not json\n"), out)
        self.assertEqual(json.loads(out.getvalue())["error"]["code"], -32700)
        [resp] = exchange(rpc("nope/method", mid=3))
        self.assertEqual(resp["error"]["code"], -32601)

    def test_subprocess_round_trip_over_a_real_pipe(self):
        msgs = [rpc("initialize", {"protocolVersion": LATEST_PROTOCOL}),
                rpc("tools/list", mid=2)]
        inp = "".join(json.dumps(m) + "\n" for m in msgs)
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
        p = subprocess.run([sys.executable, "-m", "clause.mcp"], input=inp,
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        responses = [json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual(len(responses), 2)
        self.assertEqual(responses[1]["result"]["tools"][0]["name"], "clause_check")

    def test_clause_mcp_subcommand_serves_the_same_way(self):
        inp = json.dumps(rpc("tools/list")) + "\n"
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
        p = subprocess.run([sys.executable, "-m", "clause.cli", "mcp"], input=inp,
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        resp = json.loads(p.stdout.splitlines()[0])
        self.assertEqual([t["name"] for t in resp["result"]["tools"]], ALL_TOOLS)


if __name__ == "__main__":
    unittest.main()
