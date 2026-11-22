"""Demo MCP sunucusu (yalnızca geliştirme, compose profili dev): "Kurum İK sistemi".

MCP Streamable HTTP taşımasının asgari hali (JSON-RPC 2.0, application/json yanıt), yalnızca stdlib.
Bir okuma aracı (readOnlyHint) ve bir yazma aracı var: yazma araçlarının varsayılan kapalı ve onaysız
çalışmadığını göstermek için (ANAYASA §7.8).

REST demo (ADR-051, yalnızca geliştirme): /rest/openapi.json (kimliksiz), GET /rest/izin/{no}, POST /rest/talepler,
DELETE /rest/talepler/{id} — `X-API-Key: demo-anahtar`. API bağlantısı köprüsünün (api-bridge) canlı denemesi için.

Webhook alıcısı (ADR-048, yalnızca geliştirme): POST /webhook gelen olayları bellekte tutar (son 50; gövde, olay,
imza başlığı); GET /webhook/log listeler. /webhook/fail?n=K ilk K isteği 500 ile reddeder (yeniden deneme denemesi).
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BAKIYE = {"1001": 14, "1002": 20, "1003": 26}
GENIS = [  # /genis: çok araçlı kurum (ADR-048 canlı denemesi), salt okunur sentetik araçlar
    ('musteri_ara', 'Müşteri adı, vergi numarası ya da şehre göre müşteri kaydı arar.'),
    ('musteri_detay', 'Müşterinin iletişim bilgilerini, segmentini ve temsilcisini getirir.'),
    ('firsat_listele', 'Satış fırsatlarını aşama ve tutara göre listeler.'),
    ('firsat_olustur', 'Müşteri için yeni satış fırsatı açar.'),
    ('teklif_olustur', 'Fırsata bağlı fiyat teklifi hazırlar.'),
    ('gorusme_notu_ekle', 'Müşteri görüşmesine not ekler.'),
    ('satis_hedefi', 'Temsilcinin dönemlik satış hedefini ve gerçekleşmeyi getirir.'),
    ('musteri_sikayetleri', 'Müşterinin açık şikayet ve destek kayıtlarını listeler.'),
    ('kampanya_listele', 'Aktif pazarlama kampanyalarını listeler.'),
    ('fatura_ara', 'Fatura numarası, cari ya da tarih aralığına göre fatura arar.'),
    ('fatura_detay', 'Faturanın kalemlerini, KDV ve ödeme durumunu getirir.'),
    ('cari_bakiye', 'Cari hesabın borç / alacak bakiyesini getirir.'),
    ('odeme_plani', 'Tedarikçi ödemelerinin vade planını listeler.'),
    ('masraf_raporu', 'Departman masraflarını kalem ve aya göre raporlar.'),
    ('butce_gerceklesme', 'Bütçe ile gerçekleşen harcamayı karşılaştırır.'),
    ('doviz_kuru', 'Güncel ve geçmiş döviz kurlarını getirir.'),
    ('masraf_beyani_olustur', 'Personel adına masraf beyanı oluşturur.'),
    ('gelir_tablosu', 'Dönemlik gelir tablosunu getirir.'),
    ('stok_sorgula', 'Ürün koduna göre depolardaki stok miktarını getirir.'),
    ('urun_ara', 'Ürün adı ya da barkoda göre ürün kartı arar.'),
    ('siparis_durumu', 'Müşteri siparişinin sevkiyat ve teslim durumunu getirir.'),
    ('sevkiyat_planla', 'Sipariş için sevkiyat planı oluşturur.'),
    ('depo_transferi', 'Depolar arası ürün transferi başlatır.'),
    ('kritik_stok_listesi', 'Minimum seviyenin altına düşen ürünleri listeler.'),
    ('sayim_sonuclari', 'Son stok sayımının farklarını listeler.'),
    ('tedarikci_teslim_suresi', 'Tedarikçinin ortalama teslim sürelerini getirir.'),
    ('iade_kaydi_olustur', 'Müşteri iadesi için iade kaydı açar.'),
    ('talep_ara', 'Destek taleplerini durum, öncelik ya da müşteriye göre arar.'),
    ('talep_detay', 'Destek talebinin geçmişini ve yanıtlarını getirir.'),
    ('talep_olustur', 'Yeni destek talebi açar.'),
]
GENIS_TOOLS = [{"name": n, "description": d, "annotations": {"title": n, "readOnlyHint": True},
                "inputSchema": {"type": "object", "properties": {"sorgu": {"type": "string"}}}} for n, d in GENIS]
HOOKS: list[dict] = []
TALEPLER: list[dict] = []
REST_SPEC = {
    "openapi": "3.0.3", "info": {"title": "Kurum İK REST (demo)", "version": "1.0"},
    "servers": [{"url": "http://mcp-demo:8000/rest"}],
    "paths": {
        "/izin/{personel_no}": {"get": {
            "operationId": "izinBakiyesi",
            "summary": "Personel numarasına göre kalan yıllık izin gününü getirir",
            "parameters": [{"name": "personel_no", "in": "path", "required": True, "schema": {"type": "string"}}],
            "responses": {"200": {"description": "Bakiye"}}}},
        "/talepler": {"post": {
            "operationId": "izinTalebiOlustur",
            "summary": "Personel adına izin talebi oluşturur; personel numarası ve gün sayısıyla",
            "requestBody": {"required": True, "content": {"application/json": {"schema": {
                "type": "object", "required": ["personel_no", "gun"],
                "properties": {"personel_no": {"type": "string"}, "gun": {"type": "integer"}}}}}},
            "responses": {"201": {"description": "Oluşturuldu"}}}},
        "/talepler/{id}": {"delete": {
            "operationId": "talepSil", "summary": "İzin talebini siler",
            "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}],
            "responses": {"204": {"description": "Silindi"}}}},
    },
}
FAIL = {"left": 0}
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


def handle(msg: dict, genis: bool = False) -> dict | None:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:                                      # bildirim (notifications/initialized)
        return None
    if method == "initialize":
        result = {"protocolVersion": msg.get("params", {}).get("protocolVersion", "2025-03-26"),
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "kurum-ik-demo", "version": "1.0"}}
    elif method == "tools/list":
        result = {"tools": GENIS_TOOLS if genis else TOOLS}
    elif method == "tools/call":
        name, args = msg["params"]["name"], msg["params"].get("arguments") or {}
        if genis:
            result = {"content": [{"type": "text", "text": f"{name}: demo sonuç ({args.get('sorgu', '')})"}]}
        elif name == "izin_bakiyesi":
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
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path.startswith("/webhook"):
            return self._webhook(raw)
        if self.path.startswith("/rest/"):
            return self._rest("POST", raw)
        body = json.loads(raw or b"{}")
        if self.headers.get("Authorization") != "Bearer demo-anahtar":
            return self._send(401, {"error": "yetkisiz"})
        genis = self.path.startswith("/genis")
        replies = [r for r in (handle(m, genis) for m in (body if isinstance(body, list) else [body])) if r]
        if not replies:
            self.send_response(202)
            self.end_headers()
            return
        self._send(200, replies if isinstance(body, list) else replies[0])

    def do_GET(self):                                    # SSE akışı sunulmaz
        if self.path == "/webhook/log":
            return self._send(200, HOOKS)
        if self.path.startswith("/rest/"):
            return self._rest("GET", b"")
        self.send_response(405)
        self.end_headers()

    def _webhook(self, raw: bytes):
        if self.path.startswith("/webhook/fail"):
            FAIL["left"] = int(self.path.rsplit("=", 1)[-1] or 0)
            return self._send(200, {"fail": FAIL["left"]})
        if FAIL["left"] > 0:
            FAIL["left"] -= 1
            return self._send(500, {"error": "deneme"})
        HOOKS.append({"event": self.headers.get("X-Hisar-Event"), "signature": self.headers.get("X-Hisar-Signature"),
                      "body": raw.decode()})
        del HOOKS[:-50]
        return self._send(200, {"ok": True})

    def do_DELETE(self):
        if self.path.startswith("/rest/"):
            return self._rest("DELETE", b"")
        self.send_response(200)
        self.end_headers()

    def _rest(self, method: str, raw: bytes):
        path = self.path.split("?", 1)[0]
        if method == "GET" and path == "/rest/openapi.json":
            return self._send(200, REST_SPEC)
        if self.headers.get("X-API-Key") != "demo-anahtar":
            return self._send(401, {"hata": "geçersiz anahtar"})
        parts = path.strip("/").split("/")
        if method == "GET" and len(parts) == 3 and parts[1] == "izin":  # noqa: PLR2004 DZ2 taban (ADR-094)
            gun = BAKIYE.get(parts[2])
            if gun is None:
                return self._send(404, {"hata": "personel bulunamadı"})
            return self._send(200, {"personel_no": parts[2], "kalan_gun": gun})
        if method == "POST" and path == "/rest/talepler":
            body = json.loads(raw or b"{}")
            if not isinstance(body.get("gun"), int) or not body.get("personel_no"):
                return self._send(400, {"hata": "personel_no ve gun gerekli"})
            talep = {"id": str(len(TALEPLER) + 1), "durum": "onay bekliyor", **body}
            TALEPLER.append(talep)
            return self._send(201, talep)
        if method == "DELETE" and len(parts) == 3 and parts[1] == "talepler":  # noqa: PLR2004 DZ2 taban (ADR-094)
            return self._send(200, {"silindi": parts[2]})
        return self._send(404, {"hata": "yok"})

    def _send(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):                        # araç girdisi loglanmaz (ANAYASA §7.7)
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
