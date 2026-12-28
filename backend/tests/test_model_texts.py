"""Modele giden metin ve modelin sözünden karar (AHD adım 4): kapalı listeler ve altın kopya.

- Modele ileti üreten yer, düzenli ifade kullanan harness dosyası ve model adı taşıyan yer kapalı listededir; liste
  yalnız küçülür. Büyütmek anayasa değişikliğidir (§4.2): yeni satır gerekiyorsa önce plan.
- Altın kopya (`fixtures/model_texts.txt`): yetenekleri açık koşularda modele giden her satır ve her araç tarifi.
  Değişen satır planda harfiyen durur. Yeniden yazmak: `uv run python -m tests.test_model_texts`.
- Modelin sözü harfi harfine döner: iddia, onay isteği ve kaynaksız aramadan sonraki cevap değişmez.

Sınırı: senaryonun geçmediği araç sonucuna gömülen cümleyi yakalamaz; onu denetmen ve reviewer arar."""
import ast
import asyncio
import json
import re
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from modules.harness.adapters.catalog_files import load_harness, load_mcp_hints
from modules.harness.domain.chat import Stream
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import Definition, Delegate, PlanMode
from tests.agent_service.fakes import checkpoints_of
from tests.contracts.platform.fakes import FakeTenantTimezones
from tests.modules.harness.test_agent_runner import (
    TENANT,
    EmptySearch,
    FakeDomains,
    FakeFiles,
    Library,
    ScriptedModel,
    Store,
    answer,
    code_limits,
    code_sandbox,
    tool_call,
)
from tests.modules.harness.test_browser_tools import Mcp
from tests.modules.harness.test_long_memory import _store
from tests.modules.harness.test_mcp_write import ARGS, PORTAL, SERVER, Client, Dir, Pending, ask
from tests.modules.harness.test_plan import PLAN_CALL, done, plan, review, step
from tests.modules.harness.test_presentation_tool import ports as presentation_ports
from tests.modules.harness.test_web_search import ports as web_ports

BACKEND = Path(__file__).resolve().parents[1]
CATALOG = BACKEND.parent / "catalog"
GOLDEN = BACKEND / "tests" / "fixtures" / "model_texts.txt"
HARNESS = "modules/harness"

# --- kapalı listeler ----------------------------------------------------------------------------------------------------
# Modele giden sistem ya da kullanıcı iletisini kuran tanımlar
MESSAGE_SITES = {
    f"{HARNESS}/domain/run.py::_messages",                              # /v1/runs düz metin girdisi
    f"{HARNESS}/services/context_summary.py::summary_message",          # konuşma özeti
    f"{HARNESS}/services/gateway_model.py::to_langchain",               # biçim çevirisi
    f"{HARNESS}/services/gateway_model.py::to_openai",                  # biçim çevirisi
    f"{HARNESS}/services/harness_tools.py::DelegateTool.__call__",      # alt asistana soru
    f"{HARNESS}/services/plan_tool.py::_history",                       # planlayıcının gördüğü konuşma
    f"{HARNESS}/services/planner.py::Planner.draft",                    # planlayıcının görev tarifi
    f"{HARNESS}/services/planner.py::Planner.review",                   # gözden geçirmenin görev tarifi ve verisi
    f"{HARNESS}/services/run_prepare.py::RunPreparation.fit_context",   # ek ve resim listesi
    f"{HARNESS}/services/run_prepare.py::RunPreparation.prompt",        # sistem metninin jeton sayımı
    f"{HARNESS}/services/subtask_tool.py::SubTaskRunner.__call__",      # alt görevin tarifi
}
# İstemcinin iletisini süzüp rolüyle geçiren tanımlar (metni bizim değil)
CLIENT_MESSAGE_SITES = {
    f"{HARNESS}/domain/agent.py::conversation",
    f"{HARNESS}/domain/run.py::_messages",
    f"{HARNESS}/domain/thread_run.py::_messages",
}
# `re` kullanan harness dosyaları ve neyi okudukları; hiçbiri modelin cevabından davranış kararı vermez
REGEX_FILES = {
    f"{HARNESS}/domain/assistant.py": "mühürlü talimatın sızıntı işareti",
    f"{HARNESS}/domain/image_input.py": "resim adresi ve yer tutucusu",
    f"{HARNESS}/domain/prompt.py": "harness dosyasının başlığı",
    f"{HARNESS}/domain/run.py": "son kullanıcı kimliği",
    f"{HARNESS}/domain/run_context.py": "sürüm etiketi",
    f"{HARNESS}/domain/tasks.py": "zamanlama dakikası",
    f"{HARNESS}/domain/web_search.py": "arama sonucundaki HTML etiketi",
    f"{HARNESS}/services/agent_runner.py": "koşu özetinin kısa adları",
    f"{HARNESS}/services/browser_tools.py": "tarayıcı çıktısındaki dosya satırı",
    f"{HARNESS}/services/code_tools.py": "tek satırlık kabuk komutu (AHD adım 9'da kalkar)",
    f"{HARNESS}/services/run_result.py": "alt asistanın atıf numarası (§15 madde 40)",
    f"{HARNESS}/services/tool_setup.py": "araç ve dosya adı, araç arama sözcükleri",
}
# Model ya da model sunucusu adı taşıyan yerler (dizin ya da dosya)
MODEL_NAME_PLACES = {
    "modules/inference": "model kataloğu ve geçidin bağdaştırıcıları",
    "modules/voice/adapters": "ses modeli ailesinin bağdaştırıcıları (ADR-088)",
    "modules/harness/services/chat_service.py": "istekte reddedilen alan adı (`vllm_xargs`)",
    "apps/ingest_worker/adapters/vllm_gauge.py": "sunucunun kuyruk ölçüsünün adı",
    "hisar_core/config.py": "`MODEL_BACKEND` varsayılanı",
}
MODEL_NAME = re.compile(r"qwen|gemma|llama|mi[sx]tral|gpt|deepseek|claude|gemini|(?<![a-z])glm|vllm|whisper|voxcpm",
                        re.IGNORECASE)


