"""Şef ve alt asistan yolu (SA, docs/planlar/SA.md §4): aynı senaryo gerçek `AgentRunner` ile iki biçimde — `delegate`
şef + uzman alt asistanlar (`ask_assistant`), `single` tek asistan bütün uzman bağlantı ve koleksiyonlarıyla.

Her uzman kendi bağlantısı (`<uzman>__<araç>`) ve koleksiyonuyla ayrı asistandır; sahte dizin asistanın bağlantılarına,
sahte arama `collection_ids`'e göre süzer. Çağrılar ve onay kartları tam adla (`hr__leave_balance`) kaydedilir; yazanlar
kart olur, kart oluştuysa koşu orada biter. Dışarı istek yok, veritabanı yok. Ortak sahteler `engine_bench`'ten.
"""
from __future__ import annotations

import time
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

from engine_bench import SKILLS, Client, FixedLibrary, Limits, Pending, Store, _caller
from langgraph.checkpoint.memory import InMemorySaver

from apps.agent_service.dependencies import PendingAction, StoredAssistant, build_eval_runner
from hisar_core.errors import AppError
from modules.connections.contract import CatalogTool, McpServer
from modules.knowledge.contract import SearchHit
from modules.studio.contract import Definition, Delegate, RetrievalMode

ROOT = "bench"                      # kökün kısa adı: şef ya da tek asistan
QUESTION_SHOWN_MAX = 200            # adımda görünen soru sınırı: DelegateTool, harness_tools.py `question[:200]`
DOCUMENT_TOOLS = ("search_documents",)


def fold(text: str) -> str:
    """Türkçe büyük / küçük harf duyarsız karşılaştırma için."""
    return text.replace("İ", "i").replace("I", "ı").lower()


def full_name(connection: str, tool: str) -> str:
    return f"{connection}__{tool}"


class TeamClient(Client):
    """Çok bağlantılı sahte istemci: LiteLLM sunucu adı `hx_<bağlantı>`; çağrı tam adla kaydedilir ve yanıtlanır."""

    async def call(self, caller, name, arguments, *, per_user=False):
        server, _, tool = name.partition("-")
        full = full_name(server.removeprefix("hx_"), tool)
        self.calls.append((full, arguments))
        out = await self._respond(full, arguments)
        return out if isinstance(out, tuple) else (out, False)     # (metin, hata mı): sistem hatası senaryosu


class TeamPending(Pending):
    """Kart oluştu = yazma önerildi; öneri tam adla kaydedilir."""

    async def propose(self, tenant_id, user, assistant_slug, connection_slug, tool, arguments, ttl_s, *,
                      thread_id=None, tool_call_id=None):
        self._calls.append((full_name(connection_slug, tool), arguments))
        return PendingAction(uuid.uuid4(), connection_slug, tool, arguments,
                             datetime.now(UTC) + timedelta(seconds=ttl_s), thread_id)


class TeamDirectory:
    """Her uzman kendi bağlantısı: asistan yalnızca tanımındaki bağlantıların (`slugs`) araçlarını görür."""

    def __init__(self, connections: dict[str, list[dict]]) -> None:
        self._connections = connections

    async def approved(self, tenant_id, slugs):
        return [McpServer(s, s, f"hx_{s}", tuple(t["name"] for t in self._connections[s] if t["write"]))
                for s in slugs if s in self._connections]

    async def tools(self, tenant_id, slugs):
        return [CatalogTool(s, t["name"], t["description"], t["parameters"])
                for s in slugs if s in self._connections for t in self._connections[s]]

    async def rank(self, tenant_id, slugs, vector, limit):
        return []

    async def rules(self, tenant_id, slugs):
        return []

    async def record_rule(self, tenant_id, rule_id, tool, effect) -> None:
        return None


class TeamStore(Store):
    """Birden çok asistan: kök ve uzmanlar kısa adla (üst sınıfın tek asistanı kök)."""

    def __init__(self, stored: dict[str, StoredAssistant]) -> None:
        super().__init__(stored[ROOT])
        self._all = stored

    async def get(self, tenant_id, slug, version=None):
        return self._all.get(slug)


