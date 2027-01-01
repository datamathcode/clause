"""MCP (Model Context Protocol) server for clause, over stdio.

A thin adapter: every tool is the CLI verb, unchanged, returning the same JSON
the CLI already prints (diags/v1, diag/v1, verdict/v1, fix/v1, holes/v1,
reference/v1).
Stdlib only — newline-delimited JSON-RPC 2.0 on stdin/stdout.
"""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout

from . import __version__
from .cli import main as cli_main

LATEST_PROTOCOL = "2025-06-18"
PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")

TOOLS = [
    {
        "name": "clause_check",
        "description": "Check a clause program and, given a request JSON, decide it. "
                       "Returns {exit_code, stdout, stderr}: exit 0 allow, 1 needs_approval, "
                       "2 deny, 3 diagnostics (a diags/v1 JSON envelope of diag/v1 objects on stderr).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string", "description": "path to the .clause program"},
                "request": {"type": "string", "description": "path to the request JSON (optional)"},
                "fix": {"type": "boolean", "description": "apply the machine fixes in place"},
                "dry_run": {"type": "boolean", "description": "with fix: print the fix/v1 plan; write nothing"},
                "format": {"type": "string", "enum": ["json", "text"], "description": "diagnostic format"},
            },
            "required": ["file"],
        },
    },
    {
        "name": "clause_fmt",
        "description": "Canonical-print a clause program, or check/rewrite it (`clause fmt`).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string", "description": "path to the .clause program"},
                "check": {"type": "boolean", "description": "exit 1 when the file is not canonical"},
                "in_place": {"type": "boolean", "description": "rewrite the file to canonical form"},
            },
            "required": ["file"],
        },
    },
    {
        "name": "clause_diff",
        "description": "Compare two clause programs by canonical form (Added/Removed/Changed declarations).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "old": {"type": "string", "description": "path to the older .clause program"},
                "new": {"type": "string", "description": "path to the newer .clause program"},
            },
            "required": ["old", "new"],
        },
    },
    {
        "name": "clause_reference",
        "description": "The language as data: reference/v1 (prelude, builtins, refinements, effects, error codes).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "clause_errors",
        "description": "The diagnostic-code registry: errors/v1 (id, kind, text, fix).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "clause_holes",
        "description": "List typed holes (`_`) and the type each one must have: holes/v1.",
        "inputSchema": {
            "type": "object",
            "properties": {"file": {"type": "string", "description": "path to the .clause program"}},
            "required": ["file"],
        },
    },
    {
        "name": "clause_fill",
        "description": "Put an expression into a hole (h1, h2, ...), re-check, and write the file if it checks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string"},
                "hole": {"type": "string", "description": "hole id, e.g. h1"},
                "expr": {"type": "string", "description": "the clause expression"},
            },
            "required": ["file", "hole", "expr"],
        },
    },
    {
        "name": "clause_migrate",
        "description": "Rewrite a program's `lang` header to a newer grammar version (`clause migrate`).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string"},
                "to": {"type": "integer", "description": "target lang version (default 2)"},
            },
            "required": ["file"],
        },
    },
]

_TOOLS_BY_NAME = {t["name"]: t for t in TOOLS}


def _run_cli(argv: list[str]) -> dict:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = cli_main(argv)
        except SystemExit as exc:  # argparse usage errors
            code = exc.code if isinstance(exc.code, int) else 2
    return {"exit_code": code, "stdout": out.getvalue(), "stderr": err.getvalue()}


def _tool_argv(name: str, args: dict) -> list[str]:
    if name == "clause_check":
        argv = ["check", str(args["file"])]
        if args.get("request"):
            argv.append(str(args["request"]))
        if args.get("format"):
            argv += ["--format", str(args["format"])]
        if args.get("fix"):
            argv.append("--fix")
            if args.get("dry_run"):
                argv.append("--dry-run")
        return argv
    if name == "clause_fmt":
        argv = ["fmt", str(args["file"])]
        if args.get("check"):
            argv.append("--check")
        if args.get("in_place"):
            argv.append("--in-place")
        return argv
    if name == "clause_diff":
        return ["diff", str(args["old"]), str(args["new"])]
    if name == "clause_reference":
        return ["reference", "--json"]
    if name == "clause_errors":
        return ["errors", "--json"]
    if name == "clause_holes":
        return ["holes", str(args["file"]), "--json"]
    if name == "clause_fill":
        return ["fill", str(args["file"]), str(args["hole"]), str(args["expr"])]
    if name == "clause_migrate":
        return ["migrate", str(args["file"]), "--to", str(args.get("to", 2))]
    raise ValueError(f"unknown tool: {name}")


def call_tool(name: str, args: dict) -> dict:
    """Run a tool and wrap its result as an MCP CallToolResult."""
    tool = _TOOLS_BY_NAME[name]
    missing = [k for k in tool["inputSchema"].get("required", []) if k not in args]
    if missing:
        return {"content": [{"type": "text",
                             "text": f"missing required argument(s): {', '.join(missing)}"}],
                "isError": True}
    result = _run_cli(_tool_argv(name, args))
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]}


def _error(mid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def handle(message: dict):
    """Serve one JSON-RPC message; returns the response, or None for a notification."""
    if message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return _error(message.get("id"), -32600, "invalid request")
    method = message["method"]
    mid = message.get("id")
    if mid is None:
        return None  # notification (notifications/initialized, notifications/cancelled, ...)
    if method == "initialize":
        requested = (message.get("params") or {}).get("protocolVersion")
        version = requested if requested in PROTOCOL_VERSIONS else LATEST_PROTOCOL
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "clause", "version": __version__},
        }}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            return _error(mid, -32602, "arguments must be an object")
        if name not in _TOOLS_BY_NAME:
            return _error(mid, -32602, f"unknown tool: {name!r}")
        try:
            result = call_tool(name, args)
        except Exception as exc:  # noqa: BLE001
            return _error(mid, -32603, f"{type(exc).__name__}: {exc}")
        return {"jsonrpc": "2.0", "id": mid, "result": result}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"resources": []}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"prompts": []}}
    return _error(mid, -32601, f"method not found: {method}")


def serve(instream, outstream) -> int:
    """Read JSON-RPC messages line by line until `instream` ends."""
    for line in instream:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            response = _error(None, -32700, "parse error")
        else:
            if not isinstance(message, dict):
                response = _error(None, -32600, "invalid request")
            else:
                response = handle(message)
        if response is not None:
            outstream.write(json.dumps(response, ensure_ascii=False) + "\n")
            outstream.flush()
    return 0


def main() -> int:
    return serve(sys.stdin, sys.stdout)


if __name__ == "__main__":
    raise SystemExit(main())
