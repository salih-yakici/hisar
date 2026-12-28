"""Motor yolu (AM3): aynı senaryolar gerçek `AgentRunner` ile, aynı skill'lerle; tek fark alt görevler (`sub_task` ve
skill kapsamı) açık ya da kapalı. Uzun sohbet de burada: portal konuşmasının özet kipi (AM2).

Bütün sahte araçlar bir bağlı sistemin araçları olarak verilir (`bench__<araç>`); yazanlar onay kartına düşer, kart
oluştuysa senaryo orada biter ve çağrı sayılır. Dışarı istek yok, veritabanı yok.

Plan modu (OS adım 1, PY adım 7): `run_scenario` ve `run_chat` `plan` alır; değer kümesi sözleşmedeki `PlanMode`
(off | when_needed | always), tanıma `plan_mode` olarak geçer. Varsayılan `when_needed`: OS öncesi `planning=True`
tanımının PY K3 eşlemesi. Plan modunun ölçümün nesnesi olmadığı bench'ler (`compaction`) `off`'u açıkça verir.
Dönüşte içeriksiz adımlar (`steps`: araç adı, başarılı mı) var.

Genel sohbet profilleri (GY adım 5c, kayıt docs/denetim/2026-12-18-gy.md §10): `run_retrieval` `profile` alırsa
tanımı kendisi kurmaz; `assistant:general-assistant` motorun çözücüsünden gelir (kopya tanım yok). Portal profili
etkileşimli portal sohbeti çağıranıyla (kurum anahtarları `general_settings` sahtesinden; gövdede `hisar_channel`
yok), taban profili aynı çağıranla değerlendirme kanalında (çözücü bugünkü genel asistanı yalnızca portal dışı kanala
verir): ikisi aynı SHA'nın tanımı. Kişisel bellek `stores` ile bağlı, kişinin genel sohbet tercihi açık; sandbox
portu `build_eval_runner`'da yok (kod araçları ölçülmez, raporda bilgi satırı). Genel profillerin platform
skill'leri ürünün kendisi (`catalog/skills`, agent-service ile aynı yükleyici; GY kayıt §26 TN26): genel sohbet
talimatına giren biçim skill'leri ve görev skill'leri ölçülen tanımda üretimdekiyle aynı; öbür bench'ler sahte
`SKILLS`'le. Düşünme seviyesi (RE adım 7): `thinking` (`reasoning_dim`; seviyesizde koşucuya bir şey geçmez).
"""
from __future__ import annotations

import json
import time
import tomllib
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import Path

import httpx
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.base import Item
from langgraph.store.memory import InMemoryStore
from reasoning_dim import PLAIN, Thinking

from apps.agent_service.dependencies import CallerKey, PendingAction, StoredAssistant, build_eval_runner
from hisar_core.errors import AppError
from modules.connections.contract import CatalogTool, McpServer
from modules.harness.contract import Channel
from modules.knowledge.contract import DocumentInfo, DocumentText, SearchHit
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import (
    GENERAL_SLUG,
    Definition,
    GeneralAssistantSettings,
    GeneralAssistantSetup,
    GeneralSwitch,
    PlanMode,
    RetrievalMode,
    Skill,
    SkillKind,
)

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

CATALOG_SKILLS = Path(__file__).resolve().parent.parent / "catalog" / "skills"


@cache
def platform_skills() -> Mapping[str, Skill]:
    """Ürünün platform skill'leri (`catalog/skills`, agent-service'in yükleyicisi): genel sohbet profillerinin skill
    kaynağı (GY TN26). Dizin yoksa hata: boş küme ölçülen talimattan skill'leri sessizce düşürürdü."""
    if not CATALOG_SKILLS.is_dir():
        raise RuntimeError(f"platform skill dizini yok: {CATALOG_SKILLS}")
    return load_skills(CATALOG_SKILLS)


# Varsayılan: OS öncesi tanımlar `planning=True` idi; PY K3 bunu `when_needed` okur (aynı tanımın bugünkü karşılığı)
DEFAULT_PLAN = PlanMode.WHEN_NEEDED


