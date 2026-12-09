"""Araç çağrısı argümanının koruması (KS adım 13a, TL kararı madde 14; ANAYASA §6.1 Ç1): kendi `AgentMiddleware`'imiz,
`awrap_tool_call` kancası. Araç çalışmadan önce argümanın metin yaprakları asistanın koruma profilinin etkin
kurallarıyla maskelenir ve araca `request.override(tool_call=…)` ile geçer; ENGEL kuralı eşleşirse araç çalışmaz.

- **Kapsam:** maske aracın aldığı değerdedir. Graf durumundaki (checkpoint) ve istemciye akan araç çağrısı ham kalır;
  bir sonraki model turunda geçmiş argüman geçitte (istek tarafı) maskelenir (KS › Geçit akışı 8).
- **ENGEL (K5):** araç çalışmaz; çağrı ara katmanın kendi `ToolMessage`'ıyla kapanır (graf durumunda yanıtsız
  `tool_calls` kalmaz, sonraki ileti normal işlenir) ve sonraki model turundan önce koşu `content_blocked` ile biter:
  o cevap yerine koruma iletisi, görüşme sürer.
- **Kurallar** (`GuardRules`, guard-service iç ucu, 10 sn önbellek) koşuda bir kez, ilk araç çağrısında alınır: araçsız
  koşu ve metin akışı hiç beklemez. Alınamazsa (K3) araç maskesiz çalışır, `unchecked` sayılır ve uyarı loglanır.
- LangChain `PIIMiddleware` kullanılmaz: araç argümanını maskelemez (yalnızca akış yüzeyinde), araç ham argümanla
  çalışır. İçerik loglanmaz; yalnızca kuralın etiketi (§7.7, ADR-019 madde 5).
"""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Sequence
from typing import Any
from uuid import UUID

from langchain.agents.middleware import AgentMiddleware, AgentState, ToolCallRequest
from langchain_core.messages import BaseMessage, ToolMessage
from langgraph.runtime import Runtime

from hisar_core.crypto import CryptoError
from hisar_core.errors import AppError
from hisar_core.gateway_errors import block_error
from hisar_core.json_values import is_object
from hisar_core.metrics import GUARD_CHECKS
from modules.guard.contract import GuardRules, GuardServiceUnavailableError, Outcome, RuleSnapshot, Side
from modules.harness.domain.caller import GuardSelection
from modules.harness.domain.guard_args import check_arguments

log = logging.getLogger("hisar.agent")
BLOCK_MARK = "hisar_guard_block"        # engelin araç iletisindeki işareti (`response_metadata`; modele gitmez)
BLOCKED_NOTE = "Araç çalışmadı: koruma kuralı bu çağrının girdisini engelledi."

Handler = Callable[[ToolCallRequest], Awaitable[Any]]


def _profile(value: str | None) -> UUID | None:
    try:
        return UUID(value) if value else None
    except ValueError:
        return None                     # tanımdaki bozuk kimlik: kurum varsayılanı (guard-service de böyle yorumlar)


def blocked_label(messages: Sequence[BaseMessage]) -> str | None:
    """Son model turunun araç iletilerinde koruma engeli varsa etiketi (son iletiden geriye, araç iletileri boyunca)."""
    for message in reversed(messages):
        if not isinstance(message, ToolMessage):
            return None
        label = message.response_metadata.get(BLOCK_MARK)
        if isinstance(label, str):
            return label
    return None


class GuardArgs(AgentMiddleware):
    """Bir çalıştırmanın (kök ya da alt asistan) koruma katmanı; profil ve anlamsal anahtar o asistanın tanımından."""

    def __init__(self, rules: GuardRules, tenant_id: UUID, selection: GuardSelection) -> None:
        super().__init__()
        self._rules, self._tenant, self._selection = rules, tenant_id, selection
        self._loaded: list[RuleSnapshot | None] = []      # koşuda bir kez (başarısızlık da: K3, her araçta beklenmez)

    async def snapshot(self) -> RuleSnapshot | None:
        if not self._loaded:
            try:
                self._loaded.append(await self._rules.rules(self._tenant, _profile(self._selection.profile),
                                                            semantic=self._selection.semantic))
            except (GuardServiceUnavailableError, AppError, CryptoError):   # K3: servis ya da kasa imzası
                log.warning("guard.rules_unavailable", extra={"tenant_id": str(self._tenant)})
                self._loaded.append(None)
        return self._loaded[0]

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        snapshot = await self.snapshot()
        call = request.tool_call
        if snapshot is None:
            GUARD_CHECKS.labels("rules", Side.OUTPUT.value, Outcome.UNCHECKED.value).inc()
            return await handler(request)
        checked = check_arguments(call["args"], snapshot)
        if checked.blocked is not None:
            label = checked.blocked.block_label
            log.info("guard.tool_blocked", extra={"rule": label})
            GUARD_CHECKS.labels("rules", Side.OUTPUT.value, Outcome.BLOCKED.value).inc()
            return ToolMessage(content=BLOCKED_NOTE, tool_call_id=call["id"], name=call["name"], status="error",
                               response_metadata={BLOCK_MARK: label})
        if checked.value is call["args"] or not is_object(checked.value):
            return await handler(request)
        return await handler(request.override(tool_call={**call, "args": checked.value}))

    async def abefore_model(self, state: AgentState[Any], runtime: Runtime[None]) -> dict[str, Any] | None:
        """Engellenen çağrıdan sonra model çalışmaz: koşu `content_blocked` ile biter (araç iletisi durumda kalır)."""
        label = blocked_label(state["messages"])
        if label is not None:
            raise block_error(label)
        return None