def _files(root: Path, *tops: str) -> Iterator[tuple[str, ast.Module]]:
    for top in tops:
        for path in sorted((root / top).rglob("*.py")):
            yield path.relative_to(root).as_posix(), ast.parse(path.read_text(encoding="utf-8"))


def _speaker(node: ast.AST) -> str | None:
    """`ours`: sistem ya da kullanıcı iletisi kuran ifade (çerçevenin sınıfı ya da `{"role": "user" …}`); `client`:
    rolü değişkenden gelen ileti sözlüğü. Asistan ve araç iletisi, JSON şeması ve log alanı sayılmaz."""
    if isinstance(node, ast.Call):
        name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
        return "ours" if name in ("SystemMessage", "HumanMessage") else None
    if not isinstance(node, ast.Dict):
        return None
    fields = {k.value: v for k, v in zip(node.keys, node.values, strict=True) if isinstance(k, ast.Constant)}
    role = fields.get("role")
    if role is None or isinstance(role, ast.Dict):
        return None
    if any(isinstance(n, ast.Constant) and n.value in ("user", "system") for n in ast.walk(role)):
        return "ours"
    return "client" if "content" in fields and not isinstance(role, ast.Constant) else None


def message_sites(root: Path, kind: str = "ours") -> set[str]:
    found: set[str] = set()

    def visit(path: str, node: ast.AST, scope: tuple[str, ...]) -> None:
        for child in ast.iter_child_nodes(node):
            if _speaker(child) == kind:
                found.add(f"{path}::{'.'.join(scope) or '<module>'}")
            named = isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
            visit(path, child, (*scope, child.name) if named else scope)
    for path, tree in _files(root, HARNESS):
        visit(path, tree, ())
    return found


def regex_files(root: Path) -> set[str]:
    return {path for path, tree in _files(root, HARNESS) for n in ast.walk(tree)
            if (isinstance(n, ast.Import) and any(a.name in ("re", "regex") for a in n.names))
            or (isinstance(n, ast.ImportFrom) and n.module in ("re", "regex"))}


def model_names(root: Path) -> dict[str, list[str]]:
    """Dosya → model adı geçen değişmezler; açıklama metni (docstring) sayılmaz."""
    found: dict[str, list[str]] = {}
    for path, tree in _files(root, "modules", "apps", "hisar_core"):
        prose = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in prose \
                    and MODEL_NAME.search(n.value):
                found.setdefault(path, []).append(n.value)
    return found


def _place(path: str) -> str | None:
    return next((p for p in MODEL_NAME_PLACES if path == p or path.startswith(f"{p}/")), None)


def test_only_listed_places_build_messages_for_the_model():
    assert message_sites(BACKEND) == MESSAGE_SITES
    assert message_sites(BACKEND, "client") == CLIENT_MESSAGE_SITES


def test_only_listed_harness_files_use_regular_expressions():
    assert regex_files(BACKEND) == set(REGEX_FILES)


def test_model_names_live_only_in_listed_places():
    names = model_names(BACKEND)
    assert {path: found for path, found in names.items() if _place(path) is None} == {}
    assert {_place(path) for path in names} == set(MODEL_NAME_PLACES)