def task_definition(instructions: str, *, orchestrator: bool, plan: PlanMode = DEFAULT_PLAN,
                    web: bool = False) -> Definition:
    """Senaryo koşusunun tanımı (tek yer): onaylı yazma, skill'ler, alt görev `orchestrator` ile. `run_chat` aynı
    tanımla koşabilir (`definition=`): tek ve iki turlu öğeler aynı tanımla ölçülür (OS teslim notu 5)."""
    return Definition("strong", instructions, ("web_search",) if web else (), 0.2, max_tool_calls=12,
                      mcp=(CONNECTION,), mcp_write=True, stream=False, plan_mode=plan,
                      subtasks=orchestrator, skills=tuple(SKILLS))


def chat_definition(instructions: str, plan: PlanMode = DEFAULT_PLAN) -> Definition:
    """Portal konuşmasının (AM2) bugünkü tanımı: yazma, skill ve alt görev yok."""
    return Definition("strong", instructions, (), 0.2, max_tool_calls=12, mcp=(CONNECTION,), stream=False,
                      plan_mode=plan)


def step_signals(meta: dict) -> list[dict]:
    """İçeriksiz adımlar: araç adı ve başarılı mı; argüman ve çıktı dönmez."""
    return [{"tool": str(s.get("tool", "")), "ok": bool(s.get("ok"))} for s in meta.get("steps") or ()]


@dataclass(frozen=True)
class AdjustedLimits:
    """`limits.toml` ve üstüne yalnız bu süreçte geçerli değerler (`tool_calls`, KDT3): dosya yazılmaz, kopyalanmaz."""
    path: Path
    values: Mapping[str, int]


LimitsSource = Path | AdjustedLimits


class Limits:
    def __init__(self, source: LimitsSource, overrides: dict[str, int] | None = None) -> None:
        path, values = (source.path, source.values) if isinstance(source, AdjustedLimits) else (source, {})
        sections = tomllib.loads(path.read_text(encoding="utf-8")).values()
        self._values = {k: v for section in sections if isinstance(section, dict) for k, v in section.items()}
        if unknown := set(values) - set(self._values):          # adı değişen sınır sessizce etkisiz kalmasın
            raise ValueError(f"sınır dosyada yok: {', '.join(sorted(unknown))}")
        self._values.update(values)
        self._values.update(overrides or {})      # kurumun açtığı ayar (WA: `web_search_allowed`)

    async def get(self, tenant_id, limit) -> int:
        return self.value(str(limit.value))

    def value(self, key: str) -> int:
        return self._values[key]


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

    async def unknown_before(self, tenant_id, thread_id, connection_slug, tool):
        return False                          # yazma hiç çalışmaz: cevapsız kalan da olmaz


class Store:
    """Asistan deposu sahtesi: tek kayıtlı asistan (`stored`, yoksa hiçbiri) ve genel sohbet ayarı (`general`; yoksa
    sütun varsayılanı: açık, talimatsız, bağlı koleksiyon yok)."""

    def __init__(self, stored, general: GeneralAssistantSetup | None = None) -> None:
        self._stored = stored
        self._general = general or GeneralAssistantSetup(GeneralAssistantSettings())

    async def get(self, tenant_id, slug, version=None):
        return self._stored if self._stored is not None and slug == self._stored.slug else None

    async def general_settings(self, tenant_id) -> GeneralAssistantSetup:
        return self._general

    async def tenant_instructions(self, tenant_id):
        return ""


class FixedSearch:
    """Sahte doküman araması (RM): sorgudan bağımsız, turun sabit parçaları; `hits` her turdan önce yazılır."""

    def __init__(self) -> None:
        self.hits: list[SearchHit] = []

    async def search(self, collection_ids, query, top_k, caller_key, org_token=None) -> list[SearchHit]:
        return self.hits[:top_k]


