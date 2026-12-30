"""Yerleşik salt okunur araçlar (docs/07): şema + yürütme + kaynak numaralama.

Araç çıktısı modele gider, loga gitmez (ANAYASA §7.7). Kaynak numaraları bir çalıştırma boyunca
süreklidir: modelin [n] atıfları cevaptaki metadata.sources ile eşleşir.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from modules.connections.contract import MCP_CALL_TIMEOUT_S
from modules.harness.domain import browser as web
from modules.harness.domain.agent import Source
from modules.harness.domain.calculator import HELP, CalculationError
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.four_eyes import NoReplyError
from modules.harness.domain.presentation import CREATE_PRESENTATION
from modules.harness.domain.prompt import SKILL_TOOL
from modules.harness.domain.web_search import SCHEMA as WEB_SEARCH_SCHEMA
from modules.harness.domain.web_search import WEB_SEARCH
from modules.harness.ports import Calculator, Library, McpTools, SearchGateway
from modules.harness.services.browser_tools import BrowserToolError, BrowserTools
from modules.harness.services.call_trail import note_raw, note_titles
from modules.harness.services.code_tools import CODE_TOOLS, CodeToolError, CodeTools
from modules.harness.services.presentation_tool import PresentationFailedError, PresentationTool
from modules.harness.services.web_search_tool import WebSearchFailedError, WebSearchTool
from modules.studio.contract import Skill

SEARCH_TOP_K_MAX = 8

SCHEMAS: dict[str, dict[str, Any]] = {
    "search_documents": {
        "description": "Kurumun dokümanlarında anlamsal ve kelime araması yapar; en ilgili parçaları kaynak "
                       "numarası, dosya adı, bölüm ve sayfa bilgisiyle döner. Kuruma özgü bilgi gerektiğinde "
                       "kullan.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Aranacak soru veya anahtar kelimeler (Türkçe)"},
            "top_k": {"type": "integer", "description": "Kaç parça (1-8, varsayılan 6)"},
        }, "required": ["query"]},
    },
    "list_documents": {
        "description": "Asistanın erişebildiği hazır dokümanları kimlik, dosya adı ve sayfa sayısıyla listeler. "
                       "Hangi dokümanların olduğunu öğrenmek için kullan.",
        "parameters": {"type": "object", "properties": {}},
    },
    "get_document": {
        "description": "Bir dokümanın metnini bölüm başlıklarıyla döner; istenirse sayfa aralığıyla sınırlanır. "
                       "Arama parçaları yetmediğinde, belge kimliği list_documents veya aramadan alınarak kullanılır.",
        "parameters": {"type": "object", "properties": {
            "document_id": {"type": "string", "description": "Doküman kimliği (uuid)"},
            "page_from": {"type": "integer"}, "page_to": {"type": "integer"},
        }, "required": ["document_id"]},
    },
    "calculate": {
        "description": "Tarih, süre ve sayı hesabını kesin yapar; hesap gerektiğinde kullan. " + HELP,
        "parameters": {"type": "object", "properties": {
            "expression": {"type": "string", "description": "Örn: gun_ekle(ay_ekle(tarih('2024-03-14'), 36), -90)"},
        }, "required": ["expression"]},
    },
}


def skill_schema(skills: tuple[Skill, ...]) -> dict[str, Any]:
    """`read_skill` (ADR-045): seçili görev skill'inin yönergesi ya da ek dosyası. Yalnızca okuma."""
    files = sorted({p for k in skills for p, _ in k.files})
    props: dict[str, Any] = {"name": {"type": "string", "enum": [k.slug for k in skills],
                          "description": "Yüklenecek skill'in kısa adı (talimattaki Skill'ler listesinden)"}}
    if files:
        props["file"] = {"type": "string", "description": "İsteğe bağlı: skill'in ek dosyası (yönergede adı geçer)"}
    return {"type": "function", "function": {
        "name": SKILL_TOOL,
        "description": "Bir görev skill'inin yönergesini yükler. İlgili işe başlamadan önce çağır.",
        "parameters": {"type": "object", "properties": props, "required": ["name"]}}}


class ToolError(Exception):
    """Modele "araç başarısız" olarak döner; döngü sürer."""


