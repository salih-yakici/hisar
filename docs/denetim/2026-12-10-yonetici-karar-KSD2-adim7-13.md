# KSD2 adım 7 ve 13 — yönetici kararı (sahiplik, ADR-102 madde 2 (A))

Plan: `docs/planlar/KSD2.md` sürüm 4 @ dd729a95 (UYGUN: `docs/denetim/2026-12-10-ksd2-tasarim-2.md`).

1. Adım 7 (devops): `backend/tests/test_litellm_config.py` (sahibi test-engineer) koruyucu `extra_headers` beklentisi
   iki ada (`hisar-guard-token`, geçiş adı `x-hisar-guard-token`) ve "ilk ad `x-` ile başlamaz" kuralına çevrilir;
   yalnızca bu beklenti, adım 7 commit'inde (KSD adım 3 emsali).
2. Adım 13 (agent-engineer): `backend/tests/test_eval_patterns.py` (sahibi test-engineer) saat notu beklentisi
   (`"Şu an:"`, KSD'de `[-2]`) araç şemasına (`current_time`) çevrilir; `backend/tests/contracts/platform/test_tenant_timezone.py:9`
   (sahibi platform-engineer) "saat notu" belge dizesi düzeltilir — ikisi de yalnızca bu satırlar, adım 13 commit'inde.
Gerekçe: planlanan davranış değişikliğinin doğrudan tüketicileri; ayrı sahip turu aynı satırı aynı biçimde değiştirir.
Commit iletilerinde `Yönetici kararı: docs/denetim/2026-12-10-yonetici-karar-KSD2-adim7-13.md`.
