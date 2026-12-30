"""Çalıştırmanın bağlamı (ANAYASA §6.1 Ç3, H20 adım 3): tipli ve değişmez; ajana `runtime.context` olarak gider.

İstek gövdesinden çıkarılanlar (kanal, onaylayan özne, gömme oturumu, kalıcı çalışma alanı, onay kararı, sürüm)
burada; çalıştırıcı nesnesinde istek durumu tutulmaz.
"""
from __future__ import annotations

import hashlib
import re
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from modules.conversations.contract import PROJECT_INSTRUCTIONS_MAX
from modules.harness.contract import Channel
from modules.harness.domain import recorded as recorded_mod
from modules.harness.domain.assistant import ASSISTANT_PREFIX, ProjectInstructions
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.decision import Decision
from modules.harness.domain.decision import parse as parse_decision
from modules.harness.domain.run import end_user_if_valid
from modules.harness.domain.run_detail import RunDetailLog
from modules.harness.domain.run_images import RunImages
from modules.studio.contract import DRAFT_SLUG, RESERVED_SLUGS, SLUG_PATTERN, Environment


@dataclass(frozen=True)
class RunContext:
    """Bir isteğin (ve alt asistan zincirinin) değişmez bağlamı. Alt asistan kendi çağıranıyla (`replace`) koşar."""
    caller: CallerKey
    channel: Channel = Channel.API
    environment: Environment = Environment.PRODUCTION   # ADR-047
    run_id: uuid.UUID | None = None             # çalıştırma API'si (ADR-046) ve Langfuse oturumu
    owner: str | None = None                    # üretilen dosyanın sahibi
    workspace_id: uuid.UUID | None = None       # kalıcı çalışma alanı (ADR-053), yalnızca portal
    approvals_ready: bool = False               # onay için durulabilir (kullanıcı + bekleyen işlem + checkpointer)
    embed_write: bool = False                   # gömmede yazmaya izin (ADR-054)
    record_mode: bool = False                   # değerlendirme kayıt kipi (ADR-047)
    recorded: recorded_mod.Recorded | None = None   # değerlendirmenin kayıtlı yanıtları
    inline_files: Mapping[str, bytes] = field(default_factory=dict[str, bytes])   # çalıştırma API'sinin girdi dosyaları
    resuming: bool = False                      # onay kararıyla devam (aynı koşunun yeni çalıştırması)
    durable: bool = False                       # arka plan koşusu (DBOS): checkpointer'lı, thread = koşu kimliği
    recovering: bool = False                    # düşen arka plan koşusu yeniden yürütülüyor: grafik kaldığı yerden
    thread: str | None = None                   # Agent Protocol thread'i (8a): durum checkpoint'te, koşular arası kalır
    end_user: str | None = None                 # son kullanıcı (8d): koşu kaydına ve LiteLLM'e (`user`), yalnızca API
    # Portal konuşmasının saklı özeti (AM2): None → özet kipi kapalı (geçmiş pencereyle kırpılır); "" → kip açık,
    # henüz özet yok. Kipte eski geçmiş düşmez, özetlenir; yeni özet cevapla döner, konuşma saklar
    summary: str | None = None
    memory_admin: bool = False                  # asistan belleği önerebilir (AM5; portal düzenleyebilene verir)
    # Koşunun resimleri (GR): bayt yalnızca istek belleğinde, kök koşunun ana model çağrısına ara katmanla girer;
    # durumda (checkpoint) yalnızca yer tutucu. `AgentRunner.handle` çözümden sonra kurar; yoksa None
    images: RunImages | None = None
    # Kişisel projenin kalıcı talimatı (KPA, ADR-110): portal-api kayıttan okur; yalnızca portal sohbet anahtarı ve
    # portal kanalında okunur, istemde yalnızca genel hedefte kullanılır (`AssistantResolver`). None → proje yok
    project_instructions: ProjectInstructions | None = None
    # Kök form taslağı mı (kaydedilmemiş ayarla deneme): alt görev, plan adımı ve alt asistan da bu bağlamla koşar,
    # yazma yasağı onlara da iner (`draft_write_allowed`). Addan ayrı: hiç kaydedilmemiş asistanın adı yoktur (KGD)
    draft: bool = False
    details: RunDetailLog | None = None         # koşu ayrıntısının günlüğü (KAY); kayıt kapalıysa None
    draft_assistant: str | None = None          # denenen kayıtlı asistanın kısa adı; yalnızca `rule_slug` okur

    def rule_slug(self, slug: str) -> str:
        """Kurum araç kurallarının (ADR-049) eşleştiği ad: taslakta denenen asistanın adı (kökte, alt görevde, plan
        adımında), değilse koşan asistanın kendi adı — alt asistana kökün kuralı değil kendi kuralı uygulanır."""
        return self.draft_assistant or slug if slug == DRAFT_SLUG else slug