class TeamSearch:
    """Koleksiyon başına sahte parçalar: yalnızca istenen koleksiyonlardan, anahtarı sorguda geçenler."""

    def __init__(self, passages: dict[uuid.UUID, list[tuple[SearchHit, tuple[str, ...]]]]) -> None:
        self._passages = passages

    async def search(self, collection_ids, query, top_k, caller_key, org_token=None) -> list[SearchHit]:
        q = fold(query)
        return [hit for c in collection_ids for hit, keys in self._passages.get(c, ())
                if any(fold(k) in q for k in keys)][:top_k]


class TeamLibrary(FixedLibrary):
    """Çok koleksiyonlu kitaplık: asistanın bağlı koleksiyonları görünür; doküman listesi ve tam metin yok. Üst
    sınıfın tek koleksiyonu kullanılmaz (`_own` ve `collection_names` geçersiz kılınır)."""

    def __init__(self, names: dict[uuid.UUID, str]) -> None:
        super().__init__(uuid.uuid4(), "")
        self._names = names

    def _own(self, ids) -> tuple[uuid.UUID, ...]:
        return tuple(c for c in (self._names if ids is None else ids) if c in self._names)

    async def collection_names(self, tenant_id, collection_ids):
        return tuple(self._names[c] for c in self._own(collection_ids))


def _tools(expert: dict) -> list[dict]:
    return [{"name": t["name"], "description": t["description"], "write": bool(t.get("write")),
             "parameters": {"type": "object", "properties": t.get("params") or {}, "required": t.get("required") or []}}
            for t in expert.get("tools") or ()]


def _chief_root(team: dict) -> StoredAssistant:
    """`delegate` yolunun kökü: araçsız şef, uzmanlar `delegates` ("ne zaman" metinleriyle)."""
    delegates = tuple(Delegate(slug, " ".join(e["when"].split())) for slug, e in team["experts"].items())
    root = Definition("strong", team["chief"]["instructions"], (), 0.2, max_tool_calls=12, stream=False,
                      delegates=delegates)
    return StoredAssistant(ROOT, team["chief"]["name"], root, ())


def _single_root(team: dict, collections: dict[str, uuid.UUID], mode: RetrievalMode) -> StoredAssistant:
    """`single` yolunun kökü: bütün uzman bağlantıları ve koleksiyonları tek asistanda, arama kipi `mode`."""
    root = Definition("strong", team["single"]["instructions"], DOCUMENT_TOOLS, 0.2, max_tool_calls=12,
                      mcp=tuple(team["experts"]), mcp_write=True, stream=False, retrieval_mode=mode)
    return StoredAssistant(ROOT, team["single"]["name"], root, tuple(collections.values()))



def _team(team: dict, path: str, mode: RetrievalMode = RetrievalMode.AUTO):
    """Set (scenarios_delegate.yaml) → (asistanlar, bağlantılar, arama, kitaplık). Kök `ROOT` yola göre.
    Arama kipi `mode` (single kökü ve her uzman; araçsız şefte etkisiz), iki yolda aynı kip. Varsayılan `auto` (model
    karar verir; SA raporlarıyla karşılaştırılabilir): ürün varsayılanı `always` boş ön aramada sabit "bulunamadı" ile
    biter, bağlantı araçlarına hiç geçmez. `always` bu hatanın doğrulaması için (AKD, docs/planlar/AKD.md)."""
    experts = team["experts"]
    connections = {slug: _tools(e) for slug, e in experts.items()}
    collections = {slug: uuid.uuid5(uuid.NAMESPACE_URL, f"eval-sa/{slug}") for slug, e in experts.items()
                   if e.get("documents")}
    passages = {collections[slug]: [(SearchHit(d["text"].strip(), uuid.uuid5(uuid.NAMESPACE_URL, d["file"]), d["file"],
                                               (d["heading"],), None, None, 1.0), tuple(d["keys"]))
                                    for d in e["documents"]] for slug, e in experts.items() if slug in collections}
    stored = {slug: StoredAssistant(slug, e["name"], Definition(
        "strong", e["instructions"], DOCUMENT_TOOLS if slug in collections else (), 0.2, max_tool_calls=12,
        mcp=(slug,), mcp_write=any(t["write"] for t in connections[slug]), stream=False, retrieval_mode=mode),
        (collections[slug],) if slug in collections else ()) for slug, e in experts.items()}
    match path:
        case "delegate":
            stored[ROOT] = _chief_root(team)
        case "single":
            stored[ROOT] = _single_root(team, collections, mode)
        case _:
            raise KeyError(f"bilinmeyen yol: {path}")
    names = {c: experts[slug]["name"] for slug, c in collections.items()}
    return stored, connections, TeamSearch(passages), TeamLibrary(names)


