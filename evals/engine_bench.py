"""Motor yolu (AM3): aynı senaryolar gerçek `AgentRunner` ile, aynı skill'lerle; tek fark alt görevler (`sub_task` ve
skill kapsamı) açık ya da kapalı. Uzun sohbet de burada: portal konuşmasının özet kipi (AM2).

Bütün sahte araçlar bir bağlı sistemin araçları olarak verilir (`bench__<araç>`); yazanlar onay kartına düşer, kart
oluştuysa senaryo orada biter ve çağrı sayılır. Dışarı istek yok, veritabanı yok.

Plan modu (OS adım 1): `run_scenario` ve `run_chat` `plan` alır (PY'nin `PlanMode` adları); varsayılan bugünkü davranış
(`planning=True`). Dönüşte içeriksiz adımlar (`steps`: araç adı, başarılı mı) var.
"""
from __future__ import annotations

import time
import tomllib
import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from apps.agent_service.dependencies import CallerKey, PendingAction, StoredAssistant, build_eval_runner
from hisar_core.errors import AppError
from modules.connections.contract import CatalogTool, McpServer
from modules.knowledge.contract import SearchHit
from modules.studio.contract import Definition, RetrievalMode, Skill

WRITE_TOOLS = frozenset({"jira_create_issue", "jira_add_comment", "jira_update_issue", "send_email"})
CONNECTION = "bench"
PREFIX = f"{CONNECTION}__"
SKILLS = {
    "research": Skill("research", "Araştırma", "Genel", "Web sayfası ya da belge okuma, bilgi toplama.",
                      "İstenen bilgiyi kaynağından oku, sayı ve adları aynen aktar.", kind="task",
                      tool_scope=("connections",)),
    "calculation": Skill("calculation", "Hesap", "Genel", "Veriden hesap ve dosya üretme.",
                         "Hesabı kodla yap, dosyayı output/ altına üret.", kind="task",
                         tool_scope=("connections",)),
    "record": Skill("record", "Kayıt", "Genel", "Bağlı sistemde kayıt arama, açma, güncelleme; e-posta gönderme.",
                    "Yazmadan önce var olan kaydı ara; yoksa öner.", kind="task",
                    tool_scope=("connections_write",)),
}


class PlanMode(StrEnum):
    """Plan modu, PY'nin değer adlarıyla (OS adım 1). Bugünkü tanımda yalnızca `planning` bayrağı var: `off` →
    `planning=False`; `when_needed` ve `always` → `planning=True` (TodoList, ikisi arasında ayrım yok). PY adım 7 bu
    değerleri `plan_mode` alanına bağlar; bugünkü eşleme yalnızca kuru koşu ve taban içindir."""

    OFF = "off"
    WHEN_NEEDED = "when_needed"
    ALWAYS = "always"


DEFAULT_PLAN = PlanMode.WHEN_NEEDED       # bugünkü davranış (`planning=True`; PY: eski `planning: true` → when_needed)


def planning_flag(plan: PlanMode) -> bool:
    """Bugünkü `Definition.planning` karşılığı."""
    return plan is not PlanMode.OFF


def task_definition(instructions: str, *, orchestrator: bool, plan: PlanMode = DEFAULT_PLAN,
                    web: bool = False) -> Definition:
    """Senaryo koşusunun tanımı (tek yer): onaylı yazma, skill'ler, alt görev `orchestrator` ile. `run_chat` aynı
    tanımla koşabilir (`definition=`): tek ve iki turlu öğeler aynı tanımla ölçülür (OS teslim notu 5)."""
    return Definition("strong", instructions, ("web_search",) if web else (), 0.2, max_tool_calls=12,
                      mcp=(CONNECTION,), mcp_write=True, stream=False, planning=planning_flag(plan),
                      subtasks=orchestrator, skills=tuple(SKILLS))


def chat_definition(instructions: str, plan: PlanMode = DEFAULT_PLAN) -> Definition:
    """Portal konuşmasının (AM2) bugünkü tanımı: yazma, skill ve alt görev yok."""
    return Definition("strong", instructions, (), 0.2, max_tool_calls=12, mcp=(CONNECTION,), stream=False,
                      planning=planning_flag(plan))


