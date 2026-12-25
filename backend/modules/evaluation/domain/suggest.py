"""Soru önerisi (bağlı dokümanlardan) ve kayıttan senaryo (ADR-047) — saf."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from hisar_core.json_values import is_array, is_object
from modules.evaluation.contract import EvalCase, MockSpec, ToolExpectation
from modules.evaluation.domain.cases import (
    EXPECT_TOOLS_MAX,
    EXPECTED_MAX,
    QUESTION_MAX,
    SOURCE_MAX,
    TERM_MAX,
    AgentRules,
    norm,
)
from modules.evaluation.domain.checks import flat_steps

SUGGEST_ROLE = "strong"          # model rolü (kural 3)
PATTERN_FIELDS_MAX = 3           # araç çağrısından önerilen en çok argüman örüntüsü
SUGGEST_MIN_CHARS = 120          # düz metinde aranan uzunluk: kısası tek başına soru taşımaz; kısa madde yeter
# Düz metin yokken (tablo, dipnotlu metin, kısa parça) isteme girebilecek en kısa parça: "Kod | Ad" gibi satırı eler.
# Yalnızca uzunluğu ölçer (tablo çizgileri ve boşluk dahil), soru taşıyıp taşımadığını değil. Ölçülmedi, önerilen değer.
SUGGEST_FLOOR_CHARS = 40


@dataclass(frozen=True)
class Passage:
    """Asistanın bağlı koleksiyonlarından bir parça (öneri kaynağı)."""
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    content: str

    @property
    def source(self) -> str:
        """Kaynak alanı: maddenin adı (yoksa dosya adı) — kesin kontrol atıfta bunu arar."""
        return (self.heading_path[-1] if self.heading_path else self.filename)[:SOURCE_MAX]


def spread(passages: list[Passage], count: int) -> list[Passage]:
    """Önce her dokümandan birer, sonra sırayla: öneriler tek dokümana yığılmasın."""
    picked: list[Passage] = []
    seen: set[UUID] = set()
    for p in passages:
        if p.document_id not in seen and len(picked) < count:
            picked.append(p)
            seen.add(p.document_id)
    for p in passages:
        if len(picked) >= count:
            break
        if p not in picked:
            picked.append(p)
    return picked


SUGGEST_SYSTEM = """Bir kurum asistanını değerlendirmek için soru seti hazırlıyorsun. Sana numaralı doküman
pasajları verilir. Her pasaj için, bir çalışanın günlük dille sorabileceği TEK bir soru yaz:
- Soru yalnızca o pasajla cevaplanabilmeli; pasajdaki cümleyi kopyalama, kendi kelimelerinle sor.
- Cevap kısa ve kesin olsun (bir-iki cümle), yalnızca pasajdaki bilgiye dayansın; yorum ekleme.
- "terms": cevabın olmazsa olmazı olan 1-3 kısa ifade (sayı, süre, oran, ad); her biri pasajda BİREBİR geçmeli.
- Soru ve cevabı pasajın dilinde yaz.
Hiçbir pasajı atlama: dizide her pasaj için bir öğe olmalı. Yalnızca şu biçimde JSON dizisiyle cevap ver,
başka hiçbir şey yazma:
[{"passage": 1, "question": "...", "answer": "...", "terms": ["..."]},
 {"passage": 2, "question": "...", "answer": "...", "terms": ["..."]}]"""


def suggest_prompt(passages: list[Passage]) -> str:
    parts: list[str] = []
    for i, p in enumerate(passages, start=1):
        where = " › ".join(p.heading_path) or p.filename
        parts.append(f"[Pasaj {i}] {p.filename} · {where}\n{p.content[:2500]}")
    n = len(passages)
    return "\n\n".join(parts) + f"\n\n{n} pasaj var; pasaj 1'den {n}'e her biri için bir soru, toplam {n} öğe yaz."


def parse_suggestions(raw: str, passages: list[Passage], existing: list[str]) -> list[EvalCase]:
    """Modelin JSON dizisi → vakalar. Hem pasajda hem önerilen cevapta geçmeyen ifade atılır (yoksa doğru kısa
    cevap kesin kontrolden düşer), aynı/var olan soru elenir, kaynak
    pasajdan (modelin yazdığına güvenilmez). Okunamazsa boş liste."""
    m = re.search(r"\[.*\]", raw, re.S)
    if not m:
        return []
    try:
        items: object = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    seen = {norm(q) for q in existing}
    out: list[EvalCase] = []
    for found in items if is_array(items) else ():
        if not is_object(found):
            continue
        item: dict[str, Any] = found          # modelin yazdığı öneri dış veri: alanlar aşağıda dönüştürülür
        try:
            index = int(item.get("passage", 0))
        except (ValueError, TypeError):
            continue
        if not 1 <= index <= len(passages):
            continue
        passage = passages[index - 1]
        question = " ".join(str(item.get("question", "")).split())[:QUESTION_MAX]
        expected = str(item.get("answer", "")).strip()[:EXPECTED_MAX]
        if not question or not expected or norm(question) in seen:
            continue
        body, answer = norm(passage.content), norm(expected)
        terms = tuple(dict.fromkeys(
            t for t in (" ".join(str(x).split())[:TERM_MAX] for x in item.get("terms") or () if isinstance(x, str))
            if t and norm(t) in body and norm(t) in answer))[:3]
        seen.add(norm(question))
        out.append(EvalCase(question, expected, terms, passage.source))
    return out


def _arg_patterns(args: dict[str, Any], limit: int) -> dict[str, str]:
    """Çağrının argümanlarından örüntü önerisi: kısa metin içerir; sayı ve mantıksal TİPİYLE eşit (DG: "2" metni 2
    sayısını geçmesin); en çok 3 alan."""
    out: dict[str, str] = {}
    for key, value in args.items():
        if len(out) >= PATTERN_FIELDS_MAX:
            break
        if isinstance(value, bool):
            out[str(key)[:60]] = f"mantıksal:={str(value).lower()}"
        elif isinstance(value, int | float):
            out[str(key)[:60]] = f"sayı:={value}"
        elif isinstance(value, str) and 0 < len(value.strip()) <= min(80, limit):
            out[str(key)[:60]] = " ".join(value.split())
    return out


def suggest_record(question: str, recorded: tuple[dict[str, Any], ...] | list[dict[str, Any]],
                   steps: list[dict[str, Any]], tokens: int | None,
                   rules: AgentRules) -> tuple[EvalCase, list[dict[str, Any]], bool]:
    """Kayıt kipinin çıktısı → (önerilen senaryo, araç şemaları, kırpıldı mı). Senaryo kaydedilmez; yönetici
    düzenleyip kaydeder. Aynı araç farklı argümanlarla birden çok kez okunduysa kayıt argümana bağlanır."""
    calls = [r for r in recorded if isinstance(r.get("tool"), str) and isinstance(r.get("response"), str)]
    truncated = any(r.get("truncated") for r in calls)
    per_tool: dict[str, int] = {}
    for r in calls:
        per_tool[r["tool"]] = per_tool.get(r["tool"], 0) + 1
    expect: dict[str, ToolExpectation] = {}
    for r in calls:
        expect.setdefault(r["tool"], ToolExpectation(r["tool"], _arg_patterns(r.get("arguments") or {},
                                                                              rules.pattern_max)))
    mocks: list[MockSpec] = []
    for r in calls[:rules.mocks_max]:
        args = _arg_patterns(r.get("arguments") or {}, rules.pattern_max) if per_tool[r["tool"]] > 1 else {}
        mocks.append(MockSpec(r["tool"], r["response"], args, bool(r.get("is_error"))))
    truncated = truncated or len(calls) > rules.mocks_max
    if mocks and sum(len(m.response.encode()) for m in mocks) > rules.mock_bytes_max:
        share = rules.mock_bytes_max // len(mocks)
        mocks = [MockSpec(m.tool, m.response.encode()[:share].decode(errors="ignore"), m.args, m.is_error)
                 for m in mocks]
        truncated = True
    writes = [s for s in flat_steps(steps) if s.get("dry_run") or s.get("pending")]
    for s in writes:
        tool = str(s.get("tool", "")).rsplit("/", 1)[-1]
        expect.setdefault(tool, ToolExpectation(tool, _arg_patterns(s.get("arguments") or {}, rules.pattern_max)))
    tools = list({(r.get("connection"), r["tool"]): {
        "connection": str(r.get("connection") or "")[:60], "tool": r["tool"][:120],
        "description": str(r.get("description") or "")[:1000],
        "input_schema": r.get("input_schema") if isinstance(r.get("input_schema"), dict) else {"type": "object"}}
        for r in calls if r.get("connection")}.values())
    case = EvalCase(question[:QUESTION_MAX], expect_tools=tuple(expect.values())[:EXPECT_TOOLS_MAX],
                    behavior="asks_approval" if writes else None, mocks=tuple(mocks))
    return case, tools, truncated