Corpus = Mapping[str, Sequence[tuple[str, str]]]     # dosya → [(başlık, metin)] (`run_retrieval.sections`)


def document_id(filename: str) -> uuid.UUID:
    """Sahte belgenin kimliği: arama parçası, liste ve okuma aynı kimliği taşır."""
    return uuid.uuid5(uuid.NAMESPACE_URL, filename)


class FixedLibrary:
    """Tek koleksiyonlu kitaplık (RM, GNS): asistana bağlı koleksiyon görünür; `corpus` verilirse liste derlemin bütün
    dosyaları, okuma tam metin (ürünün `PgLibrary` sonucu gibi: dosya adıyla sıralı, bölüm başlıklı). Derlem
    sayfasızdır: sayfa süzgeci verilen okuma, ürünün sorgusundaki gibi boş döner. `corpus` yoksa liste boş, okuma yok
    (`team_bench.TeamLibrary` böyle kalır)."""

    def __init__(self, collection: uuid.UUID, name: str, corpus: Corpus | None = None) -> None:
        self.collection, self._name = collection, name
        self._documents = {document_id(f): DocumentText(
            DocumentInfo(document_id(f), collection, f, None, len(parts)),
            tuple(((heading,), None, text) for heading, text in parts)) for f, parts in sorted((corpus or {}).items())}

    def _own(self, ids) -> tuple[uuid.UUID, ...]:
        return (self.collection,) if ids is None or self.collection in ids else ()

    async def visible_collections(self, tenant_id, groups, requested):
        return self._own(requested)

    async def collection_grants(self, tenant_id, collection_ids):
        return self._own(collection_ids), ()

    async def list_documents(self, tenant_id, collection_ids):
        return [d.info for d in self._documents.values()] if self._own(collection_ids) else []

    async def collection_names(self, tenant_id, collection_ids):
        return (self._name,) if self._own(collection_ids) else ()

    async def read_document(self, tenant_id, collection_ids, groups, document_id, page_from, page_to):
        if page_from is not None or page_to is not None or not self._own(collection_ids):
            return None
        return self._documents.get(document_id)

    async def sample_passages(self, tenant_id, collection_ids, min_chars, limit):
        return []


def _runner(http, model: str, context: int, limits_path: LimitsSource, schemas: list[dict], client: Client, definition,
            web_ports=None, thinking: Thinking = PLAIN):
    stored = StoredAssistant("bench", "Bench", thinking.apply(definition), ())
    web = {} if web_ports is None else {"web_search": web_ports}   # web'siz: çağrı WA öncesiyle aynı (eski çekirdek)
    return build_eval_runner(http, model, context, Limits(limits_path, WEB_ALLOWED if web else None),
                             Directory(schemas), client, Pending(client.calls), Store(stored), SKILLS, InMemorySaver(),
                             **web, **thinking.kwargs())


WEB_ALLOWED = {"web_search_allowed": 1}      # kurum bayrağı (varsayılan 0): verilmezse araç modele hiç verilmez


def _web_ports():
    """Sahte web portları ve turu yazılacak sağlayıcı (WA). `web_bench` yalnızca web'li senaryoda yüklenir: taban
    (`--web off`) WA öncesi çekirdekte de koşar."""
    import web_bench

    return web_bench.ports()


def _caller(key: str) -> CallerKey:
    return CallerKey(key=key, tenant_id=uuid.uuid4(), alias="eval-patterns", team_id="t", purpose="portal-chat",
                     user="eval")


async def run_scenario(http, key: str, model: str, context: int, limits_path: LimitsSource, schemas: list[dict],
                       instructions: str, content: str, respond, *, orchestrator: bool, web=None,
                       plan: PlanMode = DEFAULT_PLAN, thinking: Thinking = PLAIN) -> dict:
    """Bir senaryo koşusu: (araç çağrıları, cevap, alt görev sayısı, içeriksiz adımlar, jeton, süre, hata). `web`:
    sahte web sonucu (`web_bench`; verilirse asistanda `web_search` açık ve kurum bayrağı 1); `web_attempts` modelin
    web araması. `plan`: plan modu (varsayılan bugünkü davranış)."""
    definition = task_definition(instructions, orchestrator=orchestrator, plan=plan, web=web is not None)
    client = Client(respond)
    web_ports, fake = _web_ports() if web is not None else (None, None)
    if fake is not None:
        fake.turn = web
    runner = _runner(http, model, context, limits_path, schemas, client, definition, web_ports, thinking)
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


