"""
The other end of `ai_bridge.py`: a small Model Context Protocol server an AI app starts with `start.py --mcp`.

It reads one JSON message a line and writes one a line, and passes every question to the Deja Vu1 running on this
computer. It speaks the protocol of 28 July 2026, where every request carries its own version, and the ones before it,
which open with an `initialize` handshake (https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning).
"""

import json
import os
import sys

import terminal

MODERN = ("2026-07-28",)
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
VERSION_KEY = "io.modelcontextprotocol/protocolVersion"
INSTRUCTIONS = (
    "Deja Vu1 looks after Snapmaker U1 3D printers. Read with these tools before you answer, and "
    "say what they said. A refusal is final: tell the person what to press in Deja Vu1 instead. "
    "Starting a print always happens there."
)


def _version():
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "VERSION"),
                  encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return "0"


class Server:
    def __init__(self, link):
        self.link = link
        self.info = {"name": "deja-vu1", "title": "Deja Vu1", "version": _version()}

    def answer(self, message):
        """The reply to one message, or None for a notification."""
        if (not isinstance(message, dict) or message.get("jsonrpc") != "2.0"
                or not isinstance(message.get("method"), str)):
            return self.error(
                message.get("id") if isinstance(message, dict) else None, -32600,
                "Not a JSON-RPC 2.0 request")
        if "id" not in message:
            return None
        number, method = message["id"], message["method"]
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
        asked = meta.get(VERSION_KEY)
        if asked is not None and asked not in MODERN:
            return self.error(number, -32022, f"Protocol version {asked} is not supported",
                              {"supported": list(MODERN), "requested": str(asked)})
        modern = asked is not None
        if method == "initialize":
            wanted = params.get("protocolVersion")
            result = {
                "protocolVersion": wanted if wanted in LEGACY else LEGACY[0],
                "capabilities": {"tools": {}}, "serverInfo": self.info, "instructions": INSTRUCTIONS
            }
        elif method == "server/discover":
            result = {
                "supportedVersions": list(MODERN), "capabilities": {"tools": {}},
                "instructions": INSTRUCTIONS, "ttlMs": 0, "cacheScope": "private"
            }
            modern = True
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            try:
                result = {"tools": self.link.ask("/api/ai-bridge/tools")["tools"]}
            except terminal.Refused as exc:
                return self.error(number, -32603, str(exc))
            if modern:
                # the owner can change the switch at any moment
                result.update(ttlMs=0, cacheScope="private")
        elif method == "tools/call":
            if not isinstance(params.get("name"), str):
                return self.error(number, -32602, "tools/call needs the name of a tool")
            result = self.call(params["name"], params.get("arguments"))
        else:
            return self.error(number, -32601, f"Deja Vu1 has no method {method[:80]}")
        if modern:
            result = {
                "resultType": "complete",
                "_meta": {"io.modelcontextprotocol/serverInfo": self.info}, **result
            }
        return {"jsonrpc": "2.0", "id": number, "result": result}

    def call(self, name, args):
        try:
            got = self.link.ask("/api/ai-bridge/call", {"name": name, "arguments": args or {}},
                                timeout=300)
        except terminal.Refused as exc:
            got = {"ok": False, "answer": str(exc)}
        content = [{"type": "text", "text": got["answer"]}]
        if got.get("image"):
            content.append({
                "type": "image", "data": got["image"]["data"], "mimeType": got["image"]["mime"]
            })
        return {"content": content, "isError": not got["ok"]}

    @staticmethod
    def error(number, code, words, data=None):
        return {
            "jsonrpc": "2.0", "id": number,
            "error": {"code": code, "message": words, **({"data": data} if data else {})}
        }


def main(args, ensure=None):
    """Read messages until the app closes the pipe. Only messages ever go to standard output."""
    pipe = sys.stdout.buffer
    # anything the launcher prints goes where the protocol allows words
    sys.stdout = sys.stderr
    link = terminal.Link(demo="--demo" in args)
    try:
        link.raw("/api/health", timeout=4)
    except terminal.Refused:
        if ensure:
            ensure()
    server = Server(link)
    for raw in sys.stdin.buffer:
        if not raw.strip():
            continue
        try:
            reply = server.answer(json.loads(raw.decode("utf-8")))
        except ValueError:
            reply = Server.error(None, -32700, "That line is not JSON")
        if reply is not None:
            pipe.write(json.dumps(reply, ensure_ascii=False).encode("utf-8") + b"\n")
            pipe.flush()
    return 0
