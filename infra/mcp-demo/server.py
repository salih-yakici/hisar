"""Demo MCP sunucusu (yalnızca geliştirme, compose profili dev): "Kurum İK sistemi".

MCP Streamable HTTP taşımasının asgari hali (JSON-RPC 2.0, application/json yanıt), yalnızca stdlib.
Bir okuma aracı (readOnlyHint) ve bir yazma aracı var: yazma araçlarının varsayılan kapalı ve onaysız
çalışmadığını göstermek için (CLAUDE.md kural 5).
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BAKIYE = {"1001": 14, "1002": 20, "1003": 26}
TOOLS = [
    {"name": "izin_bakiyesi", "description": "Personel numarasına göre kalan yıllık izin gününü getirir.",
     "inputSchema": {"type": "object", "properties": {"personel_no": {"type": "string"}},
                     "required": ["personel_no"]},
     "annotations": {"title": "İzin bakiyesi", "readOnlyHint": True}},
    {"name": "izin_talebi_olustur", "description": "Personel adına izin talebi oluşturur.",
     "inputSchema": {"type": "object", "properties": {"personel_no": {"type": "string"},
                                                      "gun": {"type": "integer"}},
                     "required": ["personel_no", "gun"]},
     "annotations": {"title": "İzin talebi oluştur", "readOnlyHint": False, "destructiveHint": False}},
]


def handle(msg: dict) -> dict | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:                                      # bildirim (notifications/initialized)
        return None
    if method == "initialize":
        result = {"protocolVersion": msg.get("params", {}).get("protocolVersion", "2025-03-26"),
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "kurum-ik-demo", "version": "1.0"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name, args = msg["params"]["name"], msg["params"].get("arguments") or {}
        if name == "izin_bakiyesi":
            gun = BAKIYE.get(str(args.get("personel_no")))
            text = f"{args.get('personel_no')} numaralı personelin kalan izni: {gun} gün" if gun is not None \
                else "Personel bulunamadı"
            result = {"content": [{"type": "text", "text": text}], "isError": gun is None}
        elif name == "izin_talebi_olustur":
            result = {"content": [{"type": "text", "text": "Talep oluşturuldu (demo)"}]}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": "Bilinmeyen araç"}}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Yöntem yok"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if self.headers.get("Authorization") != "Bearer demo-anahtar":
            return self._send(401, {"error": "yetkisiz"})
        replies = [r for r in (handle(m) for m in (body if isinstance(body, list) else [body])) if r]
        if not replies:
            self.send_response(202)
            self.end_headers()
            return
        self._send(200, replies if isinstance(body, list) else replies[0])

    def do_GET(self):                                    # SSE akışı sunulmaz
        self.send_response(405)
        self.end_headers()

    def do_DELETE(self):
        self.send_response(200)
        self.end_headers()

    def _send(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):                        # araç girdisi loglanmaz (kural 4)
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