def run_context(caller: CallerKey, body: dict[str, Any], *, approvals_possible: bool, run_id: uuid.UUID | None = None,
                inline_files: Mapping[str, bytes] | None = None, durable: bool = False,
                recovering: bool = False, thread: str | None = None) -> RunContext:
    """İstek gövdesinden bağlam. Çağıranın onaylayan öznesi (ADR-046) bağlamdaki `caller.user`'a yazılır."""
    slug = str(body.get("model", "")).partition(":")[2]
    draft = str(body.get("model", "")).removeprefix(ASSISTANT_PREFIX) == DRAFT_SLUG
    channel = channel_of(caller, body)
    if caller.background and channel != Channel.EVAL:
        # SG F2 §10.1: kullanıcısız portal işi (belirteçsiz, kimlik iş kaydından) yalnızca değerlendirme kanalında —
        # yazma kuru çalışır; sohbet / ses / araçla gerçek yazma kurum belirteci ister
        raise AppError("forbidden", 403, "Bu anahtar yalnızca değerlendirme koşusu içindir")
    meta = meta if is_object(meta := body.get("metadata")) else {}
    # Değerlendirme (ADR-047): bağlı sisteme gidilmez, kayıtlı yanıtlar; kayıt kipinde okumalar canlı, çıktı döner
    record_mode = channel == Channel.EVAL and meta.get("hisar_record") is True
    recorded = None if channel != Channel.EVAL or record_mode else (
        recorded_mod.parse(meta.get("hisar_eval")) or recorded_mod.Recorded((), ()))
    caller = replace(caller, user=caller.user or approver(caller, body, channel))
    return RunContext(
        caller, channel, Environment.TEST if split_version(slug)[1] == "test" else Environment.PRODUCTION, run_id,
        caller.user or embed_session(caller, body),
        workspace(caller, body) if channel == Channel.PORTAL else None,
        caller.user is not None and approvals_possible, embed_write(caller, body), record_mode, recorded,
        dict(inline_files or {}), is_object(meta.get("hisar_action")), durable and run_id is not None,
        recovering and durable and run_id is not None, thread,
        end_user_if_valid(body.get("user")) if channel == Channel.API else None,
        conversation_summary(caller, body) if channel == Channel.PORTAL else None,
        # yönetici: belirteçten (SG F2); taslakta öneri yok, kart açılmaz (KGD)
        channel == Channel.PORTAL and caller.is_portal_chat and caller.manager and not draft,
        project_instructions=project_instructions(caller, body) if channel == Channel.PORTAL else None,
        draft=draft, draft_assistant=draft_assistant(caller, body) if draft else None)


def draft_assistant(caller: CallerKey, body: dict[str, Any]) -> str | None:
    """metadata.draft.assistant: denenen kayıtlı asistanın kısa adı (KGD). Yalnızca portal sohbet anahtarından (gövdeyi
    portal-api kurar, ad kayıttan). Alan yoksa None (hiç kaydedilmemiş asistan); varsa ve geçersizse istek reddedilir:
    sessizce adsız sayılsa kural atlanırdı."""
    meta = meta if is_object(meta := body.get("metadata")) else {}
    raw = meta.get("draft")
    if not caller.is_portal_chat or not is_object(raw) or "assistant" not in raw:
        return None
    slug = raw["assistant"]
    if not isinstance(slug, str) or not SLUG_PATTERN.fullmatch(slug) or slug in RESERVED_SLUGS:
        raise AppError("validation_error", 422, "Taslağın asistan adı geçersiz")
    return slug


SUMMARY_MAX_CHARS = 12000          # saklı özetin modele giden tavanı (özet tavanı token × karakter, pay ile)


def conversation_summary(caller: CallerKey, body: dict[str, Any]) -> str | None:
    """metadata.hisar_summary = {text}: portal konuşmasının saklı özeti (AM2). Yalnızca portal sohbet anahtarından
    (gövdeyi portal-api kurar); kip işareti alanın varlığıdır."""
    meta = meta if is_object(meta := body.get("metadata")) else {}
    raw = meta.get("hisar_summary")
    if not caller.is_portal_chat or not is_object(raw):
        return None
    text = raw.get("text")
    return text[:SUMMARY_MAX_CHARS] if isinstance(text, str) else ""


def project_instructions(caller: CallerKey, body: dict[str, Any]) -> ProjectInstructions | None:
    """metadata.hisar_project = {instructions, shared}: kişisel projenin talimatı (KPA, ADR-110). Yalnızca portal sohbet
    anahtarından (gövdeyi portal-api sunucudaki kayıttan kurar); API / gömme / görev anahtarında yok sayılır. Kayıt
    tavanıyla kırpılır; kurumun kısıtı çözücüde. Boş → None (istem değişmez).
    `shared` (PPY): alan yoksa paylaşılmamış (işareti tanımayan portal); varsa ve açıkça `false` değilse paylaşılmış
    (bozuk değer kapalı yöne düşer)."""
    meta = meta if is_object(meta := body.get("metadata")) else {}
    raw = meta.get("hisar_project")
    if not caller.is_portal_chat or not is_object(raw) or not isinstance(text := raw.get("instructions"), str):
        return None
    text = text.strip()[:PROJECT_INSTRUCTIONS_MAX]
    return ProjectInstructions(text, shared=raw.get("shared", False) is not False) if text else None