def step_signals(meta: dict) -> list[dict]:
    """İçeriksiz adımlar: araç adı ve başarılı mı; argüman ve çıktı dönmez."""
    return [{"tool": str(s.get("tool", "")), "ok": bool(s.get("ok"))} for s in meta.get("steps") or ()]


class Limits:
    def __init__(self, path: Path, overrides: dict[str, int] | None = None) -> None:
        sections = tomllib.loads(path.read_text(encoding="utf-8")).values()
        self._values = {k: v for section in sections if isinstance(section, dict) for k, v in section.items()}
        self._values.update(overrides or {})      # kurumun açtığı ayar (WA: `web_search_allowed`)

    async def get(self, tenant_id, limit) -> int:
        return self._values[str(limit.value)]


class Directory:
    def __init__(self, schemas: list[dict]) -> None:
        self._schemas = schemas

    async def approved(self, tenant_id, slugs):
        writes = tuple(s["function"]["name"] for s in self._schemas if s["function"]["name"] in WRITE_TOOLS)
        return [McpServer(CONNECTION, "Bench", "hx_bench", writes)]

    async def tools(self, tenant_id, slugs):
        return [CatalogTool(CONNECTION, s["function"]["name"], s["function"]["description"],
                            s["function"]["parameters"]) for s in self._schemas]

    async def rank(self, tenant_id, slugs, vector, limit):
        return []

    async def rules(self, tenant_id, slugs):
        return []

    async def record_rule(self, tenant_id, rule_id, tool, effect) -> None:
        return None


class Client:
    def __init__(self, respond) -> None:
        self._respond, self.calls = respond, []

    async def call(self, caller, name, arguments, *, per_user=False):
        tool = name.removeprefix("hx_bench-")
        self.calls.append((tool, arguments))
        out = await self._respond(tool, arguments)
        return out if isinstance(out, tuple) else (out, False)     # (metin, hata mı): sistem hatası senaryosu


class Pending:
    """Kart oluştu = yazma önerildi; senaryo burada biter."""

    def __init__(self, calls: list) -> None:
        self._calls = calls

    async def propose(self, tenant_id, user, assistant_slug, connection_slug, tool, arguments, ttl_s, *,
                      thread_id=None, tool_call_id=None):
        self._calls.append((tool, arguments))
        return PendingAction(uuid.uuid4(), connection_slug, tool, arguments,
                             datetime.now(UTC) + timedelta(seconds=ttl_s), thread_id)

    async def find(self, tenant_id, thread_id, tool_call_id):
        return None


class Store:
    def __init__(self, stored) -> None:
        self._stored = stored

    async def get(self, tenant_id, slug, version=None):
        return self._stored if slug == self._stored.slug else None

    async def general(self, tenant_id):
        return True, ""

    async def tenant_instructions(self, tenant_id):
        return ""


class FixedSearch:
    """Sahte doküman araması (RM): sorgudan bağımsız, turun sabit parçaları; `hits` her turdan önce yazılır."""

    def __init__(self) -> None:
        self.hits: list[SearchHit] = []

    async def search(self, collection_ids, query, top_k, caller_key, org_token=None) -> list[SearchHit]:
        return self.hits[:top_k]


class FixedLibrary:
    """Tek koleksiyonlu kitaplık (RM): asistana bağlı koleksiyon görünür; doküman listesi ve tam metin yok."""

    def __init__(self, collection: uuid.UUID, name: str) -> None:
        self.collection, self._name = collection, name

    def _own(self, ids) -> tuple[uuid.UUID, ...]:
        return (self.collection,) if ids is None or self.collection in ids else ()

    async def visible_collections(self, tenant_id, groups, requested):
        return self._own(requested)

    async def collection_grants(self, tenant_id, collection_ids):
        return self._own(collection_ids), ()

    async def list_documents(self, tenant_id, collection_ids):
        return []

    async def collection_names(self, tenant_id, collection_ids):
        return (self._name,) if self._own(collection_ids) else ()

    async def read_document(self, tenant_id, collection_ids, groups, document_id, page_from, page_to):
        return None

    async def sample_passages(self, tenant_id, collection_ids, min_chars, limit):
        return []


