"""Kurum sesi ve rıza kuralları (SES S4a, ADR-088 eki): durum geçişleri, girdi temizleme, doğrulama cümlesi ve
puanı, bağlantı sırrı, WAV süresi. Saf."""
from __future__ import annotations

import base64
import hashlib
import io
import re
import secrets
import wave
from dataclasses import replace
from difflib import SequenceMatcher
from uuid import UUID

from hisar_core.errors import AppError
from modules.voice.contract import VoiceDraft

# Rıza metni (sürümlü; değişirse sürüm değişir, eski rızalar eski sürümle kayıtlı kalır). Hukuk incelemesi: TL.
CONSENT_VERSION = "2026-11-08"
CONSENT_TEXT = (
    "Sesimin örnek kaydının alınmasına ve bu kayıttan yapay zekâyla üretilen bir ses oluşturulmasına açık rıza "
    "veriyorum. Ses yalnızca bu kurumun Hisar platformunda, kurumun yetkili kişilerince ve kurum içinde "
    "kullanılabilir; ses verim kurumun veri merkezinden çıkmaz. Üretilen her kayıt denetim kaydına yazılır. Rızamı "
    "istediğim zaman kuruma bildirerek geri çekebilirim; geri çekildiğinde ses her yerde kullanıma kapanır ve örnek "
    "kaydım silinir."
)

ACTIONS: dict[str, tuple[str, ...]] = {          # eylem → izinli başlangıç durumları
    "update": ("draft", "consent_pending", "approval_pending", "approved", "suspended"),
    "invite": ("draft", "consent_pending"),
    "approve": ("approval_pending",),
    "suspend": ("approved",),
    "resume": ("suspended",),
    "revoke": ("approval_pending", "approved", "suspended"),
    "delete": ("draft", "consent_pending", "revoked"),
}
ACTIVE = ("draft", "consent_pending", "approval_pending", "approved", "suspended")   # kurum sınırına sayılır
VOICE_NAME_MAX, OWNER_NAME_MAX, VOICE_DESCRIPTION_MAX = 60, 80, 200
ALLOWED_KEYS_MAX, ALLOWED_KEY_CHARS = 20, 120
TOKEN_BYTES = 64              # bağlantı belirteci: kurum (16) + rıza (16) + sır (32)
PASS_SCORE = 0.8              # duyulan / beklenen cümle kelime benzerliği eşiği
MAX_ATTEMPTS = 5              # bağlantı başına doğrulama denemesi; dolunca bağlantı geçersiz
PREFIX = "Sesimin kopyalanmasına izin veriyorum"
WORDS = (
    "elma", "deniz", "kalem", "bulut", "masa", "kitap", "orman", "güneş", "kapı", "şehir", "nehir", "kartal",
    "bahçe", "yaprak", "pencere", "köprü", "limon", "çiçek", "dağ", "tren", "gemi", "kum", "yıldız", "saat",
    "anahtar", "defter", "sokak", "çay", "ekmek", "rüzgâr", "ada", "taş", "kedi", "balık", "fener", "harita",
    "zeytin", "karpuz", "kale", "ırmak", "uçak", "bisiklet", "müzik", "resim", "yağmur", "kar", "ay", "orkide",
)
_ALNUM = re.compile(r"[0-9a-zçğıöşüâîû]+")


def require(status: str, action: str) -> None:
    if status not in ACTIONS[action]:
        raise AppError("invalid_voice_state", 409, f"Bu ses şu durumda bu işleme açık değil: {status}",
                       details=[{"field": "status", "issue": status}])


