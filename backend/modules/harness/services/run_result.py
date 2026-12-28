"""Koşunun sonucu (H20 adım 3): cevabın son hâli, tamamlama gövdesi (OpenAI biçimi + Hisar `metadata`), akışsız
istekte tek parça SSE, alt asistan çıktısı, koşunun nasıl bittiği."""
from __future__ import annotations

import json
import logging
import re
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

from hisar_core import metrics
from hisar_core.errors import AppError
from hisar_core.log import request_id_var
from modules.harness.domain.agent import AgentResult, Step
from modules.harness.domain.assistant import (
    NO_COLLECTIONS_ANSWER,
    NOT_FOUND_ANSWER,
    SEALED_ANSWER,
    AssistantDefinition,
    canary_leaked,
)
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.citations import repair_citations
from modules.harness.domain.grounding import ungrounded, web_limit_reached
from modules.harness.domain.run import failed_output
from modules.harness.domain.run_stream import Encoder
from modules.harness.domain.web_search import LIMIT_NOTE
from modules.harness.ports import Library

log = logging.getLogger("hisar.agent")
DELEGATE_ANSWER_MAX = 6000          # alt asistan cevabının üst asistana giden kısmı (karakter)


class RunError(AppError):
    """Hatayla biten koşunun hatası; o ana kadarki sonucu (adımlar, koşu izi) kayda geçsin diye taşır."""

    def __init__(self, code: str, status: int, message: str, result: AgentResult,
                 details: list[dict[str, str]] | None = None) -> None:
        super().__init__(code, status, message, details)
        self.result = result


class EmptyAnswerError(RunError):
    """Model denemelere ve yedeğe rağmen cevap üretmedi (ADR-050)."""

    def __init__(self, result: AgentResult) -> None:
        super().__init__("empty_answer", 502, "Asistan şu an cevap üretemedi; biraz sonra tekrar dene.", result)


def after_write(exc: Exception, result: AgentResult) -> RunError:
    """Yazma yapılmış ya da cevapsız kalmış koşunun hatası (CY2 Y7): kod ve durum aynı kalır; istemci isteği
    kendiliğinden yinelemez, `details` içindeki `write` satırı ne olduğunu söyler. Kurumun kendi ret metnine söz
    eklenmez. Beklenmeyen hata da bu bilgiyle `internal_error` olur (asıl hata `__cause__`'ta)."""
    if isinstance(exc, RunError):
        error = exc
    elif isinstance(exc, AppError):
        error = RunError(exc.code, exc.status, exc.message, result, exc.details)
    else:
        error = RunError("internal_error", 500, "Beklenmeyen bir hata oluştu", result)
    issue, said = ("no_reply", "Sistemden cevap gelmedi, işlem yapılmış olabilir") if result.unknown_write else (
        "done", "İşlem yapıldı")
    if {"field": "message", "issue": "tenant"} not in error.details:
        error.message = f"{error.message.rstrip('. ')}. {said}; yeniden istemeden önce hedef sistemden kontrol et."
    error.details, error.no_retry = [*error.details, {"field": "write", "issue": issue}], True
    return error


def step_out(s: Step) -> dict[str, Any]:
    """Alt asistanın adımı (ADR-047): yalnızca özet alanlar; zincirde (ADR-054) kendi alt adımlarıyla."""
    return {"tool": s.tool, "arguments": s.arguments, "ok": s.ok, **({"error": s.error} if s.error else {}),
            **({"pending": True} if s.pending else {}), **({"dry_run": True} if s.dry_run else {}),
            **({"auto": True} if s.auto else {}),
            **({"count": s.count} if s.count is not None else {}), **({"empty": True} if s.empty else {}),
            **({"message": s.message} if s.message else {}), **({"link": s.link} if s.link else {}),
            **({"duration_ms": s.duration_ms} if s.duration_ms is not None else {}),
            **({"catalog": s.catalog} if s.catalog else {}), **({"title": s.title} if s.title else {}),
            **({"steps": [step_out(c) for c in s.children]} if s.children else {})}


