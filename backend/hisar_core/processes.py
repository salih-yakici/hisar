"""DBOS süreç (uygulama) adları (DZ4 adım 1, K3): kuyruk satırı işi bu adla taşır, değer değişirse eski satırlar
sahipsiz kalır. Süreç kimliği altyapıdır, iş kavramı değil (B6); modüller `apps/`'i import edemediği için yer çekirdek.
Kuyruk ve iş akışı adları sahibin sözleşmesindedir."""
from __future__ import annotations

PORTAL_APP = "hisar-portal"      # portal-api süreç içi işçisi (bildirim, olay, görev, ekip eşitleme, değerlendirme)
RUNS_APP = "hisar-runs"          # agent-service runs-worker (arka plan koşusu, harness olayları)
INGEST_APP = "hisar-ingest"      # ingest-worker
VOICE_APP = "hisar-voice"        # voice-worker (toplu transkripsiyon, görüşme kaydı)
WEBHOOK_APP = "hisar-webhook"    # agent-service webhook-worker