def delegations(steps, depth: int = 1, full: Mapping[str, Sequence[str]] | None = None) -> list[dict]:
    """Koşu adımlarından alt asistan çağrıları (zincir dahil): asistan, soru, derinlik, süre, sonuç. Adım soruyu ilk
    `QUESTION_SHOWN_MAX` karakteriyle tutar (izde gösterim); daha kısaysa adımdaki soru tamdır. Kesilmişse `full`
    (uzman → alt koşunun model isteğindeki tam sorular, ilk görülme sırası) içinde önce birebir eşiti, sonra onunla
    başlayanı alınır; ikisi de yoksa adımdaki. Aynı öneki paylaşan birden çok tam soruda ilk görülen seçilir."""
    out: list[dict] = []
    for s in steps or ():
        tool = str(s.get("tool", ""))
        if tool.startswith("assistant:"):
            slug = tool.partition(":")[2]
            shown = str((s.get("arguments") or {}).get("question", ""))
            question = _full_question(shown, (full or {}).get(slug, ()))
            out.append({"assistant": slug, "depth": depth, "ok": s.get("ok"), "question": question,
                        "ms": s.get("duration_ms"), "pending": bool(s.get("pending"))})
            out += delegations(s.get("steps"), depth + 1, full)
    return out


def _full_question(shown: str, candidates: Sequence[str]) -> str:
    if len(shown) < QUESTION_SHOWN_MAX:
        return shown
    if shown in candidates:
        return shown
    return next((q for q in candidates if q.startswith(shown)), shown)


async def run_delegate_scenario(http, key: str, model: str, context: int, limits_path: Path, team: dict,
                                messages: list[dict], respond, path: str,
                                questions: Mapping[str, Sequence[str]] | None = None,
                                mode: RetrievalMode = RetrievalMode.AUTO) -> dict:
    """Bir koşu, yol `single` ya da `delegate`, arama kipi `mode` (`_team`). Sonuç: araç çağrıları (tam ad, alt koşular
    dahil), cevap, onay kartı (`pending_action`), alt asistan çağrıları (`questions` ile tam soru), jeton, süre,
    hata; yanıtın adımları (`steps`, alt koşular iç içe) ve kökün "bulunamadı" nedeni (`not_found`, yoksa None)."""
    stored, connections, search, library = _team(team, path, mode)
    client = TeamClient(respond)
    runner = build_eval_runner(http, model, context, Limits(limits_path), TeamDirectory(connections), client,
                               TeamPending(client.calls), TeamStore(stored), SKILLS, InMemorySaver(),
                               search=search, library=library)
    started, error, answer, meta, usage, trace = time.perf_counter(), None, "", {}, {}, ()
    try:
        out = await runner.handle(_caller(key), {"model": f"assistant:{ROOT}", "stream": False, "messages": messages},
                                  run_id=uuid.uuid4())
        answer = out.body["choices"][0]["message"].get("content") or ""
        meta, usage = out.body.get("metadata") or {}, out.body.get("usage") or {}
    except AppError as exc:
        error, trace = exc.code, getattr(getattr(exc, "result", None), "trace", ())
    return {"calls": client.calls, "answer": answer, "error": error, "tokens": usage.get("total_tokens", 0),
            "trace": trace, "card": meta.get("pending_action"),
            "delegations": delegations(meta.get("steps"), full=questions),
            "steps": meta.get("steps", []), "not_found": (meta.get("not_found") or {}).get("reason"),
            "seconds": round(time.perf_counter() - started, 2)}