def completion(model: str, result: AgentResult) -> dict[str, Any]:
    return {
        "id": f"chatcmpl-hisar-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": result.answer},
                     "finish_reason": "stop"}],
        "usage": result.usage,
        "metadata": {
            "sources": [{"n": s.n, "document_id": str(s.document_id), "filename": s.filename,
                         "heading_path": list(s.heading_path), "page_from": s.page_from} for s in result.sources],
            "steps": [{"tool": s.tool, "arguments": s.arguments, "ok": s.ok, **({"error": s.error} if s.error else {}),
                       **({"pending": True} if s.pending else {}), **({"message": s.message} if s.message else {}),
                       **({"count": s.count} if s.count is not None else {}), **({"empty": True} if s.empty else {}),
                       **({"dry_run": True} if s.dry_run else {}), **({"auto": True} if s.auto else {}),
                       **({"output": s.output} if s.output else {}),
                       **({"link": s.link} if s.link else {}),
                       **({"duration_ms": s.duration_ms} if s.duration_ms is not None else {}),
                       **({"catalog": s.catalog} if s.catalog else {}), **({"title": s.title} if s.title else {}),
                       **({"steps": [step_out(c) for c in s.children]} if s.children else {})}
                      for s in result.steps],
            **({"recorded": result.recorded} if result.recorded else {}),
            **({"files": [{"id": str(f.id), "name": f.name, "size": f.size, "content_type": f.content_type}
                          for f in result.files]} if result.files else {}),
            **({"sandbox": {"isolation": result.sandbox}} if result.sandbox else {}),
            **({"not_found": {"reason": result.not_found, "collections": list(result.searched_collections)}}
               if result.not_found else {}),
            "context": {"history_dropped": result.history_dropped, "estimated_tokens": result.context_tokens,
                        # AM2: yenilenen konuşma özeti (portal konuşması saklar; içerik, loglanmaz)
                        **({"summary": {"text": result.summary, "covered": result.summary_covered}}
                           if result.summary else {}),
                        **({"harness": result.harness_version} if result.harness_version else {}),
                        **({"mcp_tools_dropped": result.mcp_tools_dropped} if result.mcp_tools_dropped else {}),
                        # DG: ajan katmanının bu koşuda yakaladığı sorunlar (model turu başına neden adı, içeriksiz)
                        **({"problems": problems} if (problems := [e["problem"] for e in result.trace
                                                                   if e.get("k") == "model" and e.get("problem")])
                           else {})},
            **({"attachments": {"truncated": True}} if result.attachments_truncated else {}),
            **({"pending_action": {"id": str(a.id), "connection": a.connection, "tool": a.tool,
                                   "arguments": a.arguments, "expires_at": a.expires_at,
                                   **({"via": list(a.via)} if a.via else {}),
                                   **({"catalog": a.catalog} if a.catalog else {}),
                                   **({"title": a.title} if a.title else {}),
                                   **({"four_eyes": True} if a.four_eyes else {}),
                                   **({"outcome_unknown_before": True} if a.outcome_unknown_before else {})}}
               if (a := result.pending_action) else {}),
            **({"action": {"id": str(d.id), "status": d.status}} if (d := result.decision) else {}),
        },
    }