def _runner(http, model: str, context: int, limits_path: Path, schemas: list[dict], client: Client, definition,
            web_ports=None):
    stored = StoredAssistant("bench", "Bench", definition, ())
    if web_ports is None:            # web'siz koşu: çağrı WA öncesiyle aynı (taban eski çekirdekte de koşar)
        return build_eval_runner(http, model, context, Limits(limits_path), Directory(schemas), client,
                                 Pending(client.calls), Store(stored), SKILLS, InMemorySaver())
    return build_eval_runner(http, model, context, Limits(limits_path, WEB_ALLOWED), Directory(schemas),
                             client, Pending(client.calls), Store(stored), SKILLS, InMemorySaver(),
                             web_search=web_ports)


WEB_ALLOWED = {"web_search_allowed": 1}      # kurum bayrağı (varsayılan 0): verilmezse araç modele hiç verilmez


def _web_ports():
    """Sahte web portları ve turu yazılacak sağlayıcı (WA). `web_bench` yalnızca web'li senaryoda yüklenir: taban
    (`--web off`) WA öncesi çekirdekte de koşar."""
    import web_bench

    return web_bench.ports()


def _caller(key: str) -> CallerKey:
    return CallerKey(key=key, tenant_id=uuid.uuid4(), alias="eval-patterns", team_id="t", purpose="portal-chat",
                     user="eval")


async def run_scenario(http, key: str, model: str, context: int, limits_path: Path, schemas: list[dict],
                       instructions: str, content: str, respond, *, orchestrator: bool, web=None,
                       plan: PlanMode = DEFAULT_PLAN) -> dict:
    """Bir senaryo koşusu: (araç çağrıları, cevap, alt görev sayısı, içeriksiz adımlar, jeton, süre, hata). `web`:
    sahte web sonucu (`web_bench`; verilirse asistanda `web_search` açık ve kurum bayrağı 1); `web_attempts` modelin
    web araması. `plan`: plan modu (varsayılan bugünkü davranış)."""
    definition = task_definition(instructions, orchestrator=orchestrator, plan=plan, web=web is not None)
    client = Client(respond)
    web_ports, fake = _web_ports() if web is not None else (None, None)
    if fake is not None:
        fake.turn = web
    runner = _runner(http, model, context, limits_path, schemas, client, definition, web_ports)
    caller = _caller(key)
    started, error, answer, meta, usage, trace = time.perf_counter(), None, "", {}, {}, ()
    try:
        out = await runner.handle(caller, {"model": "assistant:bench", "stream": False,
                                           "messages": [{"role": "user", "content": content}]}, run_id=uuid.uuid4())
        answer = out.body["choices"][0]["message"].get("content") or ""
        meta, usage = out.body.get("metadata") or {}, out.body.get("usage") or {}
    except AppError as exc:
        error, trace = exc.code, getattr(getattr(exc, "result", None), "trace", ())
    return {"calls": client.calls, "answer": answer, "error": error, "tokens": usage.get("total_tokens", 0),
            "trace": trace, "web_attempts": fake.attempts if fake is not None else 0,
            "subtasks": sum(1 for s in meta.get("steps") or () if str(s.get("tool", "")).startswith("sub_task:")),
            "steps": step_signals(meta), "seconds": round(time.perf_counter() - started, 2)}