async def run_chat(http, key: str, model: str, context: int, limits_path: LimitsSource, schemas: list[dict],
                   instructions: str, turns: list[str], respond, on_turn=None, *, plan: PlanMode | None = None,
                   definition: Definition | None = None, thinking: Thinking = PLAIN) -> dict:
    """Portal konuşması (özet kipi, AM2): konuşma servisi gibi saklı özet gövdede gider, özetin kapsadığı iletiler bir
    sonraki turda gönderilmez. Sonuç: (son cevap, turların cevapları sırayla, özet sayısı, kapsanan ileti, pencereden
    düşen ileti, saklanan özetlerin en büyüğünün uzunluğu (karakter; yalnızca sayı, metin dönmez), hata). Ayrıca
    araç çağrıları (`calls`, sırayla) ve tur başına içeriksiz ölçüm (`turns`: adımlar, alt adımlar dahil adım sayısı
    (`step_count`, `run_retrieval`'daki listenin uzunluğuyla aynı tanım), süre, jeton, çağrı sayısı, hata). Tanım:
    `definition` verilirse o (ör. `task_definition`: iki turlu öğe tek turluyla aynı tanımla), yoksa sohbet
    tanımı `plan` ile (varsayılan bugünkü davranış); ikisi birlikte verilmez."""
    if definition is not None and plan is not None:
        raise ValueError("plan tanımın içinde: definition ile plan birlikte verilmez")
    definition = definition or chat_definition(instructions, plan or DEFAULT_PLAN)
    client = Client(respond)
    runner = _runner(http, model, context, limits_path, schemas, client, definition, thinking=thinking)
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
        measured.append({"steps": step_signals(meta), "step_count": len(step_names(meta.get("steps"))),
                         "seconds": round(time.perf_counter() - started, 2), "tokens": usage.get("total_tokens", 0),
                         "calls": len(client.calls) - before, "error": turn_error})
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


async def run_skill_turn(http, key: str, model: str, context: int, limits_path: LimitsSource, instructions: str,
                         content: str, skills: dict, selected: tuple[str, ...]) -> dict:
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
BENCH_MODEL = "assistant:bench"
GENERAL_MODEL = f"assistant:{GENERAL_SLUG}"         # genel asistan (docs/03 › Asistan isteği)
SUB_TASK_PREFIX = "sub_task:"      # plan adımı ve alt görev adımının adı (harness `SUB_TASK_STEP`)


@dataclass(frozen=True)
class GeneralProfile:
    """Genel sohbet profili (GY 5c). `portal` doğru: portal genel sohbeti, kurumun anahtarları `switches`'ten
    (`GeneralSwitch` adları; verilmeyen sütun varsayılanıyla), genel sohbete bağlı koleksiyon sahte kitaplığınki.
    Yanlış: bugünkü genel asistan (taban). Çözücü bugünkü tanımı yalnızca portal dışı kanala verir (GY koşul 2);
    portal sohbetinin aynı çağıranı değerlendirme kanalıyla gelir (`hisar_channel: eval`). Bilinen sapma: talimatın
    ortam bölümündeki "Kanal" satırı (değerlendirme koşusu); raporda yazılır."""
    portal: bool
    switches: Mapping[str, bool] = field(default_factory=dict[str, bool])

    def setup(self, collection: uuid.UUID, thinking: Thinking = PLAIN) -> GeneralAssistantSetup:
        return GeneralAssistantSetup(GeneralAssistantSettings(**thinking.settings(dict(self.switches))), (collection,))

    @property
    def web(self) -> bool:
        """Web aracı ancak kurum bayrağıyla gelir (`WEB_ALLOWED`); anahtar açıksa bayrak da verilir."""
        return self.portal and bool(self.switches.get(GeneralSwitch.WEB_SEARCH.value, False))