async def as_sse(completion: dict[str, Any]) -> AsyncIterator[bytes]:
    base = {k: completion[k] for k in ("id", "created", "model")} | {"object": "chat.completion.chunk"}
    content = completion["choices"][0]["message"]["content"]
    for delta, finish in (({"role": "assistant", "content": content}, None), ({}, "stop")):
        chunk = base | {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
        if finish:
            chunk |= {"usage": completion["usage"], "metadata": completion["metadata"]}
        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode()
    yield b"data: [DONE]\n\n"


def delegate_output(sub: AgentResult) -> str:
    """Alt asistanın cevabı üst asistana: atıf numaraları yerine kaynak adları (numaralar üstte anlamsız)."""
    text = re.sub(r"\[(\d{1,3})\]", "", sub.answer).strip()[:DELEGATE_ANSWER_MAX] or "Sonuç boş."
    names = list(dict.fromkeys(" › ".join((s.filename, *s.heading_path)) for s in sub.sources))[:8]
    return text + ("\n\nAlt asistanın kaynakları: " + "; ".join(names) if names else "")


def finish(exc: BaseException | None, result: AgentResult | None) -> str:
    """Koşunun nasıl bittiği (ADR-050): boş cevap ve tur sınırı hatadan ve olağan cevaptan ayrı görünür."""
    if exc is not None:
        return "empty" if isinstance(exc, AppError) and exc.code == "empty_answer" else "error"
    if result is None:
        return "error"
    if result.pending_action is not None:
        return "approval"
    if result.not_found:
        return "not_found"
    return "turn_limit" if result.turn_limited else "answered"


async def finish_answer(result: AgentResult, answer: str, assistant: AssistantDefinition, sources: list[Any],
                        collections: tuple[uuid.UUID, ...], *, attached: bool, caller: CallerKey,
                        library: Library, needs_documents: bool) -> AgentResult:
    """Cevabın son hâli: atıf onarımı, kaynak koruması (arama koştu ve dayanak yoksa sabit "bulunamadı";
    `domain/grounding.py`, akışla aynı kural ve aynı `needs_documents`), boş cevapta dürüst hata (ADR-050)."""
    result.sources = sources
    result.answer = repair_citations(answer, result.sources)
    if assistant.canary and canary_leaked(result.answer, assistant.canary):
        # Mühürlü talimat cevaba sızdı (MP adım 5): metin kullanıcıya gitmez, koşu koruma kategorisinde; içerik yok
        result.answer, result.guarded = SEALED_ANSWER, "sealed"
        log.warning("agent.sealed_leak_blocked")
    if ungrounded(assistant, result.steps, result.sources, attached=attached, decided=result.decision is not None,
                  needs_documents=needs_documents):
        # Arama koştu, dayanak yok: modelin metni (genel bilgiden uydurma olabilir) kullanıcıya gitmez
        result.answer = NOT_FOUND_ANSWER if collections else NO_COLLECTIONS_ANSWER
        if web_limit_reached(result.steps):     # WA kabul 5: web araması sınırdan yapılamadıysa kullanıcı bunu da görür
            result.answer += f"\n\n{LIMIT_NOTE}"
        result.not_found = "no_match" if collections else "no_collections"
        if caller.is_portal_chat:     # aranan koleksiyonların adı: yalnızca portal kullanıcısına (zaten görür)
            try:
                result.searched_collections = await library.collection_names(caller.tenant_id, collections)
            except Exception:
                log.warning("agent.collection_names_failed", exc_info=True)
        log.info("agent.ungrounded_answer_replaced", extra={"collections": len(collections)})
    if not result.answer.strip() and result.pending_action is None and not result.files:
        # Model denemelere ve yedeğe rağmen cevap üretmedi (ADR-050): sessiz boş "tamamlandı" yerine dürüst hata
        metrics.observe_empty_answer()
        log.warning("agent.empty_answer", extra={"retries": result.retries, "fallback": result.fallback_used})
        raise EmptyAnswerError(result)
    return result


TRACE_MAX = 190


def add_usage(result: AgentResult, message: Any) -> None:
    usage: dict[str, Any] = message.usage_metadata or {}
    for key, value in (("prompt_tokens", usage.get("input_tokens")), ("completion_tokens", usage.get("output_tokens")),
                       ("total_tokens", usage.get("total_tokens"))):
        if isinstance(value, int):
            result.usage[key] += value


def trace_event(result: AgentResult, kind: str, data: dict[str, Any]) -> None:
    if kind == "retry":
        result.retries += 1
    elif kind == "fallback":
        result.fallback_used = True
    elif kind == "model" and data.get("problem") == "empty_final":
        result.turn_limited = True
    if len(result.trace) < TRACE_MAX:
        result.trace.append({"k": kind, **data})


def error_output(exc: AppError, model: str) -> dict[str, Any] | None:
    """Yükselen hatanın kayda geçecek çıktısı: koşunun yapılmış adımları (CY2)."""
    return failed_output(completion(model, exc.result)["metadata"]["steps"]) if isinstance(exc, RunError) else None


def error_body(exc: AppError) -> dict[str, Any]:
    """Akışın hata olayı: kod, ileti, istek kimliği (ayrıntı varsa)."""
    body: dict[str, Any] = {"code": exc.code, "message": exc.message, "request_id": request_id_var.get() or ""}
    if exc.details:
        body["details"] = exc.details
    return body


def final_events(out: Encoder, model: str, assistant: AssistantDefinition, kind: str, value: Any) -> list[bytes]:
    """Akış kuyruğunun son öğesi: yetkili cevap (mühürlüde denetimden geçen cevap tek parça) ya da hata."""
    if kind == "done":
        head = [out.delta(value.answer)] if assistant.canary and value.answer else []
        return [*head, out.done(completion(model, value), value.answer)]
    if isinstance(value, AppError):
        return [out.error(error_body(value))]
    log.exception("agent.stream_failed", exc_info=value)
    return [out.error({"code": "internal_error", "message": "Beklenmeyen hata",
                       "request_id": request_id_var.get() or ""})]
