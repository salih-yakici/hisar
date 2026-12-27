from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any
from uuid import UUID

from hisar_core.identity import Principal
from modules.conversations.contract import (
    AssistantGateway,
    ChatAnswer,
    ChatEvent,
    ChatMessage,
    ModelGateway,
    ProjectInstructions,
)
from modules.conversations.ports import ConversationsScope
from modules.conversations.services.chat_calls import CallSender, ChatCalls, with_extras
from modules.platform.contract import CallKeys
from modules.studio.contract import Definition


class ChatService:
    """Portal sohbeti (docs/03): koleksiyonda "Asistana sor", asistan denemesi, playground.
    Harcama kiracıya (ADR-009): kiracı takımında kısa ömürlü çağrı anahtarı ve dakikalık sınır platformun
    sözleşmesinden (`CallKeys`, H20 adım 9). Çağrı planı ve gönderim `chat_calls`'ta (değerlendirme de kullanır).
    Her yöntemin `stream_*` eşi cevabı yazıldıkça iletir; doğrulama ve sınırlar akış başlamadan uygulanır."""

    def __init__(self, scope: ConversationsScope, call_keys: CallKeys, assistants: AssistantGateway,
                 models: ModelGateway,
                 known_skills: frozenset[str] | None = None,
                 *, streaming: bool = True, model_name: Callable[[str], str] = str,
                 assistant_models: Callable[[UUID], frozenset[str]] | None = None) -> None:
        """`assistants`: asistan koşusu; `models`: düz model (playground, yargıç). `model_name`: rol (strong,
        medium, judge) → LiteLLM'deki model adı (models.toml, ANAYASA §7.5)."""
        self._calls = ChatCalls(scope, known_skills, model_name, assistant_models)
        self._sender = CallSender(call_keys, assistants, models, streaming=streaming)

    # --- tek seferlik ---------------------------------------------------------------------------------
    async def ask(self, actor: Principal, collection_id: UUID, messages: list[ChatMessage],
                  attachments: list[dict[str, Any]] | None = None, summary: str | None = None) -> ChatAnswer:
        """Koleksiyonda yerleşik doküman asistanı (1.5). `attachments`: sohbete eklenen dosyaların metni (ADR-038).
        `summary`: konuşmanın saklı özeti (AM2; None → özet kipi kapalı)."""
        return await self._sender.send(with_extras(await self._calls.collection(actor, collection_id, messages),
                                                   attachments, summary=summary))

    async def ask_assistant(self, actor: Principal, assistant_id: UUID, messages: list[ChatMessage],
                            draft: tuple[Definition, list[UUID]] | None = None,
                            attachments: list[dict[str, Any]] | None = None, action: dict[str, Any] | None = None,
                            workspace: UUID | None = None, summary: str | None = None) -> ChatAnswer:
        """Kiracının asistanıyla sohbet (1.6). `draft`: kaydedilmemiş form değerleriyle deneme — yalnızca
        owner/admin; agent-service taslağı yalnızca portal sohbet anahtarından kabul eder. Değerlendirme koşusu
        `chat_calls.ChatCalls.evaluation` ile (evaluation modülünün yoklaması)."""
        call = await self._calls.assistant(actor, assistant_id, messages, draft)
        return await self._sender.send(with_extras(call, attachments, action, workspace, summary))

    async def ask_preview(self, actor: Principal, definition: Definition, collection_ids: list[UUID],
                          messages: list[ChatMessage]) -> ChatAnswer:
        """Henüz kaydedilmemiş asistan (adım adım formun "Dene" adımı): yalnızca owner/admin."""
        return await self._sender.send(await self._calls.preview(actor, definition, collection_ids, messages))

    async def ask_general(self, actor: Principal, messages: list[ChatMessage],
                          attachments: list[dict[str, Any]] | None = None, workspace: UUID | None = None,
                          summary: str | None = None,
                          project_instructions: ProjectInstructions | None = None) -> ChatAnswer:
        """Genel asistan (ADR-037, GY): yerleşik asistan; kurum kapattıysa 403. Gruplar `ChatCalls.general`'da
        (belge araması kapalıysa boş). `workspace`: konuşmanın kalıcı çalışma alanı (ADR-053).
        `project_instructions`: kişisel projenin talimatı ve paylaşılmış sayılıp sayılmadığı (KPA, PPY)."""
        return await self._sender.send(with_extras(await self._calls.general(actor, messages), attachments,
                                                   workspace=workspace, summary=summary,
                                                   project_instructions=project_instructions))

    # --- akışlı (doğrulama ve dakikalık sınır burada, akış başlamadan) -----------------------------------
    async def stream(self, actor: Principal, collection_id: UUID, messages: list[ChatMessage],
                     attachments: list[dict[str, Any]] | None = None,
                     summary: str | None = None) -> AsyncIterator[ChatEvent]:
        return await self._sender.open(with_extras(await self._calls.collection(actor, collection_id, messages),
                                                   attachments, summary=summary))

    async def stream_assistant(self, actor: Principal, assistant_id: UUID, messages: list[ChatMessage],
                               draft: tuple[Definition, list[UUID]] | None = None,
                               attachments: list[dict[str, Any]] | None = None,
                               action: dict[str, Any] | None = None,
                               workspace: UUID | None = None,
                               summary: str | None = None) -> AsyncIterator[ChatEvent]:
        call = await self._calls.assistant(actor, assistant_id, messages, draft)
        return await self._sender.open(with_extras(call, attachments, action, workspace, summary))

    async def stream_preview(self, actor: Principal, definition: Definition, collection_ids: list[UUID],
                             messages: list[ChatMessage]) -> AsyncIterator[ChatEvent]:
        return await self._sender.open(await self._calls.preview(actor, definition, collection_ids, messages))

    async def stream_general(self, actor: Principal, messages: list[ChatMessage],
                             attachments: list[dict[str, Any]] | None = None, workspace: UUID | None = None,
                             summary: str | None = None,
                             project_instructions: ProjectInstructions | None = None) -> AsyncIterator[ChatEvent]:
        return await self._sender.open(with_extras(await self._calls.general(actor, messages), attachments,
                                                   workspace=workspace, summary=summary,
                                                   project_instructions=project_instructions))