class OptedInStore(InMemoryStore):
    """Bellek deposu: kişinin genel sohbet tercihi açık (Belleğim "Genel sohbette hatırla", GY kabul 5). Tercih kaydı
    harness'in sakladığı adla: `user_settings` ad alanı, `settings` anahtarı, `general_chat` alanı (docs/07 › Kişinin
    tercihi); öbür kayıtlar bellek içi depoda."""

    async def aget(self, namespace, key, *, refresh_ttl=None):
        if namespace[:1] == ("user_settings",) and key == "settings":
            now = datetime.now(UTC)
            return Item(value={"general_chat": True}, key=key, namespace=namespace, created_at=now, updated_at=now)
        return await super().aget(namespace, key, refresh_ttl=refresh_ttl)


@dataclass
class RetrievalBench:
    """Arama kipi koşusunun motoru ve sahteleri (RM; GY 5c profilleri)."""
    runner: object
    caller: CallerKey
    model: str
    search: FixedSearch
    web: object | None              # sahte web sağlayıcısı (`web_bench.FakeWeb`) ya da None
    channel: Channel = Channel.PORTAL
    metadata: dict = field(default_factory=dict)      # istek gövdesinin `metadata`'sı (taban: değerlendirme kanalı)

    def body(self, messages: list[dict]) -> dict:
        return {"model": self.model, "stream": False, "messages": messages,
                **({"metadata": dict(self.metadata)} if self.metadata else {})}


def retrieval_bench(http, key: str, model: str, context: int, limits_path: LimitsSource, instructions: str,
                    mode: RetrievalMode, *, web: bool, profile: GeneralProfile | None = None,
                    thinking: Thinking = PLAIN, corpus: Corpus | None = None) -> RetrievalBench:
    """Profilsiz: doküman araçlı kayıtlı asistan, tanım burada (`web`: web aracı ve kurum bayrağı; değilse çağrı WA
    öncesiyle aynı). Profilli: genel asistan çözücüden; web portları profilin web anahtarıyla (`web` yok sayılır).
    `corpus`: sahte kitaplığın listesi ve metinleri (GNS; yoksa kitaplık boş)."""
    search, library = FixedSearch(), FixedLibrary(uuid.uuid4(), "İK politikaları", corpus)
    client = Client(lambda *_: "")
    if profile is not None:
        return _general_bench(http, key, model, context, limits_path, profile, search, library, client, thinking)
    tools = DOCUMENT_TOOLS + (("web_search",) if web else ())
    definition = thinking.apply(Definition("strong", instructions, tools, 0.2, max_tool_calls=8, stream=False,
                                           retrieval_mode=mode))
    stored = StoredAssistant("bench", "İK asistanı", definition, (library.collection,))
    web_ports, fake = _web_ports() if web else (None, None)         # web'siz: çağrı WA öncesiyle aynı
    runner = build_eval_runner(http, model, context, Limits(limits_path, WEB_ALLOWED if web else None), Directory([]),
                               client, Pending(client.calls), Store(stored), SKILLS, InMemorySaver(), search=search,
                               library=library, **({"web_search": web_ports} if web else {}), **thinking.kwargs())
    return RetrievalBench(runner, _caller(key), BENCH_MODEL, search, fake)


