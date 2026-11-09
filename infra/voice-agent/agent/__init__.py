"""voice-agent (SES S6, ADR-089): sesli görüşmenin medya geçidi.

ONNX Runtime (Silero VAD, tur modeli, DPDFNet) telemetrisi kapalı: platformdan dışarıya telemetri yok (§7.11).
Asıl kapatma `ORT_DISABLE_TELEMETRY=1` (imaj ve compose; 1DS istemcisi hiç açılmaz); burada ayrıca olaylar kapatılır."""
import onnxruntime as _ort

_ort.disable_telemetry_events()