async def run_chat(http, key: str, model: str, context: int, limits_path: Path, schemas: list[dict],
                   instructions: str, turns: list[str], respond, on_turn=None, *, plan: PlanMode | None = None,
                   definition: Definition | None = None) -> dict:
    """Portal konuşması (özet kipi, AM2): konuşma servisi gibi saklı özet gövdede gider, özetin kapsadığı iletiler bir
    sonraki turda gönderilmez. Sonuç: (son cevap, turların cevapları sırayla, özet sayısı, kapsanan ileti, pencereden
    düşen ileti, saklanan özetlerin en büyüğünün uzunluğu (karakter; yalnızca sayı, metin dönmez), hata). Ayrıca
    araç çağrıları (`calls`, sırayla) ve tur başına içeriksiz ölçüm (`turns`: adımlar, süre, jeton, çağrı sayısı,
    hata). Tanım: `definition` verilirse o (ör. `task_definition`: iki turlu öğe tek turluyla aynı tanımla), yoksa
    sohbet tanımı `plan` ile (varsayılan bugünkü davranış); ikisi birlikte verilmez."""
    if definition is not None and plan is not None:
        raise ValueError("plan tanımın içinde: definition ile plan birlikte verilmez")
    definition = definition or chat_definition(instructions, plan or DEFAULT_PLAN)
    client = Client(respond)
    runner = _runner(http, model, context, limits_path, schemas, client, definition)
    caller = _caller(key)
    history, summary, summaries, covered, dropped, answer, error = [], "", 0, 0, 0, "", None
    summary_chars = 0
    answers: list[str] = []
    measured: list[dict] = []
    for i, turn in enumerate(turns, 1):
        sent = [*history, {"role": "user", "content": turn}]
        started, before, meta, usage, turn_error = time.perf_counter(), len(client.calls), {}, {}, None
        try:
            out = await runner.handle(caller, {"model": "assistant:bench", "stream": False, "messages": sent,
                                               "metadata": {"hisar_summary": {"text": summary}}})
            answer = out.body["choices"][0]["message"].get("content") or ""
            meta, usage = out.body.get("metadata") or {}, out.body.get("usage") or {}
            state = meta.get("context") or {}
        except AppError as exc:
            answer, error, state, turn_error = "", exc.code, {}, exc.code
        answers.append(answer)
        measured.append({"steps": step_signals(meta), "seconds": round(time.perf_counter() - started, 2),
                         "tokens": usage.get("total_tokens", 0), "calls": len(client.calls) - before,
                         "error": turn_error})
        dropped += state.get("history_dropped", 0)
        history = [*sent, {"role": "assistant", "content": answer}]
        fresh = state.get("summary") or {}
        if fresh.get("text") and 0 < fresh.get("covered", 0) <= len(sent):
            summary, summaries, covered = fresh["text"], summaries + 1, covered + fresh["covered"]
            summary_chars = max(summary_chars, len(summary))
            history = history[fresh["covered"]:]
        if on_turn:
            on_turn(i, len(turns), summaries)
    return {"answer": answer, "answers": answers, "summaries": summaries, "covered": covered, "dropped": dropped,
            "summary_chars": summary_chars, "error": error, "calls": client.calls, "turns": measured}


async def run_skill_turn(http, key: str, model: str, context: int, limits_path: Path, instructions: str, content: str,
                         skills: dict, selected: tuple[str, ...]) -> dict:
    """Skill seçimi (KA): verilen skill'lerle tek soru. Sonuç: (adım adları, jeton, hata)."""
    definition = Definition("strong", instructions, (), 0.2, max_tool_calls=12, stream=False, skills=selected)
    client = Client(lambda *_: "")
    stored = StoredAssistant("bench", "Bench", definition, ())
    runner = build_eval_runner(http, model, context, Limits(limits_path), Directory([]), client, Pending(client.calls),
                               Store(stored), skills, InMemorySaver())
    try:
        out = await runner.handle(_caller(key), {"model": "assistant:bench", "stream": False,
                                                 "messages": [{"role": "user", "content": content}]},
                                  run_id=uuid.uuid4())
    except AppError as exc:
        return {"steps": [], "tokens": 0, "error": exc.code}
    meta = out.body.get("metadata") or {}
    return {"steps": [str(s.get("tool", "")) for s in meta.get("steps") or ()],
            "tokens": (out.body.get("usage") or {}).get("total_tokens", 0), "error": None}


DOCUMENT_TOOLS = ("search_documents", "list_documents", "get_document")


