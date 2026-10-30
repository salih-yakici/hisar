"""Motor yolu (AM3): aynı senaryolar gerçek `AgentRunner` ile; orkestratör: `sub_task` ve skill kapsamı.

Bütün sahte araçlar bir bağlı sistemin araçları olarak verilir (`bench__<araç>`); yazanlar onay kartına düşer, kart
oluştuysa senaryo orada biter ve çağrı sayılır. Dışarı istek yok, veritabanı yok.
"""
from __future__ import annotations

import time
import tomllib
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from apps.agent_service.dependencies import CallerKey, PendingAction, StoredAssistant, build_eval_runner
from hisar_core.errors import AppError
from modules.connections.contract import CatalogTool, McpServer
from modules.studio.contract import Definition, Skill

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


class Limits:
    def __init__(self, path: Path) -> None:
        sections = tomllib.loads(path.read_text(encoding="utf-8")).values()
        self._values = {k: v for section in sections if isinstance(section, dict) for k, v in section.items()}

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

    async def call(self, caller, name, arguments, per_user=False):
        tool = name.removeprefix("hx_bench-")
        self.calls.append((tool, arguments))
        return await self._respond(tool, arguments), False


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


async def run_scenario(http, key: str, model: str, context: int, limits_path: Path, schemas: list[dict],
                       instructions: str, content: str, respond, orchestrator: bool) -> dict:
    """Bir senaryo koşusu: (araç çağrıları, cevap, alt görev sayısı, jeton, süre, hata)."""
    definition = Definition("strong", instructions, (), 0.2, max_tool_calls=12, mcp=(CONNECTION,), mcp_write=True,
                            stream=False, planning=True, subtasks=orchestrator,
                            skills=tuple(SKILLS) if orchestrator else ())
    client = Client(respond)
    stored = StoredAssistant("bench", "Bench", definition, ())
    runner = build_eval_runner(http, model, context, Limits(limits_path), Directory(schemas), client,
                               Pending(client.calls), Store(stored), SKILLS, InMemorySaver())
    caller = CallerKey(key=key, tenant_id=uuid.uuid4(), alias="eval-patterns", team_id="t", purpose="portal-chat",
                       user="eval")
    started, error, answer, meta, usage = time.perf_counter(), None, "", {}, {}
    try:
        out = await runner.handle(caller, {"model": "assistant:bench", "stream": False,
                                           "messages": [{"role": "user", "content": content}]}, run_id=uuid.uuid4())
        answer = out.body["choices"][0]["message"].get("content") or ""
        meta, usage = out.body.get("metadata") or {}, out.body.get("usage") or {}
    except AppError as exc:
        error = exc.code
    return {"calls": client.calls, "answer": answer, "error": error, "tokens": usage.get("total_tokens", 0),
            "subtasks": sum(1 for s in meta.get("steps") or () if str(s.get("tool", "")).startswith("sub_task:")),
            "seconds": round(time.perf_counter() - started, 2)}