def split_version(slug: str) -> tuple[str, int | str | None]:
    """`ad@v3` → ("ad", 3); `ad@test` → ("ad", "test") (test ortamı, ADR-047); sürümsüz → (ad, None). Bozuk ek:
    bulunamadı (yanlış sürüme sessizce düşmez)."""
    if "@" not in slug:
        return slug, None
    name, _, tag = slug.partition("@")
    if tag == "test":
        return name, "test"
    if not re.fullmatch(r"v[1-9][0-9]{0,5}", tag):
        raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
    return name, int(tag[1:])


def approver(caller: CallerKey, body: dict[str, Any], channel: Channel) -> str | None:
    """Onay verecek özne (ADR-046). Portal: kullanıcının kendisi (anahtar metadata'sı). API: anahtarın izi — aynı
    anahtar karar verir. Gömme: müşterinin sunucusunun oturuma verdiği ziyaretçi kimliği (yalnızca portal-api'nin
    gömme anahtarından okunur; ziyaretçi değiştiremez)."""
    if caller.is_portal_chat:
        return caller.user
    if caller.is_embed:
        meta = meta if is_object(meta := body.get("metadata")) else {}
        visitor = meta.get("hisar_embed_user")
        return f"embed:{visitor}"[:200] if isinstance(visitor, str) and visitor.strip() else None
    if channel == Channel.API:
        return "api:" + hashlib.sha256(caller.key.encode()).hexdigest()[:24]
    return None


def embed_write(caller: CallerKey, body: dict[str, Any]) -> bool:
    meta = meta if is_object(meta := body.get("metadata")) else {}
    return caller.is_embed and meta.get("hisar_embed_write") is True


def embed_session(caller: CallerKey, body: dict[str, Any]) -> str | None:
    """Kimliksiz gömme oturumu: üretilen dosyanın sahibi oturumdur (yalnızca o oturum indirir)."""
    meta = meta if is_object(meta := body.get("metadata")) else {}
    sid = meta.get("hisar_embed_session")
    return f"embedsess:{sid}"[:200] if caller.is_embed and isinstance(sid, str) and sid else None


def workspace(caller: CallerKey, body: dict[str, Any]) -> uuid.UUID | None:
    """metadata.hisar_workspace: portal sohbetinde konuşma kimliği (ADR-053). Yalnızca portal sohbet anahtarından."""
    if not caller.is_portal_chat:
        return None
    meta = meta if is_object(meta := body.get("metadata")) else {}
    try:
        return uuid.UUID(str(meta.get("hisar_workspace"))) if meta.get("hisar_workspace") else None
    except ValueError:
        return None


def action(body: dict[str, Any]) -> Decision | None:
    """metadata.hisar_action = {id, decision: approve | reject | edit | respond, args?, message?}. Karar yalnızca
    işlemi öneren özneden kabul edilir (onay deposu denetler); yazma bu kanalda onaylıysa okunur."""
    meta = meta if is_object(meta := body.get("metadata")) else {}
    raw = meta.get("hisar_action")
    return parse_decision(raw) if is_object(raw) else None


def channel_of(caller: CallerKey, body: dict[str, Any]) -> Channel:
    """Koşu kanalı (ADR-031). Değerlendirme koşusu portal anahtarıyla gelir ve kendini işaretler: sağlık
    ölçülerine girmez. İşareti başka anahtar koysa yalnızca kendi kurumunun ölçüsünü etkiler."""
    if caller.is_phone:
        # Telefon (TEL, ADR-106): kanal anahtarın amacından, her zaman ses (yazma aracı yok); gövde işareti genişletemez
        return Channel.VOICE
    meta = meta if is_object(meta := body.get("metadata")) else {}
    if caller.is_portal_chat and meta.get("hisar_channel") == Channel.EVAL:
        return Channel.EVAL
    if caller.is_portal_chat and meta.get("hisar_channel") == Channel.VOICE:
        # Sesli görüşme (SES S6): voice-agent kişinin portal anahtarıyla çağırır; yazma araçları bu kanalda yok
        return Channel.VOICE
    if caller.is_embed and meta.get("hisar_channel") == Channel.PREVIEW:
        # Asistan önizlemesi (gövdeyi portal-api kurar, son kullanıcı değiştiremez); işaret yalnızca daraltır:
        # yazma kuru çalışır, sağlık ölçülerine girmez
        return Channel.PREVIEW
    return (Channel.PORTAL if caller.is_portal_chat else Channel.EMBED if caller.is_embed
            else Channel.TASK if caller.is_task else Channel.API)