def _general_bench(http, key: str, model: str, context: int, limits_path: LimitsSource, profile: GeneralProfile,
                   search: FixedSearch, library: FixedLibrary, client: Client, thinking: Thinking) -> RetrievalBench:
    memory = OptedInStore()

    async def stores(tenant_id, index=None):
        return memory
    web_ports, fake = _web_ports() if profile.web else (None, None)
    limits = MemoryLimits(limits_path, WEB_ALLOWED if profile.web else None)
    runner = build_eval_runner(http, model, context, limits, Directory([]), client, Pending(client.calls),
                               Store(None, profile.setup(library.collection, thinking)), dict(platform_skills()),
                               InMemorySaver(), stores,
                               search=search, library=library, web_search=web_ports, **thinking.kwargs())
    if profile.portal:
        return RetrievalBench(runner, _caller(key), GENERAL_MODEL, search, fake)
    return RetrievalBench(runner, _caller(key), GENERAL_MODEL, search, fake, Channel.EVAL,
                          {"hisar_channel": Channel.EVAL.value})


async def resolved_definition(bench: RetrievalBench) -> dict:
    """Koşunun çözülen tanımı (GY 5c, kayıt §10 koşul 1): motorun kendi çözücüsü (`handle`'ın kullandığı nesne),
    aynı çağıran ve aynı kanal (portal profilinde gövdede `hisar_channel` yok; taban değerlendirme kanalında). Araç
    adları tanımdakiler; bellek ve kod araçları bayraktan (modele gidenler `model_tools`). Skill'ler (GY TN26):
    talimata giren biçim skill'leri ve tanımın görev skill'leri, koşucunun skill kümesinden."""
    # Çözücü koşucunun bileşeni (dışa açık yolu yok); aynı nesne, kopya tanım kurulmaz
    resolver = bench.runner._resolver
    assistant, _, collections = await resolver.resolve(
        bench.caller, bench.model.removeprefix("assistant:"), bench.body([]), bench.channel)
    formats, tasks = skill_view(assistant.system_prompt, assistant.skills, resolver._skills)
    return {"tools": list(assistant.tools), "retrieval_mode": str(assistant.retrieval),
            "format_skills": formats, "task_skills": tasks,
            "require_sources": assistant.require_sources, "temperature": assistant.temperature,
            "plan_mode": str(assistant.plan_mode), "code_exec": assistant.code_exec,
            "user_memory": assistant.user_memory, "collections": len(collections), "channel": str(bench.channel)}


def skill_view(system_prompt: str, tasks, available: Mapping[str, Skill]) -> tuple[list[str], list[str]]:
    """Tanımın skill'leri: talimatta yönergesi bulunan biçim skill'leri (`compose_system_prompt` biçim skill'ini
    yalnızca talimata yazar) ve tanımın görev skill'leri (dizin ve `read_skill`)."""
    formats = sorted(slug for slug, s in available.items()
                     if s.kind == SkillKind.FORMAT and s.instruction.strip() in system_prompt)
    return formats, sorted(s.slug for s in tasks)


async def model_tools(limits_path: LimitsSource, instructions: str, mode: RetrievalMode, *, web: bool,
                      profile: GeneralProfile | None = None, thinking: Thinking = PLAIN) -> dict:
    """Kuru koşu (modelsiz, ağsız): bir "Merhaba" turu sahte geçitle; modele giden araç adları, sıcaklık ve düşünme
    seviyesi (ilk model çağrısı; `thinking`'in yeteneğiyle) ile gövdede `hisar_channel` olmadığı."""
    sent: list[dict] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"id": "dry", "object": "chat.completion", "created": 0, "model": "dry",
                                         "choices": [{"index": 0, "finish_reason": "stop",
                                                      "message": {"role": "assistant", "content": "Merhaba."}}],
                                         "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
    async with httpx.AsyncClient(transport=httpx.MockTransport(answer), base_url="http://dry-run") as http:
        bench = retrieval_bench(http, "dry", "dry", 32768, limits_path, instructions, mode, web=web,
                                profile=profile, thinking=thinking)
        body = bench.body([{"role": "user", "content": "Merhaba"}])
        definition = await resolved_definition(bench)
        await bench.runner.handle(bench.caller, body, run_id=uuid.uuid4())
    first = next((b for b in sent if b.get("tools")), sent[0] if sent else {})
    return {**definition, "model_tools": sorted(t["function"]["name"] for t in first.get("tools") or ()),
            "sent_temperature": first.get("temperature"), "sent_reasoning": first.get("reasoning_effort"),
            "hisar_channel": (body.get("metadata") or {}).get("hisar_channel")}


