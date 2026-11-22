"""voice-agent (SES S6, ADR-089): sesli görüşmenin medya geçidi.

ONNX Runtime (Silero VAD, tur modeli, DPDFNet) telemetrisi kapalı: platformdan dışarıya telemetri yok (§7.11).
Asıl kapatma `ORT_DISABLE_TELEMETRY=1` (imaj ve compose; 1DS istemcisi hiç açılmaz); burada ayrıca olaylar kapatılır.

İçerik loglanmaz (§7): Pipecat DEBUG / INFO'da konuşma metnini yazar (ör. "Generating TTS [metin]"); loguru süzgeciyle
Pipecat ve diğer kütüphanelerden yalnızca WARNING ve üstü, kendi loglarımızdan (`agent`, içeriksiz) INFO ve üstü.

Satır JSON (DZ1 B4, loguru'nun kendi `serialize` seçeneği): Alloy seviyeyi `record.level.name`'den okur, ErrorLogBurst
voice-agent hatasını görür. `diagnose=False`: hata izinde yerel değişkenlerin değeri basılmaz (§7.7)."""
import sys

import onnxruntime as _ort
from loguru import logger

_ort.disable_telemetry_events()

LOG_FILTER = {"": "WARNING", "agent": "INFO"}
SINK_OPTIONS = {"filter": LOG_FILTER, "level": "DEBUG", "serialize": True, "diagnose": False}
logger.remove()
logger.add(sys.stderr, **SINK_OPTIONS)