def clean_draft(draft: VoiceDraft) -> VoiceDraft:
    name, owner = " ".join(draft.name.split()), " ".join(draft.owner_name.split())
    description = " ".join(draft.description.split())
    keys = tuple(dict.fromkeys(k.strip() for k in draft.allowed_keys if k.strip()))
    problems: list[dict[str, str]] = []
    if not 1 <= len(name) <= VOICE_NAME_MAX:
        problems.append({"field": "name", "issue": "length"})
    if not 1 <= len(owner) <= OWNER_NAME_MAX:
        problems.append({"field": "owner_name", "issue": "length"})
    if len(description) > VOICE_DESCRIPTION_MAX:
        problems.append({"field": "description", "issue": "length"})
    if len(keys) > ALLOWED_KEYS_MAX or any(len(k) > ALLOWED_KEY_CHARS for k in keys):
        problems.append({"field": "allowed_keys", "issue": "length"})
    if problems:
        raise AppError("validation_error", 422, "Ses bilgileri geçersiz", details=problems)
    return replace(draft, name=name, owner_name=owner, description=description, allowed_keys=keys)


def new_phrase() -> str:
    """Önceden kaydedilmiş bir sesle geçilemesin: her bağlantıya rastgele dört kelime."""
    picks = secrets.SystemRandom().sample(WORDS, 4)
    return f"{PREFIX}: {', '.join(picks)}."


_FOLD = str.maketrans({"ı": "i", "â": "a", "î": "i", "û": "u"})


def _words(text: str) -> list[str]:
    """Noktalı / noktasız i ayrımı da sayılmaz (yazıya dökme büyük harfte ikisini karıştırabilir)."""
    return _ALNUM.findall(text.replace("İ", "i").replace("I", "i").lower().translate(_FOLD))


def phrase_score(expected: str, heard: str) -> float:
    """Kelime dizisi benzerliği (0–1): noktalama, büyük / küçük harf ve şapka farkı sayılmaz."""
    a, b = _words(expected), _words(heard)
    return round(SequenceMatcher(None, a, b, autojunk=False).ratio(), 3) if a else 0.0


def wav_seconds(data: bytes) -> float:
    """Tarayıcı kaydı 16 kHz tek kanal WAV'a çevirir (ön yüz `recordingToWav`); başka biçim reddedilir."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            rate, frames = w.getframerate(), w.getnframes()
    except (wave.Error, EOFError) as exc:
        raise AppError("voice_sample_invalid", 422, "Kayıt okunamadı; tarayıcıdan yeniden kaydet (WAV)") from exc
    if rate <= 0:
        raise AppError("voice_sample_invalid", 422, "Kayıt okunamadı; tarayıcıdan yeniden kaydet (WAV)")
    return frames / rate


def check_sample(seconds: float, min_s: int, max_s: int) -> None:
    if not min_s <= seconds <= max_s:
        raise AppError("voice_sample_invalid", 422, f"Örnek kayıt {min_s}–{max_s} saniye olmalı ({seconds:.0f} sn)",
                       details=[{"field": "sample", "issue": "duration"}])


_INVALID = ("consent_link_invalid", 404, "Bağlantı geçersiz ya da süresi dolmuş; kurumundan yeni bağlantı iste")


def make_token(tenant_id: UUID, consent_id: UUID) -> tuple[str, bytes]:
    """Bağlantı = kurum + rıza kimliği + 32 bayt sır (base64url). Veritabanında yalnızca sırrın özeti."""
    secret = secrets.token_bytes(32)
    raw = tenant_id.bytes + consent_id.bytes + secret
    return base64.urlsafe_b64encode(raw).decode().rstrip("="), hashlib.sha256(secret).digest()


def parse_token(token: str) -> tuple[UUID, UUID, bytes]:
    """→ (kurum, rıza, sırrın özeti). Bozuksa consent_link_invalid (ayrım verilmez)."""
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
    except (ValueError, TypeError):
        raise AppError(*_INVALID) from None
    if len(raw) != TOKEN_BYTES:
        raise AppError(*_INVALID)
    return UUID(bytes=raw[:16]), UUID(bytes=raw[16:32]), hashlib.sha256(raw[32:]).digest()


def invalid_link() -> AppError:
    return AppError(*_INVALID)


def engine_name() -> str:
    """Modelin kayıt defterindeki ad: kurumu, kişiyi ya da sesi ele vermez."""
    return f"hv{secrets.token_hex(10)}"