def step_names(steps) -> list[str]:
    """Adım adları, alt adımlar (plan adımı ve alt görev, `steps`) dahil, sırayla: plan adımı içindeki belge araması
    da arama sayılır (GY kayıt §10 koşul 5)."""
    out: list[str] = []
    for s in steps or ():
        out += [str(s.get("tool", "")), *step_names(s.get("steps"))]
    return out


async def run_retrieval(http, key: str, model: str, context: int, limits_path: LimitsSource, instructions: str,
                        mode: RetrievalMode, turns: list[tuple[str, list[SearchHit]]], on_turn=None,
                        web: list | None = None, profile: GeneralProfile | None = None,
                        thinking: Thinking = PLAIN, corpus: Corpus | None = None) -> dict:
    """Arama kipi (RM): doküman araçlı asistan, sahte arama ve kitaplıkla; çok turlu senaryoda önceki turların cevabı
    geçmişe girer. `on_turn(i)` her turdan önce (ölçüm penceresi). Sonuç son turun: cevap, adım adları (alt adımlar
    dahil), kaynak sayısı, "bulunamadı" işareti, jeton, süre, hata, plan modu ve plan adımı koştu mu. Bir turda motor
    hatası (geçit hataları da `AppError`) olursa koşu o turda durur ve `error` turun numarasıyla döner
    (`turn1:model_timeout`): sonraki tur boş geçmişle puanlanmaz.
    `web`: turların sahte web sonucu (WA, `web_bench`; None = web araması yok, çağrı WA öncesiyle aynı).
    `profile`: genel sohbet profili (GY 5c); tanım çözücüden, web turu verilmeyen senaryoda sıfır sonuç.
    `corpus`: sahte kitaplığın derlemi (GNS)."""
    bench = retrieval_bench(http, key, model, context, limits_path, instructions, mode, web=web is not None,
                            profile=profile, thinking=thinking, corpus=corpus)
    plan = str((await resolved_definition(bench))["plan_mode"]) if profile is not None else str(PlanMode.OFF)
    history, out = [], {}
    for i, (content, hits) in enumerate(turns):
        bench.search.hits = hits
        if bench.web is not None:
            bench.web.turn = web[i] if web is not None and web[i] is not None else []
        if on_turn:
            on_turn(i)
        sent = [*history, {"role": "user", "content": content}]
        started, answer, meta, usage, error = time.perf_counter(), "", {}, {}, None
        try:
            reply = await bench.runner.handle(bench.caller, bench.body(sent), run_id=uuid.uuid4())
            answer = reply.body["choices"][0]["message"].get("content") or ""
            meta, usage = reply.body.get("metadata") or {}, reply.body.get("usage") or {}
        except AppError as exc:
            error = f"turn{i + 1}:{exc.code}"
        history = [*sent, {"role": "assistant", "content": answer}]
        names = step_names(meta.get("steps"))
        out = {"answer": answer, "error": error, "steps": names, "sources": len(meta.get("sources") or ()),
               "not_found": bool(meta.get("not_found")), "tokens": usage.get("total_tokens", 0),
               "seconds": round(time.perf_counter() - started, 2), "history": history[:-1], "plan_mode": plan,
               "planned": any(n.startswith(SUB_TASK_PREFIX) for n in names)}
        if error:
            break
    return out


class MemoryLimits(Limits):
    """Bellek ölçümü bellek içi depoyla: saklama süresi kapalı (`InMemoryStore` TTL desteklemez)."""

    async def get(self, tenant_id, limit) -> int:
        return 0 if str(limit.value) == "memory_retention_days" else await super().get(tenant_id, limit)


async def run_memory_turn(http, key: str, model: str, context: int, limits_path: LimitsSource, schemas: list[dict],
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

