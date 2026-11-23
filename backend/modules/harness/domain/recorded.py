"""Değerlendirmede bağlı sistem yanıtları (ADR-047): kayıtlı araç şemaları ve yanıtlar — saf.

Değerlendirme koşusu (`hisar_channel=eval`) bağlı sisteme hiç gitmez: araç listesi kayıtlı şemalardan (yoksa canlı
liste — yalnızca şema, kurum verisi değil), çağrı kayıtlı yanıttan. Eşleşen kayıt yoksa modele açık "kayıtlı yanıt
yok" hatası döner; canlıya düşmez. Kayıt kipinde (`hisar_record`) okuma araçları canlı çalışır ve çıktıları yanıtta
döner (yalnızca portal sohbet anahtarı; owner/admin senaryoya ekler).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from hisar_core.json_values import as_array, is_object
from modules.evaluation.contract import args_match, tool_matches

MISSING = "Kayıtlı yanıt yok"
RECORD_OUTPUT_MAX = 20_000       # kayıt kipinde araç çıktısının yanıta konan kısmı (karakter)


@dataclass(frozen=True)
class Mock:
    tool: str                          # araç adı ya da `<bağlantı adı>/<araç>`
    response: str
    args: dict[str, str] | None = None
    is_error: bool = False


@dataclass(frozen=True)
class ToolSnapshot:
    connection: str                    # bağlantı kısa adı
    tool: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class Recorded:
    mocks: tuple[Mock, ...]
    tools: tuple[ToolSnapshot, ...]

    def answer(self, connection_name: str, tool: str, args: dict[str, Any]) -> tuple[str, bool]:
        """İlk eşleşen kayıt: argüman örüntülü kayıt örüntüsüz olandan önce denenir. (metin, hata mı)."""
        step = f"mcp:{connection_name}/{tool}"
        candidates = [m for m in self.mocks if tool_matches(m.tool, step)]
        for m in sorted(candidates, key=lambda m: not m.args):
            if args_match(m.args, args):
                return m.response, m.is_error
        return f"{MISSING}: bu değerlendirmede {tool} için eşleşen kayıtlı yanıt bulunmadı.", True


def parse(raw: object) -> Recorded | None:
    """`metadata.hisar_eval` → Recorded. portal-api doğrulayıp gönderir; burada yalnızca biçim (bozuk öğe atlanır)."""
    if not is_object(raw):
        return None
    mocks: list[Mock] = []
    for m in as_array(raw.get("mocks")):
        if not is_object(m) or not isinstance(tool := m.get("tool"), str):
            continue
        args = args if is_object(args := m.get("args")) else None
        mocks.append(Mock(tool[:200], str(m.get("response", ""))[:100_000],
                          {str(k): str(v) for k, v in args.items()} if args else None, bool(m.get("is_error"))))
    tools: list[ToolSnapshot] = []
    for t in as_array(raw.get("tools")):
        if is_object(t) and isinstance(conn := t.get("connection"), str) and isinstance(name := t.get("tool"), str):
            schema = schema if is_object(schema := t.get("input_schema")) else {"type": "object"}
            tools.append(ToolSnapshot(conn, name, str(t.get("description") or "")[:1000], schema))
    return Recorded(tuple(mocks), tuple(tools))
