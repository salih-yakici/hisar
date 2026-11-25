"""voice sözleşmesinin değer kümeleri (DZ4 adım 5; DZ6): ses, seslendirme kanalı, sözlük, rıza, kurum sesi durumu,
duygu, kontrol sonucu, tını, ses etiketi. `modules.voice.contract` bunları dışa verir."""
from __future__ import annotations

from enum import StrEnum
from typing import Literal


class VoiceKind(StrEnum):
    """Seçilebilen sesin kaynağı: katalog | kurum sesi (S4; kimlik sesin UUID'si)."""
    PRESET = "preset"
    CLONE = "clone"


class VoiceProfileKind(StrEnum):
    CLONE = "clone"            # rızalı kişi sesi
    DESIGNED = "designed"      # modelin ürettiği yapay ses


class VoiceStatus(StrEnum):
    DRAFT = "draft"
    CONSENT_PENDING = "consent_pending"
    APPROVAL_PENDING = "approval_pending"
    APPROVED = "approved"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class ConsentStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"      # cümle doğrulandı, örnek bekleniyor
    ACCEPTED = "accepted"
    DECLINED = "declined"
    EXPIRED = "expired"


class SynthesisChannel(StrEnum):
    """Seslendirme kaydının kanalı (S4b)."""
    API = "api"
    STUDIO = "studio"
    PREVIEW = "preview"


class LexiconKind(StrEnum):
    TTS = "tts"                # yazılış → okunuş
    STT = "stt"                # tanınacak kelime (Whisper ipucu)


# DZ6 (SON V3, ADR-099): dış API'ye ve model çıktısına değen değerler İngilizce. Genişletme adımı: eski Türkçe üyeler
# yalnızca şema uyumu için durur (göç N veriyi yeni değere çevirdi; kod yalnızca yeni değeri yazar ve döner); V4 eski
# üyeleri kaldırır. Yazılan / kabul edilen küme: `SENTIMENTS`, `CHECK_RESULTS`, `VOICE_GENDERS`, `VOICE_TAGS`.
class Sentiment(StrEnum):
    """Görüşmenin / kaydın genel tonu (model çıktısı; toplu iş ve sesli görüşme analizi)."""
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    OLUMLU = "olumlu"              # eski (V4'te kalkar)
    NOTR = "notr"                  # eski (V4'te kalkar)
    OLUMSUZ = "olumsuz"            # eski (V4'te kalkar)


class CheckResult(StrEnum):
    """Kontrol maddesinin sonucu (model çıktısı): uydu · uymadı · görüşmede gerektiren durum olmadı."""
    MET = "met"
    NOT_MET = "not_met"
    NOT_APPLICABLE = "not_applicable"
    UYDU = "uydu"                  # eski (V4'te kalkar)
    UYMADI = "uymadi"              # eski (V4'te kalkar)
    GECERSIZ = "gecersiz"          # eski (V4'te kalkar)


class VoiceGender(StrEnum):
    """Hazır ya da tasarlanmış sesin tınısı."""
    FEMALE = "female"
    MALE = "male"
    KADIN = "kadin"                # eski (V4'te kalkar)
    ERKEK = "erkek"                # eski (V4'te kalkar)


class VoiceTag(StrEnum):
    """Ses kataloğunun kullanım alanı."""
    CALL_CENTER = "call_center"
    ANNOUNCEMENT = "announcement"
    NARRATION = "narration"
    CAGRI_MERKEZI = "cagri_merkezi"    # eski (V4'te kalkar)
    DUYURU = "duyuru"                  # eski (V4'te kalkar)
    ANLATIM = "anlatim"                # eski (V4'te kalkar)


SENTIMENTS = (Sentiment.POSITIVE, Sentiment.NEUTRAL, Sentiment.NEGATIVE)
CHECK_RESULTS = (CheckResult.MET, CheckResult.NOT_MET, CheckResult.NOT_APPLICABLE)
VOICE_GENDERS = (VoiceGender.FEMALE, VoiceGender.MALE)
VOICE_TAGS = (VoiceTag.CALL_CENTER, VoiceTag.ANNOUNCEMENT, VoiceTag.NARRATION)

# Portal sorgu parametresi ve `CheckOut.result` için satır içi tip (DZ6, SON V3): şemada adlı enum değil satır içi değer
# listesi kalır ki üretilen ön yüz dizilerinin adı hat boyunca değişmesin (ADR-098 ek 3). Tek tanım; üyeleri enum'la
# aynı (tests/modules/voice/test_values.py). V4 ikisini birlikte daraltır.
SentimentIn = Literal["positive", "neutral", "negative", "olumlu", "notr", "olumsuz"]
CheckResultIn = Literal["met", "not_met", "not_applicable", "uydu", "uymadi", "gecersiz"]
