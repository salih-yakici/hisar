"""Ayarlar ortamdan. Kişinin kısa ömürlü anahtarı ve yenileme yetkisi oturum biletiyle (Redis) gelir; sırlar portal-api
servis belirteci (SG F2), Redis adresi (ACL parolası) ve telefon yolunun Basic parolası (TEL). Sırlar kasadan: kasa
okuyucu yan konteyner tmpfs'e yazar, burada `<AD>_FILE`'dan açılışta okunur (DZ3 C8); dosya henüz yoksa süreç açılmaz,
konteyner yeniden başlar."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def secret(name: str, default: str = "") -> str:
    """`<AD>_FILE` verilmişse dosyadan (yoksa hata), verilmemişse `<AD>` ortam değişkeninden (yerel test)."""
    if path := os.environ.get(f"{name}_FILE"):
        return Path(path).read_text(encoding="utf-8").strip()
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    redis_url: str = secret("REDIS_URL", "redis://localhost:6379/0")
    voice_url: str = os.environ.get("VOICE_SERVICE_URL", "http://voice-service:8400")
    agent_url: str = os.environ.get("AGENT_SERVICE_URL", "http://agent-service:8300")
    portal_url: str = os.environ.get("PORTAL_API_URL", "http://portal-api:8100")
    # voice-agent → portal-api servis belirteci (SG F2): görüşmede kurum belirtecini yeniler; yerelde boş olabilir
    portal_token: str = secret("PORTAL_TOKEN_VOICE_AGENT")
    # Telefon yolu (TEL, ADR-106): Asterisk'in Basic kimliği (`/voice-agent/sip`); parola kasadan, boşsa her bağlantı
    # reddedilir (T6). Kullanıcı adı sır değil, Asterisk'in `websocket_client` kaydıyla aynı
    telephony_user: str = os.environ.get("TELEPHONY_WS_USER", "asterisk")
    telephony_password: str = secret("TELEPHONY_WS_PASSWORD")
    max_sessions: int = int(os.environ.get("VOICE_AGENT_MAX_SESSIONS", "8"))        # bu süreçte aynı anda görüşme
    denoise: bool = os.environ.get("VOICE_AGENT_DENOISE", "0") == "1"                # DPDFNet (ölçümle karar)
    denoise_model: str = os.environ.get("VOICE_AGENT_DENOISE_MODEL", "/app/models/dpdfnet2.onnx")
    # Konuşmacı doğrulama (KV, ADR-089 ek 6): kurum başına biletle açılır; model süreçte tek, hesap sınırı süreçte
    speaker_model: str = os.environ.get("VOICE_AGENT_SPEAKER_MODEL",
                                        "/app/models/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx")
    speaker_workers: int = int(os.environ.get("VOICE_AGENT_SPEAKER_WORKERS", "2"))
    # Cevap bu kadar saniye gecikirse (araç olayı da gelmediyse) "uzun bekleme" cümlesi (bekleme ifadeleri); tipik
    # bekleme ~2,5 sn, yalnızca alışılmadık gecikmede söylensin
    waiting_after_s: float = float(os.environ.get("VOICE_AGENT_WAITING_AFTER_S", "3.0"))
    sample_rate_in: int = 16_000                                                    # Silero 8 / 16 kHz; Whisper 16
    sample_rate_out: int = 48_000                                                   # VoxCPM2 çıktısı (pcm)


SETTINGS = Settings()
