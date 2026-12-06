# TL kararı — VS: üretilen compose dosyası istisnası ve ADR-035 eki

Tarih: 2026-12-07 · Plan: docs/planlar/VS.md @ 765d4fb3f7ebf431e3ff89072203100b308b94bf

Soru (yönetici, tek soru): VS planının onayı; onay (1) üretilen `infra/compose.gpu.models.yml` dosyasının adım 1'de
kod sahibi (platform-engineer, `gpu_compose.py`) tarafından üretilip aynı commit'e girmesini (sahiplik istisnası) ve
(2) ADR-035'e güvenlik duvarı ekinin eklenmesini kapsar.

TL cevabı: "Onaylıyorum (Önerilen)"

Commit iletisinde: `TL istisnası: docs/denetim/2026-12-07-tl-karar-vs-uretilen-compose.md`.

Not (yönetici): plan yazımında planner yerel Docker denemesi için `alpine:latest` imajını TL onayı olmadan çekti
(2026-12-06 21:24 UTC); TL'ye bildirildi, imaj yerinde (silme ayrı izinle).
