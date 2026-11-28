# TL kararı — SA2 adım 3: pytest ≥ 9.2.0

Tarih: 2026-11-28

Bağlam: adım 3 tanısı (agent-engineer): `tests/modules/harness` karışık sıra kırığı (11 failed) kodumuzda değil, kilitli
pytest 9.1.1'deki gerilemede (9.1.0 #14004; aynı dizin komut satırında ikinci kez ziyaret edilince conftest
fikstürleri ikinci `Package` düğümüne bağlanmıyor). `--with pytest==X` denemesi: 9.0.3 ve 9.2.0 geçer, 9.1.x kırılır;
9.2.0 changelog #14635 düzeltmesi. Tam takım ve CI etkilenmez.

TL'ye soru: "SA2 adım 3 (test sırası sorunu) için agent-engineer kök nedeni buldu: bizim kodumuz değil, kilitli
pytest 9.1.1'deki bir gerileme (9.1.0'da gelmiş; aynı dizin komut satırında iki kez ziyaret edilince conftest
fikstürleri ikinci kısma bağlanmıyor). pytest 9.2.0 changelog'unda tam bu düzeltme var; denemede 9.0.3 ve 9.2.0
geçiyor, 9.1.x kırılıyor. Tam takım ve CI etkilenmiyor, yalnız elle karışık sıralı koşular. Ne yapalım?"
(seçenekler: "pytest ≥ 9.2.0'a yükselt (Önerilen)", "Şimdilik bırak").

TL'nin sözü (aynen): "pytest ≥ 9.2.0'a yükselt (Önerilen)".

Karar: plan sürüm 3 — adım 3 platform-engineer: `backend/pyproject.toml` pytest `>=9.2.0`, `backend/uv.lock` yükseltme;
harness test dosyaları değişmez.
