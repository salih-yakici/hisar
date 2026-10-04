"""MCP Streamable HTTP yanıtı (JSON ya da SSE) → JSON-RPC sonucu. portal-api ve agent-service ortak (ADR-021)."""
from __future__ import annotations

import json

PROTOCOL_VERSION = "2025-03-26"


def initialize_message(client_name: str = "hisar") -> dict:
    return {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                       "clientInfo": {"name": client_name, "version": "1"}}}


def rpc_result(text: str) -> dict:
    """Sonuç nesnesi; hata ya da biçimsiz yanıt → ValueError."""
    payload = next((line[5:].strip() for line in text.splitlines() if line.startswith("data:")), text)
    body = json.loads(payload)
    if not isinstance(body, dict) or "error" in body or not isinstance(body.get("result"), dict):
        raise ValueError("MCP yanıtı hata ya da biçimsiz")
    return body["result"]