def test_rules_catch_a_new_violation(tmp_path):
    """Kuralın kendisi: geçici dizinde ihlalli örnek yakalanır, masum örnek yakalanmaz."""
    bad = tmp_path / HARNESS / "services" / "bad.py"
    bad.parent.mkdir(parents=True)
    bad.write_text('import re\n'
                   'class Layer:\n'
                   '    def hint(self, role):\n'
                   '        """qwen için not"""\n'
                   '        return [messages.HumanMessage(content="Önceki cevabın boştu.")]\n'
                   '    def raw(self, role):\n'
                   '        return {"role": role, "content": "not"}\n'
                   'def branch(model):\n'
                   '    return model.startswith("hisar-qwen")\n', encoding="utf-8")
    (bad.parent / "good.py").write_text('SCHEMA = {"role": {"enum": ["user"]}}\n'
                                        'def said(text):\n    return {"role": "assistant", "content": text}\n',
                                        encoding="utf-8")
    assert message_sites(tmp_path) == {f"{HARNESS}/services/bad.py::Layer.hint"}
    assert message_sites(tmp_path, "client") == {f"{HARNESS}/services/bad.py::Layer.raw"}
    assert regex_files(tmp_path) == {f"{HARNESS}/services/bad.py"}
    assert model_names(tmp_path) == {f"{HARNESS}/services/bad.py": ["hisar-qwen"]}


# --- altın kopya ---------------------------------------------------------------------------------------------------------
NOW = datetime(2026, 12, 28, 9, 0, tzinfo=UTC)
FULL = Definition(
    "medium", "Sen deneme asistanısın.",
    ("search_documents", "get_document", "list_documents", "calculate", "web_search", "create_presentation"), 0.1,
    mcp=("jira",), mcp_write=True, code_exec=True, code_network=True, browser=True, subtasks=True,
    user_memory=True, assistant_memory=True, plan_mode=PlanMode.WHEN_NEEDED, skills=("pdf-report",),
    delegates=(Delegate("alt", "Talep açmak"),))
SINGLE = replace(FULL, subtasks=False, plan_mode=PlanMode.OFF, delegates=())      # tarayıcıda yazma kökte açık
SUB = Definition("medium", "Sen talep asistanısın.", (), 0.1)
VOICE, PREVIEW = {"hisar_channel": "voice"}, {"hisar_channel": "preview"}
PREVIEWER = replace(PORTAL, purpose="embed", user=None, embed_assistant="jira-asistani")


class Atlassian(Dir):
    """Kataloğun Atlassian kartıyla bağlı sistem: kartın ipuçları da kopyaya girer."""

    async def approved(self, tenant_id, slugs):
        return [replace(SERVER, catalog_slug="atlassian-cloud")] if "jira" in slugs else []


class Files(FakeFiles):
    async def read_generated(self, key):
        return None


class NoIssues(Client):
    async def call(self, caller, name, arguments, per_user=False):
        await super().call(caller, name, arguments, per_user)
        return '{"data": {"issues": []}}', False


class Known(Library):
    """Belge listesi boş: kimlikler koşudan koşuya değişmesin."""

    async def list_documents(self, tenant_id, collection_ids):
        return []


def full_runner(model, definition=FULL):
    limits = code_limits()
    limits.values |= type(limits)(
        mcp_action_ttl_s=900, delegates_per_assistant=3, subtasks_per_run=3, sandbox_memory_mb=1024,
        sandbox_cpu_millis=1000, sandbox_pids=256, sandbox_disk_mb=256, sandbox_exec_timeout_s=60,
        browser_result_chars=12000, browser_steps_per_run=30, browser_history_tokens=30000, web_search_allowed=1,
        web_searches_per_month=300, mcp_schema_budget_pct=90, tools_per_assistant=20,
        plan_escalate_after_calls=0).values

    async def memory(tenant_id, index=None):
        return _store()
    return AgentRunner(
        model, limits, EmptySearch(), Known(), ConcurrencyGate(),
        Store(StoredAssistant("jira-asistani", "Deneme", definition, ()), StoredAssistant("alt", "Alt", SUB, ())),
        load_skills(CATALOG / "skills"), Atlassian(), NoIssues(), pending=Pending(),
        harness=load_harness(CATALOG / "harness" / "system.md"),
        mcp_hints=load_mcp_hints(CATALOG / "mcp" / "catalog.yaml"), checkpoints=checkpoints_of(InMemorySaver()),
        now=lambda: NOW, zones=FakeTenantTimezones({TENANT: "Europe/Istanbul"}), sandbox=code_sandbox(),
        sandbox_domains=FakeDomains("form.firma.com.tr"), files=Files(), browser=Mcp(), stores=memory,
        web_search=web_ports(), presentation=presentation_ports(), model_context=lambda role: 65536)