@dataclass(frozen=True)
class McpBinding:
    """Modele verilen MCP aracı: kısa ad → LiteLLM'deki ad (ADR-021)."""
    litellm_name: str
    connection: str           # bağlantının görünen adı
    tool: str
    description: str
    schema: dict[str, Any]
    connection_slug: str = ""
    write: bool = False       # onaylı yazma aracı (ADR-040): yalnızca kullanıcı onayından sonra çalışır
    context: str | None = None  # kurumun bağlantı bilgisi (site, varsayılan proje…)
    catalog_slug: str | None = None  # katalog kartı (adım etiketi ve onay kartı)
    per_user: bool = False    # kullanıcının kendi hesabıyla (ADR-072): bağlı değilse "hesabını bağla"
    title: str | None = None  # sunucunun verdiği okunur ad (adım etiketi, katalogda yoksa)

    @property
    def step(self) -> str:
        return f"mcp:{self.connection}/{self.tool}"


class Toolbox:
    def __init__(self, caller: CallerKey, tools: tuple[str, ...], collection_ids: tuple[UUID, ...],
                 search: SearchGateway, library: Library,
                 mcp: dict[str, McpBinding] | None = None, mcp_client: McpTools | None = None,
                 skills: tuple[Skill, ...] = (), code: CodeTools | None = None,
                 calculator: Calculator | None = None, browser: BrowserTools | None = None,
                 *, document_chars: int, web_search: WebSearchTool | None = None,
                 presentation: PresentationTool | None = None) -> None:
        """`document_chars`: get_document sonucunun modele giden metni (kısıt `document_result_chars`).
        `web_search`: web araması (WA) bu koşuda verildiyse (kurulum, kurum, tanım, kanal; `ToolSetup`).
        `presentation`: sunum aracı (SM) bu koşuda verildiyse (kurulum, tanım, teslim kanalı; `ToolSetup`)."""
        self._caller, self._names, self._collections = caller, tools, collection_ids
        self._calculator, self._document_chars = calculator, document_chars
        self._code = code
        self._browser = browser
        self._web_search = web_search
        self._presentation = presentation
        # Tarayıcı araçları (TA): yazanlar WriteGate'e yazma bağlaması olarak görünür (onay kartı, görev kademesi)
        self._web = {n: McpBinding("", web.CONNECTION, n, s["description"], s["parameters"], web.CONNECTION_SLUG,
                                   write=n in web.WRITE, catalog_slug=web.CONNECTION_SLUG)
                     for n, s in browser.tools().items()} if browser else {}
        self._skills = {k.slug: k for k in skills}
        self._search, self._library = search, library
        self._mcp, self._mcp_client = mcp or {}, mcp_client
        self.sources: list[Source] = []
        self._source_index: dict[tuple[UUID, tuple[str, ...], int | None], int] = {}

    @property
    def portal(self) -> bool:
        return self._caller.is_portal_chat

    def schemas(self) -> list[dict[str, Any]]:
        builtin = [{"type": "function", "function": {"name": n, **SCHEMAS[n]}} for n in self._names if n in SCHEMAS]
        if self._skills:
            builtin.append(skill_schema(tuple(self._skills.values())))
        if self._code is not None:
            builtin.extend(self._code.schemas())
        if self._browser is not None:
            builtin.extend(self._browser.schemas())
        if self._web_search is not None:
            builtin.append(WEB_SEARCH_SCHEMA)
        if self._presentation is not None:
            builtin.append(self._presentation.schema())
        return builtin + [{"type": "function", "function": {
            "name": n, "description": f"[{b.connection}] {b.description}"[:1000], "parameters": b.schema}}
            for n, b in self._mcp.items()]

    def timeout_for(self, name: str, default: float) -> float:
        """Araç katmanının süre sınırı: genel `tool_call_timeout_s`; sunum aracında docgen istemcisinin kendi süresi
        daha uzunsa o (çizim genel sınırla kesilmez; istemcinin süresi dolunca Türkçe araç hatası, SM);
        kod aracında sıra + açılış + komut (her pay içeride ayrı kesilir, CAK).
        Bağlı sistem çağrısında geçidinkini aşmaz: geçit önce keserse cevapsızlık sıradan hatadan ayrılamaz (CY2)."""
        if name == CREATE_PRESENTATION and self._presentation is not None:
            return max(default, self._presentation.timeout_s)
        if name in CODE_TOOLS and self._code is not None:
            return max(default, self._code.timeout_s)
        return min(default, MCP_CALL_TIMEOUT_S) if name in self._mcp else default

    def step_name(self, name: str, args: dict[str, Any] | None = None) -> str:
        if name == SKILL_TOOL:
            skill = self._skills.get(str((args or {}).get("name", "")))
            return f"skill:{skill.name}" if skill else SKILL_TOOL
        binding = self.binding(name)
        return binding.step if binding is not None else name

    def binding(self, name: str) -> McpBinding | None:
        return self._mcp.get(name) or self._web.get(name)

    def networked(self, name: str) -> bool:
        """Ağa çıkabilen kod çalıştırma mı (ADR-053 izin listesi)."""
        return name == "run_code" and self._code is not None and self._code.network

    def label_of(self, step: str) -> tuple[str | None, str | None]:
        """Adımın katalog kartı ve sunucu başlığı (okunur ad ön yüzde katalog etiketinden); yalnızca portal."""
        if not self.portal:
            return None, None
        binding = next((b for b in (*self._mcp.values(), *self._web.values()) if b.step == step), None)
        return (binding.catalog_slug, binding.title) if binding is not None else (None, None)

    def add_mcp(self, bindings: dict[str, McpBinding]) -> None:
        """`search_tools` ile açılan araçlar (ADR-048): bu çalıştırmada çağrılabilir."""
        self._mcp.update(bindings)

    async def run(self, name: str, args: dict[str, Any], *, confirmed: bool = False) -> str:
        if name in self._mcp and self._mcp[name].write and not confirmed:
            raise ToolError("yazma aracı yalnızca kullanıcı onayıyla çalışır")     # emniyet: ajan önce önerir
        if name in self._mcp and self._mcp_client is not None:
            return await self._run_mcp(self._mcp_client, name, args)
        if name in self._web and self._browser is not None:
            if self._web[name].write and not confirmed:
                raise ToolError("yazma aracı yalnızca kullanıcı onayıyla çalışır")
            try:
                return await self._browser.run(name, args)
            except BrowserToolError as exc:
                raise ToolError(str(exc)) from None
        if name in (WEB_SEARCH, CREATE_PRESENTATION):
            return await self._run_service(name, args)
        if name == SKILL_TOOL and self._skills:
            return self._read_skill(args)
        if name in CODE_TOOLS and self._code is not None:
            try:
                text, _ = await self._code.run(name, args)
            except CodeToolError as exc:
                raise ToolError(str(exc)) from None
            return text
        if name not in self._names or name not in SCHEMAS:
            raise ToolError(f"Bilinmeyen araç: {name}")
        return await self._run_builtin(name, args)

    async def _run_service(self, name: str, args: dict[str, Any]) -> str:
        """Platform servisine giden yerleşik araçlar: web araması (WA) ve sunum (SM); koşuda verilmediyse bilinmeyen."""
        try:
            if name == WEB_SEARCH and self._web_search is not None:
                return await self._web_search.run(args)
            if name == CREATE_PRESENTATION and self._presentation is not None:
                return await self._presentation.run(args)
        except (WebSearchFailedError, PresentationFailedError) as exc:
            raise ToolError(exc.message) from None
        raise ToolError(f"Bilinmeyen araç: {name}")

    async def _run_mcp(self, client: McpTools, name: str, args: dict[str, Any]) -> str:
        binding = self._mcp[name]
        try:
            text, failed = await client.call(self._caller, binding.litellm_name, args, per_user=binding.per_user)
        except NoReplyError as exc:
            if binding.write or exc.text is None:
                raise
            text, failed = exc.text, True            # okumada cevapsızlık sıradan araç hatası
        if failed:
            note_raw(text)
            raise ToolError(text[:300] or "bağlı sistem hata döndü")
        return text or "Sonuç boş."

    async def _run_builtin(self, name: str, args: dict[str, Any]) -> str:
        match name:
            case "search_documents":
                return await self._search_documents(args)
            case "list_documents":
                return await self._list_documents()
            case "get_document":
                return await self._get_document(args)
            case "calculate":
                if self._calculator is None:
                    raise ToolError("Hesap aracı bu kurulumda yapılandırılmamış")
                try:
                    return self._calculator.calculate(str(args.get("expression", "")))
                except CalculationError as exc:
                    raise ToolError(str(exc)) from None
            case _:
                raise ToolError(name)  # pragma: no cover

    def _read_skill(self, args: dict[str, Any]) -> str:
        skill = self._skills.get(str(args.get("name", "")).strip())
        if skill is None:
            raise ToolError(f"Bu asistanda böyle bir skill yok. Seçenekler: {', '.join(self._skills)}")
        path = str(args.get("file") or "").strip()
        if path:
            text = skill.file(path)
            if text is None:
                raise ToolError(f"{skill.slug} içinde '{path[:80]}' yok. Dosyalar: "
                                + (", ".join(p for p, _ in skill.files) or "yok"))
            return f"{path}\n\n{text}"
        listing = "".join(f"\n- {p}" for p, _ in skill.files)
        return f"# {skill.name}\n\n{skill.instruction}" + (f"\n\nEk dosyalar (`file` ile oku):{listing}"
                                                             if listing else "")

    def restore_sources(self, sources: list[Source]) -> None:
        """Kurtarılan koşu (H20 adım 7b): checkpoint'teki araç iletilerinden atıf kaynakları, aynı numaralarla."""
        for s in sources:
            key = (s.document_id, s.heading_path, s.page_from)
            if key not in self._source_index:
                self._source_index[key] = s.n
                self.sources.append(s)

    def _cite(self, document_id: UUID, filename: str, heading_path: tuple[str, ...], page: int | None) -> int:
        key = (document_id, heading_path, page)
        if key not in self._source_index:
            n = len(self.sources) + 1
            self._source_index[key] = n
            self.sources.append(Source(n, document_id, filename, heading_path, page))
        return self._source_index[key]

    async def _search_documents(self, args: dict[str, Any]) -> str:
        query = str(args.get("query", "")).strip()
        if not query:
            raise ToolError("query boş olamaz")
        if not self._collections:
            return "Erişilebilir koleksiyon yok."
        top_k = _int(args.get("top_k"), 6, 1, SEARCH_TOP_K_MAX)
        hits = await self._search.search(self._collections, query[:500], top_k, self._caller.key,
                                         org_token=self._caller.org_token)
        if not hits:
            return "Sonuç yok."
        note_titles((h.filename, h.heading_path) for h in hits)
        blocks: list[str] = []
        for h in hits:
            n = self._cite(h.document_id, h.filename, h.heading_path, h.page_from)
            where = " › ".join(h.heading_path)
            page = f" · s.{h.page_from}" if h.page_from is not None else ""
            blocks.append(f"[{n}] {h.filename}{' · ' + where if where else ''}{page} (doküman {h.document_id})\n"
                          f"{h.content}")
        return "\n\n".join(blocks)

    async def _list_documents(self) -> str:
        docs = await self._library.list_documents(self._caller.tenant_id, self._collections)
        if not docs:
            return "Hazır doküman yok."
        return "\n".join(f"- {d.id} · {d.filename}" + (f" · {d.page_count} sayfa" if d.page_count else "")
                         for d in docs)

    async def _get_document(self, args: dict[str, Any]) -> str:
        try:
            document_id = UUID(str(args.get("document_id", "")))
        except ValueError:
            raise ToolError("document_id geçerli bir uuid değil") from None
        page_from = _int(args.get("page_from"), None, 1, 100_000)
        page_to = _int(args.get("page_to"), None, 1, 100_000)
        doc = await self._library.read_document(self._caller.tenant_id, self._collections, self._caller.user_groups,
                                                document_id, page_from, page_to)
        if doc is None:
            raise ToolError("Doküman bulunamadı veya erişim yok")
        parts: list[str] = []
        used = 0
        for heading_path, page, content in doc.sections:
            n = self._cite(doc.info.id, doc.info.filename, heading_path, page)
            block = f"[{n}] {' › '.join(heading_path) or doc.info.filename}\n{content}"
            if used + len(block) > self._document_chars:
                parts.append("(kısaltıldı: sayfa aralığı vererek devamını iste)")
                break
            parts.append(block)
            note_titles([(doc.info.filename, heading_path)])
            used += len(block)
        return f"{doc.info.filename}\n\n" + "\n\n".join(parts) if parts else "Doküman boş."


def _int[D: int | None](value: object, default: D, low: int, high: int) -> int | D:
    if not isinstance(value, int | float | str):
        return default
    try:
        return max(low, min(high, int(value)))
    except ValueError:
        return default
