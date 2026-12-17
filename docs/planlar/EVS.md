# EVS — `make eval-setup` anahtarı yine üretsin: yönetim çağrısı geçitten, boş anahtar açık hata

**Durum: sürüm 1 (2026-12-17), TL onayı bekliyor.**

## Sayfa 1 — TL için

- **TL isteği:** `make eval-setup` kurumda ölçüm anahtarı üretemiyor ("gateway_unavailable"). Düzelt, aynı hatayı
  yakalayan test ekle, yereldeki yarım kurulumu temizle.
- **Amaç:** kurulum, portal-api kapsayıcısında zaten bulunan geçit belirteciyle anahtar üretir. Belirteç eksikse
  komut yanıltıcı "geçide ulaşılamadı" yerine eksik ayarın adını söyler ve hiçbir şey kurmadan durur.
- **Kabul:**
  1. Yerelde `make eval-setup s=<kurum> t=<şablon>` koleksiyon, yayınlanmış asistan ve anahtar üretir. Anahtar
     bugünkü gibi bir kez basılır.
  2. Belirteç tanımsızsa komut `LITELLM_ADMIN_TOKEN tanımlı değil` hatasıyla, koleksiyon ya da asistan açmadan durur.
  3. Ana anahtar portal-api'ye geri verilmez. `eval-mode` ve ops-api komutları bugünkü gibi çalışır.
  4. Yerelde anahtarsız kalmış `eval-general-document` asistanı ve koleksiyonu silinmiş olur.
- **Riskli alanlar:** güvenlik ve yetki: kurulumun yönetim çağrısı ana anahtar yerine kural denetimli geçitten
  gider. Yetki daralır, yeni sır yok. Kiracı, veri, dış API ve kalite: yok.
- **Kapsam dışı:** komutun ops-api'ye taşınması (aşağıda reddedildi). ops-api'nin ana anahtar çifti
  (`OpsSettings.litellm_admin`). Genel bağdaştırıcıda boş anahtar denetimi. Sunucu.
- **Sorular:**
  - **K1 — Düzeltme yeri.** Öneri: kurulum bağlaması geçit adresini ve belirtecini açıkça alır (tek satır, guard-service
    bağlamasıyla aynı desen). Alternatif: `eval-setup` ve `eval-mode` komutları portal-api'nin kendi komut aracına
    taşınır. Mimari olarak daha düz olur. Ancak Makefile, iki ölçüm betiği ve testler de değişir; bugünkü hata için
    büyük bir iş.
  - **K2 — Boş anahtar hatası nerede?** Öneri: kurulum bağlamasında, var olan `hisar_core.config.required` ile
    ("anahtar yok", hiçbir şey kurmadan). Alternatif: `LiteLLMAdmin` kurucusu boş anahtarı reddeder. Bu durumda sekiz
    tüketicide davranış değişir: portal isteği 502 yerine 500 döner.
