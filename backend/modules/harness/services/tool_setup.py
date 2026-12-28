"""Bir çalıştırmanın araçlarının kurulumu (H20 adım 3): bağlı sistem araçları (katalog, anlamsal seçim, `search_tools`
yedeği; ADR-048), kod çalıştırma (ADR-042), çıktı teslimi, önden arama, ipuçları."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import datetime
from typing import Any, Literal

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.connections.contract import TOOL_OVERHEAD_TOKENS
from modules.harness.contract import Channel
from modules.harness.domain import run_trail, tool_result
from modules.harness.domain.agent import AgentResult, Step
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.attachments import Attachment
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.context import current_question
from modules.harness.domain.file_quota import FileQuota
from modules.harness.domain.policy import (
    browser_tools_allowed,
    code_network_allowed,
    code_tools_allowed,
    web_search_allowed,
)
from modules.harness.domain.presentation import CREATE_PRESENTATION
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.tool_result import ToolStatus
from modules.harness.domain.web_search import WEB_SEARCH
from modules.harness.ports import (
    BrowserMcp,
    CatalogTool,
    FileStore,
    GeneratedFile,
    McpTools,
    ModelGateway,
    Sandbox,
    SandboxPolicy,
    TenantLimits,
    ToolCatalog,
)
from modules.harness.services.browser_tools import BrowserTools
from modules.harness.services.code_tools import CodeTools
from modules.harness.services.presentation_tool import PresentationPorts, PresentationTool
from modules.harness.services.token_budget import TOKEN_COUNTER
from modules.harness.services.tool_middleware import public_args
from modules.harness.services.toolbox import McpBinding, Toolbox, ToolError
from modules.harness.services.web_search_tool import WebSearchPorts, WebSearchTool
from modules.sandbox.contract import WorkspaceSpec

log = logging.getLogger("hisar.agent")
CODE_ENVIRONMENT = ("Kod çalıştırabilirsin (run_code; Python ya da bash) — yalıtılmış çalışma alanı /workspace, "
                    "ağ yok, paket kurulamaz. Kullanıcının eklediği dosyalar input/, seçili skill'lerin dosyaları "
                    "skills/<ad>/ altında. Kullanıcıya verilecek dosyaları (Excel, PDF, grafik) output/ klasörüne yaz; "
                    "cevap bitince indirme olarak sunulur. Hesap ve veri işlemeyi tahminle değil kodla yap: dosya ya "
                    "da hesap istendiğinde run_code'ı çağırmadan cevap verme; dosyayı üretmeden bağlantı yazma.")
DELEGATE_TOOL = "ask_assistant"      # alt asistan (ADR-047)
SEARCH_TOOLS = "search_tools"           # araç kataloğunda arama (ADR-048)
SEARCH_WORD_MIN = 2                     # gömmesiz aramada bundan kısa kelime eşleşmez
Blocked = Literal["none", "some", "all"]   # erişimle (YT3 K9) düşen bağlantı: hiçbiri · bir kısmı · hepsi
SEARCH_TOOLS_SCHEMA = {"type": "function", "function": {
    "name": SEARCH_TOOLS,
    "description": ("Bağlı sistemlerde, elindeki araçlarla yapamadığın iş için araç arar (ör. 'izin talebi oluştur', "
                    "'müşteri sözleşmesi bul'). Bulunan araçlar bir sonraki adımda kullanılabilir olur."),
    "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "Yapılacak iş"}},
                   "required": ["query"]}}}
BUILTIN_HINTS: dict[str, dict[str, str]] = {
    "search_documents": {"empty": "Farklı anahtar kelimelerle ya da daha genel bir ifadeyle bir kez daha ara."},
    "list_documents": {"empty": "Asistanın erişebildiği hazır doküman yok; bunu kullanıcıya söyle."},
}


class ToolSetup:
    def __init__(self, models: ModelGateway, limits: TenantLimits, model_name: Callable[[str], str],
                 mcp_directory: ToolCatalog | None, mcp_tools: McpTools | None,
                 mcp_hints: dict[str, dict[str, str]], sandbox: Sandbox | None,
                 files: FileStore | None, sandbox_domains: SandboxPolicy | None,
                 browser: BrowserMcp | None = None, web_search: WebSearchPorts | None = None,
                 local_now: Callable[[uuid.UUID], Awaitable[datetime]] | None = None,
                 presentation: PresentationPorts | None = None) -> None:
        """`web_search`: kurulumun web araması (WA); `local_now`: kurumun saati (sayaç dönemi); `presentation`:
        kurulumun sunum motoru bağı (SM; docgen bağlı değilse None)."""
        self._models, self._limits, self._model_name = models, limits, model_name
        self._mcp_directory, self._mcp_tools, self._mcp_hints = mcp_directory, mcp_tools, mcp_hints
        self._sandbox, self._files, self._sandbox_domains = sandbox, files, sandbox_domains
        self._browser = browser
        self._web_search, self._local_now = web_search, local_now
        self._presentation = presentation

    async def code_tools(self, ctx: RunContext, assistant: AssistantDefinition,
                         attachments: list[Attachment], depth: int = 0) -> CodeTools | None:
        """Kod çalıştırma araçları (ADR-042): asistanda açık ve sandbox bağlıysa (her kanalda, görevde de). Oturum
        tembel açılır; ağı kurumun izin listesiyle, değerlendirmede ağsız (`code_network_allowed`)."""
        caller = ctx.caller
        if self._sandbox is None or not code_tools_allowed(assistant_code_exec=assistant.code_exec):
            return None
        tenant = caller.tenant_id
        get = self._limits.get
        limits = {"cpu_millis": await get(tenant, Limit.SANDBOX_CPU_MILLIS),
                  "memory_mb": await get(tenant, Limit.SANDBOX_MEMORY_MB),
                  "pids": await get(tenant, Limit.SANDBOX_PIDS), "disk_mb": await get(tenant, Limit.SANDBOX_DISK_MB),
                  "exec_timeout_s": await get(tenant, Limit.SANDBOX_EXEC_TIMEOUT_S),
                  "ttl_s": await get(tenant, Limit.SANDBOX_SESSION_TTL_S)}
        files = self._files
        inline = ctx.inline_files

        async def inputs() -> dict[str, bytes]:
            out: dict[str, bytes] = {}
            for skill in assistant.skills:              # görev skill'lerinin dosyaları (betikler dahil)
                for path, content in skill.files:
                    out[f"skills/{skill.slug}/{path}"] = content.encode()
            for a in attachments:                       # ham ek yalnızca portal sohbetinde ve kiracı önekinde
                if a.raw_key and files is not None and caller.is_portal_chat:
                    data = await files.read_attachment(tenant, a.raw_key)
                    if data is not None:
                        out[f"input/{safe_name(a.name)}"] = data
            for name, data in inline.items():           # çalıştırma API'sinin girdi dosyaları (ADR-046)
                out[f"input/{safe_name(name)}"] = data
            return out

        domains: tuple[str, ...] = ()
        if self._sandbox_domains is not None and code_network_allowed(ctx.channel,
                                                                      assistant_network=assistant.code_network):
            domains = (await self._sandbox_domains.list(tenant))[:await get(tenant, Limit.SANDBOX_DOMAINS_PER_TENANT)]
        workspace = None
        # Kalıcı alan yalnızca kök çalıştırmada: alt asistanlar (paralel olabilir) konuşmanın alanına yazmaz
        workspace_id = ctx.workspace_id if depth == 0 else None
        if workspace_id is not None:
            workspace = WorkspaceSpec(workspace_id, await get(tenant, Limit.SANDBOX_WORKSPACE_MB),
                                      60 * await get(tenant, Limit.SANDBOX_WORKSPACE_TTL_MIN),
                                      await get(tenant, Limit.SANDBOX_WORKSPACES_PER_TENANT))
        return CodeTools(self._sandbox, tenant, limits, await get(tenant, Limit.SANDBOX_CONCURRENCY), inputs,
                         limits["exec_timeout_s"], domains, workspace,
                         output_chars=await get(tenant, Limit.CODE_OUTPUT_CHARS))

    async def browser_tools(self, ctx: RunContext, assistant: AssistantDefinition,
                            *, write: bool) -> BrowserTools | None:
        """Web tarayıcısı (TA, ADR-078): asistanda açık, kanal izinli, sandbox ve MCP istemcisi bağlı ve kurumun izin
        listesi boş değilse (tarayıcı ağsız açılmaz); değerlendirmenin kayıt kipinde verilmez (DAK S1). Oturum ilk
        tarayıcı aracında açılır."""
        if self._sandbox is None or self._browser is None or self._sandbox_domains is None \
                or not browser_tools_allowed(ctx.channel, assistant_browser=assistant.browser,
                                             recording=ctx.record_mode):
            return None
        tenant, get = ctx.caller.tenant_id, self._limits.get
        domains = (await self._sandbox_domains.list(tenant))[:await get(tenant, Limit.SANDBOX_DOMAINS_PER_TENANT)]
        if not domains:
            log.info("agent.browser_no_domains")
            return None
        limits = {"cpu_millis": await get(tenant, Limit.SANDBOX_CPU_MILLIS),
                  "memory_mb": await get(tenant, Limit.SANDBOX_MEMORY_MB),
                  "pids": await get(tenant, Limit.SANDBOX_PIDS), "disk_mb": await get(tenant, Limit.SANDBOX_DISK_MB),
                  "exec_timeout_s": await get(tenant, Limit.SANDBOX_EXEC_TIMEOUT_S),
                  "ttl_s": await get(tenant, Limit.SANDBOX_SESSION_TTL_S)}
        return BrowserTools(self._sandbox, self._browser, tenant, limits, await get(tenant, Limit.SANDBOX_CONCURRENCY),
                            tuple(domains), await get(tenant, Limit.BROWSER_RESULT_CHARS), write=write)

    async def web_search(self, ctx: RunContext, assistant: AssistantDefinition, timeout_s: int) -> WebSearchTool | None:
        """Web araması (WA, ADR-107): hepsi birlikte — kurulumda açık (bayrak, anahtar, vekil ve maskeleyici:
        `WebSearchPorts`), tanımda `web_search`, kanal izinli (alt asistan ve alt görev kökün kanalıyla) ve kurum
        açmış (`web_search_allowed`, varsayılan kapalı). Biri yoksa araç modele hiç verilmez."""
        if self._web_search is None or self._local_now is None or WEB_SEARCH not in assistant.tools \
                or not web_search_allowed(ctx.channel):
            return None
        tenant = ctx.caller.tenant_id
        if not await self._limits.get(tenant, Limit.WEB_SEARCH_ALLOWED):
            log.info("agent.web_search_off")
            return None
        return WebSearchTool(self._web_search, self._limits, self._local_now, tenant, assistant.slug, timeout_s)

    async def presentation(self, ctx: RunContext, assistant: AssistantDefinition, result: AgentResult,
                           quota: FileQuota) -> PresentationTool | None:
        """Sunum (SM, ADR-108; GY kabul 10): kurulumda docgen bağlı (`PresentationPorts`, üst kapı), tanımda
        `create_presentation`, teslim kanalı var (`saver`: portal, önizleme, API, gömme; değerlendirme, görev ve seste
        yok) ve kurum açmış (`presentations_allowed`, kurumun kararı). Biri yoksa araç modele hiç verilmez. Kurum
        kapısının tek yeri burası: kök, alt asistan, alt görev ve plan adımı bu çağrıdan geçer; okuma hatası yutulmaz
        (koşu düşer, "açık"a düşmez). Dosya `result`'a eklenir (alt asistanda biriken sonuç; köke `absorb` taşır);
        sayı koşu toplamına (`quota`, kök ve alt koşular ortak)."""
        if self._presentation is None or CREATE_PRESENTATION not in assistant.tools:
            return None
        save = self.saver(ctx, assistant)
        if save is None:
            return None
        if not await self._limits.get(ctx.caller.tenant_id, Limit.PRESENTATIONS_ALLOWED):
            log.info("agent.presentation_off")
            return None
        return PresentationTool(self._presentation, self._limits, ctx.caller.tenant_id, save, result, quota)

    def saver(self, ctx: RunContext, assistant: AssistantDefinition):
        """Çıktı teslimi: sahibi bilinen çağrıya (portal kullanıcısı, API anahtarı, gömme ziyaretçisi / oturumu);
        değerlendirmede teslim yok."""
        owner = ctx.owner or ctx.caller.user
        if (self._files is None or owner is None
                or ctx.channel not in (Channel.PORTAL, Channel.PREVIEW, Channel.API, Channel.EMBED)):
            return None
        files, tenant, run_id = self._files, ctx.caller.tenant_id, ctx.run_id

        async def save(name: str, data: bytes, content_type: str):
            days = await self._limits.get(tenant, Limit.SANDBOX_OUTPUT_RETENTION_DAYS)
            return await files.save_generated(tenant, owner, assistant.slug, name, data, content_type, days,
                                              run_id=run_id)
        return save

    async def run_files(self, ctx: RunContext) -> list[GeneratedFile]:
        """Kurtarılan koşunun düşmeden önce teslim ettiği dosyalar (CY)."""
        if self._files is None or ctx.run_id is None:
            return []
        return await self._files.run_files(ctx.caller.tenant_id, ctx.run_id)

    async def mcp_bindings(self, ctx: RunContext, assistant: AssistantDefinition, *, allow_write: bool = False,
                           question: str = "") -> tuple[dict[str, McpBinding], dict[str, McpBinding], Blocked]:
        """Asistanın onaylı bağlantılarında kurumca açılmış araçlar, **katalogdan** (ADR-048; canlı listeleme yok).
        Yazma araçları (ADR-040) yalnızca `allow_write` iken ve etkin yazma kümesindeki bağlantıda (ARC); ötekinin yazma
        aracı yedekte de, aramada da yok. Dönüş: (modele verilenler, yedek — `search_tools` ile açılır, erişimle düşen
        bağlantı: `none` | `some` | `all`). Araç sayısı `tools_selected_per_run`'ı aşarsa soruya anlamsal yakınlıkla
        seçilir.
        Ajan kullanıcıyı aşmaz (YT3 K9): çağıranın kullanamadığı (grubu dışındaki) bağlantının araçları modele hiç
        verilmez — yedekte de, aramada da yok; ortam bölümü bunu ulaşılamayan sistemden ayrı söyler (ad vermeden).
        Her koşuda güncel kayıttan (görevde sahibin o anki grupları)."""
        if not assistant.mcp or self._mcp_directory is None or self._mcp_tools is None:
            return {}, {}, "none"
        caller = ctx.caller
        tenant = caller.tenant_id
        approved = await self._mcp_directory.approved(tenant, assistant.mcp)
        servers = [s for s in approved if caller.may_use(s.allowed_groups)]
        blocked: Blocked = "none" if len(servers) == len(approved) else "some" if servers else "all"
        if not servers:
            return {}, {}, blocked
        by_slug = {s.slug: s for s in servers}
        catalog = list(await self._mcp_directory.tools(tenant, assistant.mcp))
        recorded = ctx.recorded
        if recorded is not None:
            # Değerlendirme (ADR-047): kayıtlı şema katalogdakinin yerine geçer, katalogda olmayan kayıt da eklenir
            snap = {(t.connection, t.tool): t for t in recorded.tools}
            known = {(t.connection, t.name) for t in catalog}
            catalog = [replace(t, description=snap[(t.connection, t.name)].description,
                               input_schema=snap[(t.connection, t.name)].input_schema)
                       if (t.connection, t.name) in snap else t for t in catalog] + [
                CatalogTool(c, n, x.description, x.input_schema, False) for (c, n), x in snap.items()
                if (c, n) not in known and c in by_slug]
        writable = set(assistant.write_connections) if allow_write else set[str]()
        bindings: dict[str, McpBinding] = {}
        embedded: set[str] = set()
        for t in catalog:
            server = by_slug.get(t.connection)
            if server is None:
                continue
            write = t.name in server.write_tools
            if write and server.slug not in writable:
                continue
            short = re.sub(r"[^A-Za-z0-9_-]", "_", f"{server.slug}__{t.name}")[:64]
            # Karma kipte yazma aracı kullanıcı kimlikli ikinci sunucudan (ADR-072)
            bindings[short] = McpBinding(f"{server.server_for(write=write)}-{t.name}", server.name, t.name,
                                         t.description, t.input_schema or {"type": "object"}, server.slug, write,
                                         server.context, server.catalog_slug, server.per_user(write=write), t.title)
            if t.embedded:
                embedded.add(short)
        cap = await self._limits.get(tenant, Limit.TOOLS_SELECTED_PER_RUN)
        if len(bindings) <= cap:
            return bindings, {}, blocked
        order = await self.rank(caller, assistant, bindings, question, cap)
        # Gömmesi henüz olmayan (yeni) araçlar sıralanamaz: kalan yere eklenir
        order += [k for k in bindings if k not in embedded and k not in order][:max(0, cap - len(order))]
        chosen = {k: bindings[k] for k in order[:cap]}
        log.info("agent.tools_selected", extra={"total": len(bindings), "selected": len(chosen)})
        return chosen, {k: v for k, v in bindings.items() if k not in chosen}, blocked

    async def rank(self, caller: CallerKey, assistant: AssistantDefinition, bindings: dict[str, McpBinding],
                    query: str, limit: int, *, floor: bool = True) -> list[str]:
        """Sorgu gömmesi (müşterinin anahtarı) + katalogda kosinüs sırası; eşik altı elenir. Gömme yoksa boş."""
        if not query.strip() or self._mcp_directory is None:
            return []
        try:
            vector = await self._models.embed(caller, self._model_name("embedding"), query[-2000:])
        except AppError:
            log.warning("agent.tool_select_unavailable")
            return []
        threshold = (await self._limits.get(caller.tenant_id, Limit.TOOL_SELECT_MIN_SCORE)) / 100 if floor else -1
        by_key = {(b.connection_slug, b.tool): k for k, b in bindings.items()}
        ranked = await self._mcp_directory.rank(caller.tenant_id, assistant.mcp, vector, limit * 3 + len(bindings))
        return [by_key[(slug, name)] for slug, name, score in ranked
                if (slug, name) in by_key and score >= threshold][:limit]

    async def search_reserve(self, caller: CallerKey, assistant: AssistantDefinition,
                              reserve: dict[str, McpBinding], query: str) -> list[str]:
        """`search_tools`: yedekteki araçlar içinde anlamsal arama; gömme yoksa ad / açıklama eşleşmesi."""
        top = await self._limits.get(caller.tenant_id, Limit.SEARCH_TOOLS_RESULTS)
        found = await self.rank(caller, assistant, reserve, query, top, floor=False)
        if found:
            return found
        words = [w for w in re.split(r"\W+", query.lower()) if len(w) > SEARCH_WORD_MIN]
        hits = [k for k, b in reserve.items() if any(w in f"{b.tool} {b.description}".lower() for w in words)]
        return hits[:top]

    def hint(self, binding: McpBinding | None, name: str, status: str) -> str | None:
        """Boş sonuç / hata ipucu: bağlı sistemde katalog kartından, yerleşik araçta sabit."""
        if status not in (ToolStatus.EMPTY, ToolStatus.ERROR):
            return None
        if binding is not None:
            return self._mcp_hints.get(binding.catalog_slug or "", {}).get(status)
        return BUILTIN_HINTS.get(name, {}).get(status)

    @staticmethod
    async def prefetch(toolbox: Toolbox, result: AgentResult, messages: list[dict[str, Any]], timeout_s: int,
                       run: str | None = None) -> list[dict[str, Any]]:
        """İlk aramayı ajan yapar; model sonucu bir araç çağrısı gibi görür (yeniden arama yapabilir)."""
        args = {"query": current_question(messages)[-500:]}   # en yeni söz korunur
        cited, error = len(toolbox.sources), None
        try:
            output, ok = await asyncio.wait_for(toolbox.run("search_documents", args), timeout=timeout_s), True
        except (ToolError, AppError, TimeoutError) as exc:
            output, ok = f"Araç başarısız: {getattr(exc, 'message', None) or exc or 'zaman aşımı'}", False
            error = "timeout" if isinstance(exc, TimeoutError) else "failed"
        outcome = tool_result.classify(output, failed=not ok)
        output = tool_result.render(outcome, output, BUILTIN_HINTS["search_documents"].get(outcome.status))
        step = Step("search_documents", public_args(args), ok, error, empty=outcome.status == ToolStatus.EMPTY)
        result.steps.append(step)
        log.info("agent.tool", extra={"tool": "search_documents", "ok": ok, "prefetch": True})
        call_id = f"prefetch-{uuid.uuid4().hex[:12]}"           # thread'de her koşunun kendi çağrısı
        return [*messages,
                {"role": "assistant", "content": "", "hisar_injected": True,
                 "tool_calls": [{"id": call_id, "type": "function", "function": {
                     "name": "search_documents", "arguments": json.dumps(args, ensure_ascii=False)}}]},
                {"role": "tool", "tool_call_id": call_id, "content": output,
                 "artifact": run_trail.pack([step], toolbox.sources[cited:], [], run)}]


def fit_tool_schemas(mcp: dict[str, McpBinding], cap_tokens: int) -> tuple[dict[str, McpBinding], int]:
    """Seçim sırasıyla (ADR-048), şemaları bütçeye sığan araçlar; (kalanlar, düşen sayısı)."""
    kept: dict[str, McpBinding] = {}
    used = 0
    for name, b in mcp.items():
        tool = {"name": name, "description": b.description, "parameters": b.schema}
        cost = TOKEN_COUNTER([], tools=[tool]) + TOOL_OVERHEAD_TOKENS
        if used + cost <= cap_tokens:
            kept[name] = b
            used += cost
    return kept, len(mcp) - len(kept)


def safe_name(name: str) -> str:
    base = re.sub(r"[^A-Za-z0-9ÇĞİÖŞÜçğıöşü._ -]", "_", name.rsplit("/", 1)[-1]).strip(" .") or "dosya"
    return base[:120]


def delegate_schema(delegates: dict[str, str]) -> dict[str, Any]:
    """`ask_assistant`: kurumun başka asistanına soru (ADR-047). Açıklama, yöneticinin "ne zaman" metinlerinden."""
    when = "; ".join(f"{slug}: {text}" for slug, text in delegates.items())
    return {"type": "function", "function": {
        "name": DELEGATE_TOOL,
        "description": ("Kurumun başka bir asistanına soru sorar ya da iş verir ve cevabını döndürür. Birden çok "
                        "asistana aynı anda sorabilirsin. Yazma gerektiren işlemi kullanıcının onayına sunar. "
                        f"Ne zaman: {when}")[:1000],
        "parameters": {"type": "object", "properties": {
            "assistant": {"type": "string", "enum": list(delegates), "description": "Asistanın kısa adı"},
            "question": {"type": "string", "description": "Asistana sorulacak, kendi başına anlaşılır soru"}},
            "required": ["assistant", "question"]}}}