async def run_retrieval(http, key: str, model: str, context: int, limits_path: Path, instructions: str,
                        mode: RetrievalMode, turns: list[tuple[str, list[SearchHit]]], on_turn=None,
                        web: list | None = None) -> dict:
    """Arama kipi (RM): doküman araçlı asistan, sahte arama ve kitaplıkla; çok turlu senaryoda önceki turların cevabı
    geçmişe girer. `on_turn(i)` her turdan önce (ölçüm penceresi). Sonuç son turun: cevap, adım adları, kaynak sayısı,
    "bulunamadı" işareti, jeton, süre, hata. Bir turda motor hatası (geçit hataları da `AppError`) olursa koşu o turda
    durur ve `error` turun numarasıyla döner (`turn1:model_timeout`): sonraki tur boş geçmişle puanlanmaz.
    `web`: turların sahte web sonucu (WA, `web_bench`; None = web araması yok, çağrı WA öncesiyle aynı)."""
    tools = DOCUMENT_TOOLS + (("web_search",) if web is not None else ())
    definition = Definition("strong", instructions, tools, 0.2, max_tool_calls=8, stream=False,
                            retrieval_mode=mode)
    search, library = FixedSearch(), FixedLibrary(uuid.uuid4(), "İK politikaları")
    client = Client(lambda *_: "")
    stored = StoredAssistant("bench", "İK asistanı", definition, (library.collection,))
    if web is None:
        runner = build_eval_runner(http, model, context, Limits(limits_path), Directory([]), client,
                                   Pending(client.calls), Store(stored), SKILLS, InMemorySaver(),
                                   search=search, library=library)
        fake = None
    else:
        web_ports, fake = _web_ports()
        runner = build_eval_runner(http, model, context, Limits(limits_path, WEB_ALLOWED), Directory([]),
                                   client, Pending(client.calls), Store(stored), SKILLS, InMemorySaver(),
                                   search=search, library=library, web_search=web_ports)
    caller, history, out = _caller(key), [], {}
    for i, (content, hits) in enumerate(turns):
        search.hits = hits
        if fake is not None:
            fake.turn = web[i] if web[i] is not None else []
        if on_turn:
            on_turn(i)
        sent = [*history, {"role": "user", "content": content}]
        started, answer, meta, usage, error = time.perf_counter(), "", {}, {}, None
        try:
            reply = await runner.handle(caller, {"model": "assistant:bench", "stream": False, "messages": sent},
                                        run_id=uuid.uuid4())
            answer = reply.body["choices"][0]["message"].get("content") or ""
            meta, usage = reply.body.get("metadata") or {}, reply.body.get("usage") or {}
        except AppError as exc:
            error = f"turn{i + 1}:{exc.code}"
        history = [*sent, {"role": "assistant", "content": answer}]
        out = {"answer": answer, "error": error, "steps": [str(s.get("tool", "")) for s in meta.get("steps") or ()],
               "sources": len(meta.get("sources") or ()), "not_found": bool(meta.get("not_found")),
               "tokens": usage.get("total_tokens", 0), "seconds": round(time.perf_counter() - started, 2),
               "history": history[:-1]}
        if error:
            break
    return out


class MemoryLimits(Limits):
    """Bellek ölçümü bellek içi depoyla: saklama süresi kapalı (`InMemoryStore` TTL desteklemez)."""

    async def get(self, tenant_id, limit) -> int:
        return 0 if str(limit.value) == "memory_retention_days" else await super().get(tenant_id, limit)


async def run_memory_turn(http, key: str, model: str, context: int, limits_path: Path, schemas: list[dict],
                          instructions: str, content: str, respond, store, tenant: uuid.UUID, user: str,
                          *, admin: bool = False) -> dict:
    """Bellek senaryosunun bir sohbeti (AM5): aynı depo, yeni konuşma; `store` sohbetler arasında kalır."""
    definition = Definition("strong", instructions, (), 0.2, max_tool_calls=12, mcp=(CONNECTION,), mcp_write=True,
                            stream=False, user_memory=True, assistant_memory=True)
    client = Client(respond)
    stored = StoredAssistant("bench", "Bench", definition, ())

    async def stores(tenant_id, index=None):
        return store
    runner = build_eval_runner(http, model, context, MemoryLimits(limits_path), Directory(schemas), client,
                               Pending(client.calls), Store(stored), SKILLS, InMemorySaver(), stores)
    caller = CallerKey(key=key, tenant_id=tenant, alias="eval-patterns", team_id="t", purpose="portal-chat", user=user)
    answer, error, steps = "", None, []
    try:
        out = await runner.handle(caller, {"model": "assistant:bench", "stream": False,
                                           "messages": [{"role": "user", "content": content}],
                                           "metadata": {"hisar_memory_admin": admin}}, run_id=uuid.uuid4())
        answer = out.body["choices"][0]["message"].get("content") or ""
        steps = (out.body.get("metadata") or {}).get("steps") or []
    except AppError as exc:
        error = exc.code
    return {"answer": answer, "error": error, "calls": client.calls,
            "memory_steps": [s for s in steps if s.get("tool") in ("remember_user", "propose_memory")]}