- **Adım → sahip:** 1 platform-engineer (kod + test) · 2 yönetici (yerel temizlik, kurulum doğrulaması TL'de).
- **Risk:** düşük. Değişiklik tek bağlama dosyasında. Kurulumda kullanılan geçit uçlarını portal'ın Anahtarlar
  ekranı zaten aynı geçitten çağırıyor.

## Teknik ek

### Bugün (ölçüldü, HEAD 97becb13)

- `infra/Makefile` `eval-setup` (satır 199–201): `$(COMPOSE) exec -T portal-api python -m apps.ops_api.cli eval-setup …`;
  `evals/assistants/run_eval.py` `eval-mode`'u da portal-api'de koşar.
- `backend/apps/ops_api/wiring/eval_setup.py::_opened`: `s = get_ops_settings()`;
  `LiteLLMAdmin(http, **s.litellm_admin_kwargs(), models=…)   # geçitten (F1.8)`. Yorum doğru değil.
  `OpsSettings.litellm_admin()` (`apps/ops_api/config.py:19-20`) `PortalSettings.litellm_admin()`'i
  (`apps/shared/config.py:33`) ezer ve `(litellm_base_url, litellm_master_key or "")` döner. Kalıtılan
  `litellm_admin_kwargs()` bu yüzden ana anahtar çiftini verir.
- `infra/openbao/services.toml`: portal-api'de `LITELLM_ADMIN_TOKEN` var, `LITELLM_MASTER_KEY` yok (satır 78, F1.8).
  ops-api'de `LITELLM_MASTER_KEY` var (satır 97). Sonuç olarak başlık `Authorization: Bearer ` olur.
- Hatanın yolu (brifte `gateway_errors.send` deniyor, ölçüm farklı): istek `LiteLLMAdmin._request` üzerinden gider.
  Burada `httpx.HTTPError` → `AppError.shared(Shared.GATEWAY_UNAVAILABLE)` olur
  (`modules/platform/adapters/litellm_admin.py:114-118`). Bu yolda `hisar_core.gateway_errors.send` kullanılmaz;
  dokunulmaz. Deneme (oturumun geçici dizininde, httpx 0.28.1 / h11 0.16.0, dinleyen yerel soket): `Bearer ` başlığı →
  `LocalProtocolError: Illegal header value b'Bearer '`. Bu bir `httpx.HTTPError` ve istek ağa çıkmadan atılıyor.
- Hata sırası: `EvalSetupService.setup` önce koleksiyon, doküman ve asistan kurar, anahtarı en sonda ister. Yarım
  kurulum bu yüzden oluşur.
- Kırık başlangıcı: BK adım 5/6 (88eb4b45, d0022057, 2026-11-25). Bağlama `OpsSettings`'e geçti, komut portal-api'de
  koşmaya devam etti.
- `eval_mode_service`, `litellm_base_url` ile `LiteLLMApiKeys`'i ölçüm anahtarının kendisiyle doğrudan geçide
  gönderir (ADR-009). Bu doğru, dokunulmaz. `_opened`'ı paylaştığı için ikinci düzeltmeden etkilenir (etki haritası).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Geçit çiftini seçmek | (a) `OpsSettings`'e geçit çiftini veren yeni yöntem; (b) bağlamada `PortalSettings.litellm_admin_kwargs(s)` gibi taban sınıf çağrısı; (c) `apps.portal_api.config.get_portal_settings` içe aktarımı; (d) alanları açıkça vermek: `base_url=s.litellm_admin_url`, `master_key=required(s.litellm_admin_token, …)` | (d) seçildi. guard-service bağlaması (`apps/guard_service/dependencies.py:117`) ve ops bağlaması (`apps/ops_api/dependencies.py:121`) aynı deseni kullanıyor. Yeni yöntem gerekmez (a), ezilmiş yöntemin çevresinden dolaşılmaz (b). (c) süreçler arası içe aktarma (`arch_rules.cross_service_imports`, ANAYASA §2 süreç sınırı) olduğu için yasak. |
| Boş anahtar açık hatası | `hisar_core.config.required` (var); `LiteLLMAdmin` kurucusunda denetim; `gateway_errors.send` | `required` seçildi: kendi yardımcımız, ikinci kullanıcısı zaten var. Kurucu seçeneği en az 8 tüketiciyi etkiler. `send` bu yolda yok. |
| Komutu koşacak süreç | ops-api'de koşturma | Reddedildi: ops-api `objects` ağında değil ve doküman nesne deposu kullanıcısı (`portal-docs`) ops-api'de yok. Taşımak bu iki şeyi ops-api'ye eklemek demek (yetki genişler). |

### Modül ve sözleşme

Değişen yalnızca süreç bağlaması: `apps/ops_api/wiring/eval_setup.py`. Modül sözleşmesi, şema, göç, kısıt ve uç
değişmez. Modül belgesindeki yanlış "ops kapsayıcısında" ifadesi "portal-api kapsayıcısında" olarak düzeltilir.

### Etki haritası (§10, ADR-102 madde 4)

Davranış değişikliği `_opened`'da: geçit çifti seçiliyor, belirteç yoksa erken hata veriliyor.

| Tüketici | Etki | Adım |
|---|---|---|
| `eval_setup_service`, `eval_mode_service` (aynı dosya) | Belirteç artık zorunlu. portal-api'de var, `eval-mode` bozulmaz. | 1 |
| `apps/ops_api/cli.py` `_eval_setup`, `_eval_mode` | Değişmez. `RuntimeError` yakalanmaz, iz yığını ayar adıyla çıkar (`ops_api/dependencies.py` ile aynı). | 1 (keşif dışı) |
| `tests/portal_api/api/test_ops_cli_eval_mode.py` | `_opened` sahte; satır 72 `get_ops_settings().litellm_base_url` aynı kalır. Etkilenmez, hedefli koşuya girer. | 1 |
| `tests/portal_api/api/test_eval_setup.py` | Servisi doğrudan kurar, bağlamayı kullanmaz. Etkilenmez, hedefli koşuya girer. | 1 |
| `infra/Makefile`, `evals/assistants/run_eval.py`, `evals/voice_outcome/run_outcome.py`, docs/04:86, docs/07:616, docs/18:414 | Komut ve metin aynı kalır. Değişiklik yok, devops adımı yok. | — |
| `OpsSettings.litellm_admin` ve öteki tüketicileri (`ops_api/dependencies.py`, `ops_api/wiring/tenants.py`, `shared/wiring/jobs.py`) | Dokunulmaz. | — |

### Adımlar

1. **platform-engineer.** `apps/ops_api/wiring/eval_setup.py`: `_opened` içindeki `LiteLLMAdmin` çağrısına
   `s.litellm_admin_url` ve `required(s.litellm_admin_token, "LITELLM_ADMIN_TOKEN")` verilir. Denetim, herhangi bir
   kaynak ve servis kurulmadan önce yapılır. Modül belgesi düzeltilir. Test (§9 birim, bağlama): yeni dosya
   `backend/tests/portal_api/api/test_eval_setup_wiring.py`, iki durum:
   - (a) Ortamda geçit adresi ve belirteci var, ana anahtar yok. `LiteLLMAdmin` geçit adresini ve belirteci alır. Ana
     anahtar adresi `litellm_base_url` seçilmez.
   - (b) Belirteç boş. `RuntimeError` mesajında `LITELLM_ADMIN_TOKEN` geçer. Kurulum servisi kurulmaz.

   Ayar testte açıkça verilir, `.env`'e yaslanılmaz. Ağır kaynaklar (DBOS, Redis, S3) yerine sahte kullanılır
   (`test_ops_cli_eval_mode.py` deseni). Hedefli koşu:
   `uv run pytest -q tests/portal_api/api/test_eval_setup_wiring.py tests/portal_api/api/test_eval_setup.py
   tests/portal_api/api/test_ops_cli_eval_mode.py tests/test_architecture.py`, ayrıca iki ruff. Bağlama değiştiği için
   tam takım teslim kapısından önce bir kez koşar.
2. **Yönetici (operasyon, kod değil).** Önce `cd infra && make up-app` ile portal-api güncel kodla kurulur. Ardından
   `make eval-setup s=deneme-1884ab t=general-document rm=1` koşar; çıktıda silinen kayıt sayısı görünür. Kabul 1 için
   kurulumu TL kendi terminalinde yeniden koşar, çünkü anahtar basılır ve ajan çıktısına düşmemeli. Anahtarı
   `infra/.env`'e TL yazar.

### Doğrulama

Adım 1 hedefli testleri ve ruff çıkış kodu 0. (a) ve (b) testleri bugünkü kodda kırmızı olmalı: (a) ana anahtar
çiftini görür, (b) hata vermez. Kırmızı örnek, düzeltmeden önce geçici olarak koşturulup rapora yazılır. Teslimden
önce tam takım. Ardından adım 2 ve TL'nin yerel kurulumu.

### İzleme

| İstek | Madde |
|---|---|
| Yönetim çifti geçitten, temiz yolla; sınır kuralı kontrolü | K1, hazır çözüm satır 1 (süreçler arası içe aktarma yasak) |
| Boş anahtar açık hata, en az kod, etki haritası | K2, hazır çözüm satır 2, etki haritası |
| ops-api seçeneği reddedildi | Hazır çözüm satır 3 |
| `eval_mode_service` doğru, dokunma | Bugün, etki haritası satır 1 |
| Yakalayan test | Adım 1 (a), (b); doğrulamada kırmızı örnek |
| Yerel temizlik | Adım 2, kabul 4 |