def scenarios():
    """(ad, tanım, çağıran, istek metadata'sı, modelin betiği): her senaryo öncekilerde geçmeyen satırları ekler."""
    yield "portal, araçlar", FULL, PORTAL, {}, [
        tool_call("read_skill", {"name": "pdf-report"}, "a1"),
        tool_call("read_skill", {"name": "pdf-report", "file": "scripts/report.py"}, "a2"),
        tool_call("search_documents", {"query": "izin"}, "a3"),
        tool_call("list_documents", {}, "a4"),
        tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}, "a5"),
        tool_call("ask_assistant", {"assistant": "alt", "question": "Durum?"}, "a6"), answer("Kayıt yok."),
        tool_call("calculate", {"expression": "1/0"}, "a7"),
        tool_call("olmayan_arac", {}, "a8"), answer("Bitti.")]
    yield "portal, plan", FULL, PORTAL, {}, [
        PLAN_CALL, plan(step("Bülteni oku", id="a"), step("Özetle", id="b", depends_on=["a"])),
        done("Okundu"), review(), done("Özet hazır"), answer("Bitti.")]
    yield "portal, yönetici, tek asistan", SINGLE, replace(PORTAL, manager=True), {}, [answer("Merhaba.")]
    yield "ses", FULL, PORTAL, VOICE, [answer("Merhaba.")]
    yield "önizleme, kuru yazma", FULL, PREVIEWER, PREVIEW, [tool_call("jira__createJiraIssue", ARGS), answer("Bitti.")]


async def model_texts() -> str:
    seen: set[str] = set()
    out: list[str] = []

    def add(title: str, text: str) -> None:
        fresh = [line for line in text.splitlines() if line.strip() and line not in seen]
        seen.update(fresh)
        if fresh:
            out.extend(["", f"=== {title}", *fresh])
    for name, definition, caller, meta, script in scenarios():
        model = ScriptedModel(*script)
        await full_runner(model, definition).handle(caller, ask("Yardım et", **meta))
        assert model.script == [], f"{name}: betik bitmedi, senaryo yarıda kaldı"
        for _, body in model.calls:
            for m in body["messages"]:
                if m["role"] != "assistant":
                    add(f"{name} · {m['role']}", m["content"])
            for tool in body.get("tools") or []:
                add(f"{name} · araç tarifi · {tool['function']['name']}",
                    json.dumps(tool["function"], ensure_ascii=False, indent=1, sort_keys=True))
    return "\n".join(out).lstrip("\n") + "\n"


async def test_every_text_the_model_reads_is_in_the_golden_copy():
    assert (await model_texts()).splitlines() == GOLDEN.read_text(encoding="utf-8").splitlines(), \
        "Modele giden metin değişti. Değişen her satır planda harfiyen olmalı; sonra: python -m tests.test_model_texts"


# --- modelin sözü aynen döner ----------------------------------------------------------------------------------------------
SAID = ("Dosyayı hazırladım: [rapor](output/rapor.xlsx)", "Kaydı açtım.", "Bu işlem için onayın gerekiyor.",
        "Belgelerde bulamadım [3]. Genelde on dört gündür.")


@pytest.mark.parametrize("stream", [False, True], ids=["akissiz", "akisli"])
@pytest.mark.parametrize("searched", [False, True], ids=["aramasiz", "kaynaksiz-arama"])
@pytest.mark.parametrize("text", SAID)
async def test_answer_is_returned_word_for_word(text, searched, stream):
    model = ScriptedModel(*[tool_call("search_documents", {"query": "x"})] * searched, answer(text))
    out = await full_runner(model).handle(PORTAL, ask("Yardım et") | {"stream": stream})
    if isinstance(out, Stream):
        parts = [json.loads(line[6:]) for line in b"".join([c async for c in out.chunks]).decode().splitlines()
                 if line.startswith("data: {")]
        got = "".join(c["delta"].get("content") or "" for p in parts for c in p.get("choices") or [])
        final = next(p["metadata"]["answer"] for p in parts if p.get("metadata"))
        assert (got, final.strip()) == (text + " ", text)               # sahte akış her sözcüğün ardına boşluk koyar
    else:
        assert out.body["choices"][0]["message"]["content"] == text
    assert len(model.calls) == 1 + searched                             # cevap yeniden istenmedi


if __name__ == "__main__":
    GOLDEN.write_text(asyncio.run(model_texts()), encoding="utf-8")
