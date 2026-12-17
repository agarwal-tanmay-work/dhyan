"""Dhyan as tools for any AI agent, over the Model Context Protocol (MCP), on standard input and output.

    cd src
    python -m dhyan.mcp

Add it to an MCP client (Claude Desktop, Claude Code, or your own agent) as a stdio server with
that command. It offers three tools:

  listen_to_call   the turns of a call -> signals, strain and the route for the agent
  check_reply      an English reply and its translation -> what was dropped or changed
  list_routes      every route Dhyan can choose, with its steps

The tools call Param 2 Embedding with BHARATGEN_API_KEY from the environment or .env. Nothing
else runs a model: the agent that calls these tools is the client's own, outside Dhyan.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhyan.listen import Turn, as_dict, listen  # noqa: E402
from dhyan.reply import check_reply  # noqa: E402
from dhyan.routes import ROUTES  # noqa: E402
from tulya import param2  # noqa: E402

ANCHORS = Path(__file__).resolve().parents[1] / "data" / "dhyan" / "anchors.npz"

TOOLS = [
    {"name": "listen_to_call", "description": "Read a call between a caller and an AI agent, in any Indian language or Hinglish. Returns, for every turn, the caller's feelings and needs (anger, sadness, fear, distress, confusion, wants a person, urgency, abuse, repeating), the strain built up over the call, and the route the agent should take next with its steps.",
     "inputSchema": {"type": "object", "required": ["turns"], "properties": {
         "turns": {"type": "array", "items": {"type": "object", "required": ["speaker", "text"], "properties": {
             "speaker": {"type": "string", "enum": ["caller", "agent"]}, "text": {"type": "string"}, "language": {"type": "string"}}}},
         "topics": {"type": "object", "description": "Optional: topic name -> a few example phrases, for routing", "additionalProperties": {"type": "array", "items": {"type": "string"}}}}}},
    {"name": "check_reply", "description": "Before speaking a translated reply: check that it keeps every point and every number of the English reply.",
     "inputSchema": {"type": "object", "required": ["english", "translated"], "properties": {
         "english": {"type": "string"}, "translated": {"type": "string"}, "language": {"type": "string"}}}},
    {"name": "list_routes", "description": "Every route Dhyan can choose, with the action and the steps.", "inputSchema": {"type": "object", "properties": {}}},
]


def call(name: str, args: dict) -> dict:
    if name == "listen_to_call":
        heard = listen([Turn(t["speaker"], t["text"], t.get("language", "")) for t in args["turns"]], args.get("topics"))
        return {"turns": [as_dict(h) for h in heard]}
    if name == "check_reply":
        return check_reply(args["english"], args["translated"], args.get("language", ""))
    if name == "list_routes":
        return {k: {"name": r.name, "action": r.action, "to": r.to, "steps": list(r.steps)} for k, r in ROUTES.items()}
    raise ValueError(f"No tool named {name}")


def answer(message: dict) -> dict | None:
    method, ident = message.get("method"), message.get("id")
    if ident is None:                      # a notification needs no answer
        return None
    if method == "initialize":
        result = {"protocolVersion": message.get("params", {}).get("protocolVersion", "2025-06-18"),
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "dhyan", "version": "1.0"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = message.get("params", {})
        try:
            found = call(params.get("name", ""), params.get("arguments", {}) or {})
            result = {"content": [{"type": "text", "text": json.dumps(found, ensure_ascii=False)}]}
        except (KeyError, ValueError, param2.ModelUnavailable) as problem:
            text = problem.reason if isinstance(problem, param2.ModelUnavailable) else str(problem)
            result = {"content": [{"type": "text", "text": text}], "isError": True}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"Unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def main() -> None:
    if ANCHORS.exists():
        param2.cache.preload(ANCHORS)
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = answer(json.loads(line))
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Not JSON"}}
        if reply is not None:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
