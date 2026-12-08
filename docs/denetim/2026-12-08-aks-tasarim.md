PLAN SÜRÜMÜ: `e6d0efe5b32b583d9009ab4656818abb3a7d3ba4` — `docs/planlar/AKS.md` (sürüm 1)
KARAR: UYGUN
ÖZET: Plan iki LiteLLM ayarını geçidin kendi mekanizmasıyla açıyor: `LENGTH_OF_LITELLM_GENERATED_KEY` ortam değişkeni ve `PATCH /update/ui_settings` yönetim ucu. Plandaki yetenek iddialarının hepsi kurulu imajın (`ghcr.io/berriai/litellm:v1.103.4`, `hisar-litellm-1`) kaynağında doğrulandı. Yama, sınır ihlali ve yığın dışı teknoloji yok. Etki haritasında aynı sahibin (devops) yolunda üç belge tüketicisi eksik; bunlar ADR-102 madde 2 (A) türünde olduğu için TESLİM NOTU olarak yazıldı.

BULGULAR (önem sırasıyla):
Yok. Kararı etkileyen ihlal yok. Doğrulananlar:
- TL onayı commit iletisinde var: `TL onayı: 2026-12-08 — "256 bite çıkar (Önerilen)"; "make hedefiyle yaz (Önerilen)"`. Taban `46d8906b`'den sonraki tek commit plan commit'i.
- §6 / §1.1, yetenek iddiaları birincil kaynaktan (konteyner içi kaynak) doğrulandı:
  - `constants.py:1831`: `int(os.getenv("LENGTH_OF_LITELLM_GENERATED_KEY", 16))`.
  - Sabiti yalnızca KMEP:36, 4538 (`/key/generate`) ve 5376 (`/key/regenerate`) kullanıyor.
  - KMEP:485 `_check_custom_key_allowed` 403 dönüyor ve `get_ui_settings_cached()`'den okuyor. Çağıranlar yalnızca KMEP:1474 ve 5361.
  - `disable_custom_api_keys` paketin hiçbir yerinde `general_settings` ya da config'ten okunmuyor. Paket genelinde grep: yalnızca KMEP:491–492 ve `proxy_setting_endpoints.py:301,348`. `_RUNTIME_GENERAL_SETTINGS_FLAGS` (satır 377) listesinde de yok. Plandaki "yalnızca yapılandırmayla mümkün değil" iddiası doğru.
  - `PATCH /update/ui_settings` (satır 1750) şunları yapıyor: `PROXY_ADMIN` istiyor, `store_model_in_db` istiyor (compose'ta `STORE_MODEL_IN_DB: "True"`), mevcut kayıtla birleştirip upsert ediyor (`{**existing, **incoming}`), önbelleği hemen yazıyor ve `create_config_audit_log` kaydı atıyor. `disable_custom_api_keys` alanı `_ENTERPRISE_ONLY_UI_SETTINGS` (yalnızca `enable_projects_ui`) kapsamında değil.
  - Doğrudan SQL seçeneğinin yama sayılıp reddedilmesi doğru.
- §2 / B1–B5: uygulama kodu, tablo ve sözleşme değişmiyor. Portalın yönetim geçidi (`backend/modules/platform/domain/litellm_gate.py:21` `KEY_FIELDS`, satır 124–127) `key` alanını ve `PATCH /update/ui_settings`'i reddediyor. Kod yollarımız `/key/generate`'e `key` göndermiyor (`litellm_admin.py:175,186,225,243`, `litellm_mcp.py:114`). `litellm_admin.py:96` `/key/update` çağırıyor; bu uç `_check_custom_key_allowed` çağırmıyor, yani etkilenmiyor.
- §7.4: ana anahtar konteynerin kendi ortamından okunuyor; `.env` ana makinede okunmuyor. Değişmez korunuyor.
- §8: yeni teknoloji ya da bağımlılık yok.
- §9: compose yapılandırma testi `backend/tests/test_compose_hardening.py:14` desenine uyuyor. Yerel kanıtlarda durum kodu ve uzunluk raporlanıyor. E2E yok.
- Kural kapsamı (madde 10): mimari / kod standardı dosyasına ya da taban listesine dokunulmuyor. `test_compose_hardening.py`'ye test eklemek "Testi kim yazar" kuralına uygun; test-engineer danışılıyor.
- Etki haritası (madde 12), `git grep` ile yeniden ölçüldü:
  - Maskeleme ifadeleri alt sınırlı: `log.py:27`, `config.alloy:45`, `gpu.alloy:31` `sk-[A-Za-z0-9_\-]{8,}`.
  - Anahtar taşıyan alanlarda uzunluk sınırı yok.
  - `startswith("sk-")` denetimleri etkilenmiyor.
  - docs/03 uzunluk vaat etmiyor.
  - Başka sahipli tüketici yok.
- `update.sh` ve `production-cutover.sh` `set -euo pipefail` ile çalışıyor. Komut başarısız olursa güncellemenin durması kasıtlı ve plan bunu yazıyor.

Şartların durumu (önceki kayıt varsa): önceki kayıt yok.

TESLİM NOTLARI (teslimde doğrulanır):
1. `docs/16-uretim-gecisi.md:112` ve `:124`: `update.sh`'in "Her güncellemede atlanmaz" listesinde ve "Sıra:" zincirinde (`kc-sync-realms` → … `guardrails-sync`) yeni `litellm-settings` adımı yok. Plandaki yer `kc-sync-realms`'tan sonra; iki listeye de aynı yerde eklenmeli. Karşılayan adım: adım 2 / devops (belge cümlesi tüketicisi, ADR-102 madde 2 A; iletide `Tüketici:` satırı).
2. `docs/16-uretim-gecisi.md:32`: ilk kurulum sırası (`kc-portal`, `kc-smtp`, `models-sync`) `production-cutover.sh`'e eklenen `litellm-settings` adımını içermiyor. Plandaki yer `models-sync`'ten önce. Karşılayan adım: adım 2 / devops (`Tüketici:` satırı).
3. `infra/host/update.sh:9`: dosya başı yorumundaki "HER güncellemede atlanmaz" listesine yeni adım eklenmeli. Dosya zaten adım 2'nin listesinde. Karşılayan adım: adım 2 / devops.

ÖNERİLER (karar etkilemez):
- `GET /get/ui_settings` değerleri `values` sözlüğü içinde dönüyor (`UISettingsResponse(values=…)`). Komuttaki doğrulama `body["values"]["disable_custom_api_keys"] is True` okumalı; düz anahtar okumak her zaman yanlış negatif verir.
- `get_ui_settings_cached` önbelleği süreç içi ve TTL'i 600 sn. Bugün litellm tek uvicorn işçisiyle çalışıyor; ileride `--num_workers` eklenirse PATCH yalnızca bir işçinin önbelleğini tazeler, öteki işçiler eski değeri 10 dakikaya kadar tutabilir. Bu not geçit yükseltme notuyla birlikte `docs/05`'e yazılabilir.
- `GET /get/ui_settings` kimlik doğrulamasız (bağımlılık yok). `/get/*` Traefik'te dışa açık listede değil (`docs/08-dagitim.md:363`). Bilgi amaçlı.
