PLAN SÜRÜMÜ: `e6d0efe5b32b583d9009ab4656818abb3a7d3ba4` — `docs/planlar/AKS.md` (sürüm 1)
KARAR: UYGUN
ÖZET: AKS teslim kapısı. Aralık `f77e29af..e78599c4` (f2783e27, c64017bf, cfa56a4c, e78599c4) UYGUN plan sürümüyle aynı kapsamda. Tasarım kaydındaki üç teslim notu karşılandı. Security onayı kayıtlı. Kapılar yeşil, yeni ihlal yok.

BULGULAR (önem sırasıyla):
Yok.

Doğrulananlar:
- **Kapı ön koşulu (§10):**
  - `docs/denetim/2026-12-08-aks-tasarim.md` kaydında `KARAR: UYGUN` ve PLAN SÜRÜMÜ e6d0efe5.
  - `git diff e6d0efe5 HEAD -- docs/planlar/AKS.md` boş.
  - `python3 .github/scripts/tl_approval.py 46d8906b HEAD` → "6 commit denetlendi, 0 sorunlu", çıkış 0. Taban origin/main 46d8906b.
- **Kapsam (madde 1):** `git diff --stat f77e29af..HEAD` 11 dosya, +91/−7. Hepsi plandaki dosya listesinden ya da teslim notlarından geliyor:
  - plandaki dosyalar: `infra/compose.yml`, `backend/tests/test_compose_hardening.py`, `infra/Makefile`, `infra/host/update.sh`, `infra/host/production-cutover.sh`, `docs/04`, `docs/05`, `docs/18`;
  - teslim notundan gelen dosya: `docs/16`;
  - iki `docs/denetim` kaydı.
  - Uygulama kodu, şema ve sözleşme değişmedi.
- **Tasarım uyumu (madde 4, 6):**
  - Compose değişmezi `LENGTH_OF_LITELLM_GENERATED_KEY: "32"` (compose.yml:290–291).
  - `litellm-settings` hedefi şöyle çalışıyor:
    - LiteLLM'in kendi `PATCH /update/ui_settings` ucunu çağırıyor.
    - Doğrulamayı `GET /get/ui_settings` yanıtının `["values"]` alanından okuyor.
    - Ana anahtarı konteyner ortamından alıyor; `.env` okunmuyor.
    - İstekleri vekilsiz atıyor (`ProxyHandler({})`).
    - Hazırlık beklemesi 120 sn sonunda açık hata veriyor ve sıfırdan farklı çıkıyor.
    - Yanıt basılmıyor.
  - `update.sh:200` adımı hatayı yutmuyor (`set -euo pipefail`).
  - Yama yok (§1.1). Doğrudan SQL ya da önbellek atlama yok.
- **Testler davranışı ölçüyor mu (madde 9):** `test_litellm_generates_256_bit_keys` compose ortamındaki değeri sabitliyor; plandaki desenle aynı. Uçtan uca kanıt yerel deneme (25 → 46; eski anahtar 200; elle değer 200 → 403; idempotent; yeniden başlatmadan sonra 403). Security kaydı da bunu raporluyor.
- **Sahiplik ve onaylar (madde 10):**
  - Bütün değişen yollar devops'un ya da değişikliğin sahibinin.
  - Test dosyası "Testi kim yazar" kuralına göre değişikliği yapanın; test-engineer'a danışıldığı iletide yazılı.
  - Veto alanındaki security onayı `docs/denetim/2026-12-08-aks-security.md` (aralık f77e29af..cfa56a4c, ONAY). e78599c4 yalnızca `docs/denetim/` kaydı.
  - Yönetici kararı kaydı (`2026-12-08-yonetici-karar-AKS-inceleme.md`) ADR-102 madde 2 (A) kapsamında: iki DÜŞÜK düzeltme ve iki DÜŞÜK'ü değiştirmeme kararı. Hiçbiri (C) türüne girmiyor; test ya da kabul ölçütü gevşetilmemiş.
- **Tabanlar (madde 2, 3):** taban dosyalarına ve izin listelerine dokunulmamış (diff stat). Yeni mimari ihlal yok.
- **Etki (madde 12):** taşıma ya da yeniden adlandırma yok. Haritadaki tüketiciler değişmeden doğru (log maskesi, Alloy süzgeci, `sk-` önek denetimleri). Belge tüketicileri iletideki `Tüketici:` satırlarıyla güncellenmiş.
- **Göç, yeni tablo, dış sözleşme (madde 7, 8, 11):** yok, uygulanmaz.

Koşulan kapılar (worktree, HEAD e78599c4; kendim koştum):
- `uv run --frozen ruff check .` → 0.
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0.
- `bash -n infra/host/update.sh infra/host/production-cutover.sh` → 0.
- `uv run --frozen pytest -q` → "4340 passed, 11 skipped, 45 deselected, 1 warning in 396.18s". Başarısız test yok. Bu koşu cfa56a4c'yi de içeren HEAD üzerinde; yönetici kararı madde 5'teki sıra açığı böylece kapandı.
- Koşulmayanlar: voice-agent, watermark, pip-audit (bu aralıkta değişmediler), ön yüz kapıları (ön yüz değişmedi), `docker compose config` (`.env` okuyacağı için koşulmadı; compose YAML'ını test takımı ayrıştırıyor), E2E (§9).

Şartların durumu (önceki kayıt `docs/denetim/2026-12-08-aks-tasarim.md`, TESLİM NOTLARI):
1. `docs/16-uretim-gecisi.md:112,124` → karşılandı. c64017bf iki listeye de `litellm-settings`'i `kc-sync-realms`'tan sonra ekliyor; iletide `Tüketici:` satırı var.
2. `docs/16-uretim-gecisi.md:32` → karşılandı. İlk kurulum sırası `kc-portal`, `kc-smtp`, `litellm-settings`, `models-sync` oldu; `production-cutover.sh:57` ile aynı sıra. İletide `Tüketici:` satırı var.
3. `infra/host/update.sh:9` → karşılandı. Dosya başı yorumuna "LiteLLM ayarı (litellm-settings: elle anahtar değeri kapalı)" eklendi.

TESLİM NOTLARI: yok.

ÖNERİLER (karar etkilemez):
- Sunucu doğrulamasında (plan › Sunucu) sunucudaki LiteLLM imaj özeti yereldekiyle karşılaştırılmalı (`sha256:8a372e5c…`). Security kaydında bu doğrulanamayan risk olarak duruyor.
- Security'nin update.sh DÜŞÜK bulgusu yönetici kararıyla değiştirilmeden kaldı. Bilinen davranış olarak TL raporunda ve docs/16 güncelleme yönergesinde ("hata olursa düzelt, update.sh'i yeniden koş") görünür olmalı.
