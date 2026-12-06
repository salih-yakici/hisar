# MY — hat sonu kod incelemesi (reviewer)

**Tarih:** 2026-12-06 · **Aralık:** 1140dd2e..201e0fd4 · **Sonuç:** GEÇER (3 ORTA, 4 DÜŞÜK).

Yönetici kararları: ORTA 1 (takvim günü biçimi) → frontend-engineer; ORTA 2 (smoke / fetch sessiz 0) → devops; ORTA 3 → kayıtlar yazıldı (2026-12-06-tl-karar-my-metinler.md, B; 2026-12-06-yonetici-karar-my-uygulama.md, A). DÜŞÜK: KIND kinds.ts'e taşınır (frontend); emekli metni portalda görünmeyen ayrıntıya yönlendirmez (B, aynı TL kayıt dosyası); test içi import düzeltilir; replacement / retired_on yanlış blokta reddi plan kapsamı dışı, ileride.

## İnceleme metni (aynen)

Sonuç: GEÇER. KRİTİK ya da YÜKSEK bulgu yok; üç ORTA ve birkaç DÜŞÜK bulgu var.

Kapsam: dal claude/my, aralık `1140dd2e..201e0fd4`, yedi kod commit'i (3b86f900, ba6727bc, d4a8719c, 207a920d, d6ca52c0, cf01c9ce, 201e0fd4). Plan docs/planlar/MY.md @ 9172e8a1, kayıt docs/denetim/2026-12-06-my-tasarim-2.md. Commit'lerin dosyaları sahiplik matrisiyle uyumlu; kök testlere devops yazdı, bunu plan açıkça izin veriyor. Yeni bağımlılık yok; pyproject.toml ve package.json değişmedi.

**Teslim notları (dosyada kendim doğruladım):**
- TN1: docs/16:122 güncellendi.
- TN3: `_total_share` silindi. `Vllm.validate`, `gpu_compose` başlığı ve `OpsModelsOut.share_total` yalnızca `gpu_share_total` kullanıyor.
- TN4: router tek satır, `OpsModelsOut.of(catalog)`.
- TN5: ops testi vllm kataloğuyla koşuyor; toplam 0,92 ve beklemedeki 0,56 sayılmıyor.
- TN6: docs/16:91 güncellendi.
- TN7: `get_features` değişmedi; kırmızı örnek `test_models.py`'de (guard standby).

**Odak maddeleri (doğrulandı):**
- **Katalog doğrulaması:**
  - `state` yazılmazsa `active`; bilinmeyen değer hata.
  - Rol, takma ad ve yedek yalnızca açık modeli gösterebiliyor. Takma ad çakışması beklemedeki ve emekli adları da kapsıyor (`every`).
  - Yerine geçen model açık, aynı türde ve kendisinden farklı olmalı.
  - Emekli modelde `retired_on` tarih olmalı (datetime değil).
  - Port ve image kuralı açık + beklemedekine, pay hesabı yalnızca açık modellere uygulanıyor.
- **Sohbet ucu:**
  - Karar `_passthrough`'un ilk satırında, geçitten ve `open_stream`'den önce veriliyor. stream=True testinde 410 dönmesi bunu kanıtlıyor.
  - Gömme anahtarı denetimi bundan önce, docs/03'teki gibi.
  - `customer = false` ve bilinmeyen ad bugünkü yoldan gidiyor; iç modelin varlığı ya da yerine geçen adı sızmıyor.
  - 410 gövdesi `{code, message, details, request_id}`; 503 gövdesinde `details` boş.
- **Kabuk betikleri:**
  - fetch-models komut ikamesi artık değişkene atanıyor, errexit çalışıyor; boş liste de hata veriyor.
  - docker-firewall `|| die` ile korunuyor; bilinmeyen durum testi var.
  - preflight cwd'si infra; borudan okuyor.
  - update.sh'te `gpu-targets` `models-sync` ile aynı koşulda.
  - `affected.py` NOT_IGNORED yalnızca tam yolla eşleşiyor (`.pyc` yok sayılıyor, testi var).
  - `gpu-up` `--remove-orphans` alıyor, `gpu-models-up` almıyor.
- **Yetki:** `/ops/models` `platform_operator` istiyor. catalog-editor 403 alıyor ve gezinmede bağlantıyı görmüyor (`routes/ops.tsx:35`).
- **Testlerin koruma gücü:** pay hesabına beklemedeki modeli katmak, emekli satırda payı göstermek, rol durum denetimini kaldırmak ve akıştan sonra karar vermek gibi mutasyonları mevcut testler düşürür (kodu okuyarak çıkardım; mutasyonları kendim koşmadım).

---

[ORTA] Emeklilik tarihi UTC gece yarısına çevriliyor; UTC'nin batısındaki tarayıcıda bir gün önce görünüyor
Dosya: frontend/src/features/ops/components/models-panel.tsx:107 (`formatDate(m.retired_on)`), frontend/src/lib/format.ts:32-33
Sorun: `retired_on` yalnızca tarih (`"2027-01-15"`, OpenAPI `format: date`). `formatDate` bunu `new Date(v)` ile UTC 00:00 olarak okuyup tarayıcının saat diliminde biçimliyor. Ölçtüm: `TZ=America/New_York` iken "14 Oca 2027", `TZ=Europe/Istanbul` iken "15 Oca 2027" çıkıyor. Takvim günü saat diliminden bağımsız olmalı (proje kararı: saat dilimi kurumdan, kodda varsayım yok). Test yalnızca `toHaveTextContent("2026")` diye bakıyor, kaymayı yakalamıyor (models-panel.test.tsx:99). Aynı desen `features/analytics/components/chart-tooltip.tsx:17`'de de var; o kapsam dışında, bilgi olarak.
Çözüm: `lib/format.ts`'e takvim günü biçimi eklenmeli, ör. `formatCalendarDate = (v) => v ? dateFormat({dateStyle: "medium"}).format(new Date(\`${v}T00:00:00\`)) : "—"` (`lib/dates.ts::daysBetween` aynı yerel gece yarısı desenini kullanıyor) ya da `timeZone: "UTC"` seçeneği. Panel bunu kullanmalı. Test tam tarihi beklemeli ("15 Oca 2027" ya da "1 Ara 2026").

[ORTA] `m=` ile verilen model süzgeçte yoksa duman testi ve indirme sessizce hiçbir şey yapmadan 0 dönüyor
Dosya: infra/gpu/smoke.py:202-205, infra/gpu/fetch-models.sh:41
Sorun: `MODELS = served(RAW)` ve `on_disk` süzgecinden sonra `make gpu-smoke m=<anahtar>` beklemedeki ya da emekli bir anahtar için hiçbir test koşmuyor; "Özet: 0 başarılı, 0 hatalı" yazıp 0 ile çıkıyor. `gpu-fetch m=<emekli|yazım hatası>` de bir şey indirmeden 0 dönüyor. docs/15 › Yaşam döngüsü › Aç akışında `gpu-smoke m=<anahtar>` kapı adımı. GPU'daki `models.toml` güncellenmemişse (git pull ya da paket unutulmuşsa) kapı yeşil geçer (§4.2.6 sessiz hata). Yazım hatasında bu davranış önceden de vardı; ama artık geçerli bir anahtar da sessizce atlanabiliyor.
Çözüm: smoke `main`'de `missing = [k for k in selected if k not in MODELS]` boş değilse adı ve "açık değil (state)" bilgisini yazıp 1 dönmeli. fetch-models'ta `SELECTED`'daki her anahtar `ROWS`'ta yoksa `HATA:` ile çıkmalı. Sahibi devops.

[ORTA] Uygulama kararlarının kaydı ve bağlı dosya satırları kurala uymuyor
Dosya: commit 201e0fd4 ve ba6727bc iletileri, cf01c9ce iletisi
Sorun:
- 201e0fd4 adım 3'te yazılan `model_disabled` metnini değiştiriyor (`errors-agent-api.ts`, `locales/en/errors.json`; "Bir süre sonra yeniden dene" → "Başka bir model seç ya da yöneticine sor"). Rozet metni "Etkin" de aynı satırda. İkisi de `Yönetici kararı:` satırına kayıt yolu olmadan yazılmış. team-workflow'a göre kullanıcıya görünen metin (B) türüdür ve `docs/denetim/<tarih>-tl-karar-my-<konu>.md` kaydı ister. `Yönetici kararı:` satırı ise `docs/denetim/<kayıt>.md` yolu taşımalıdır. Değişikliğin kendisi doğru (ADR-095: 503 `_disabled` "yeniden dene" demez); eksik olan yalnızca kayıt.
- ba6727bc'deki "Yönetici kararı (A): …" satırında da kayıt yolu yok.
- cf01c9ce'deki `Bağlı dosya:` satırlarında zorunlu "(sahip: <rol>, danışıldı)" kısmı yok.
- 201e0fd4'te `routeTree.gen.ts` kapalı listede değil; frontend-engineer'ın kendi dosyası, `Bağlı dosya:` etiketi gereksiz.
`tl_approval.py` bunları denetlemiyor; teslim kapısı denetler.
Çözüm: yönetici `docs/denetim/2026-12-06-tl-karar-my-model-disabled-metni.md`'yi (B) olarak ve `…-yonetici-karar-my-gpu-metin-testleri.md`'yi (A) olarak yazmalı, iş sonu tablosuna eklemeli. Bağlı dosya satırları iş sonu raporunda doğru biçimde anılmalı. Geçmiş commit'leri yeniden yazmak gerekmiyor.

[DÜŞÜK] `KIND` haritası bileşen dosyasından dışa aktarılıyor
Dosya: frontend/src/features/ops/components/prices-panel.tsx:34, models-panel.tsx:16
Sorun: İkinci kopya olmasın diye dışa aktarılmış, bu doğru. Ama bir bileşen dosyası başka bir bileşenin sabit kaynağı olmuş.
Çözüm: `features/ops/kinds.ts`'e taşınabilir (davranışsız). Yazana bırakılır.

[DÜŞÜK] Emekli kod metni portal kullanıcısının göremediği bir alana yönlendiriyor
Dosya: frontend/src/lib/errors-agent-api.ts:43
Sorun: "Hata ayrıntısındaki yerine geçen modelin adını istekte kullan." `messageForCode` ayrıntıyı göstermiyor, portal kullanıcısı adı göremez. Pratikte etkisi az: portal model listesi yalnızca açık modelleri sunuyor.
Çözüm: metin (B) türünde; gerekirse TL'ye tek soru olarak gider.

[DÜŞÜK] Açık ya da beklemedeki blokta `replacement` / `retired_on` sessizce yok sayılıyor
Dosya: backend/modules/inference/domain/catalog.py:106-120 (`_model`)
Sorun: Yanlış yere yazılan alan hata vermiyor. Bugün planın kuralı da değil.
Çözüm: istenirse "yalnızca emekli modelde" reddi eklenebilir; bu bir plan konusu.

[DÜŞÜK] Test içinde fonksiyon içi import
Dosya: backend/tests/modules/platform/test_usage_domain.py:58-64
Çözüm: importlar modül başına alınmalı.

Denetmene:
- Plan adım 7'de `models-panel.tsx (TanStack Table)` yazıyor; uygulama shadcn `Table` kullanıyor ve sıralama yok. §4.1'in TanStack kuralı yalnızca sıralanan tablo için, yani ihlal değil. Ama plan metniyle uygulama arasında davranışsız bir fark var ve (A) notu yok.
- `OpsModelsOut.of(view: object)` taban imzasını korumak için çalışma anında `isinstance` + `TypeError` kullanıyor; tip denetimi yerine çalışma anı denetimi. TN4'ün istediği çağrı biçimi (`.of(catalog)`) korunuyor. Desen tercihi denetmenin kapısı.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/modules/inference tests/contracts/inference tests/modules/platform/test_usage_domain.py tests/modules/harness/test_chat_service.py tests/agent_service/api/test_chat_api.py tests/portal_api/api/test_ops_api.py tests/test_gpu_model_states.py tests/test_gpu_targets.py tests/test_docker_firewall.py tests/test_update_plan.py tests/test_error_codes.py tests/test_openapi_contract.py tests/test_architecture.py tests/test_modules.py tests/core/test_hisar_guard.py tests/test_embedding_dimensions.py` → çıkış 0, 443 passed, 10 skipped, 11 deselected. Atlananlar önceden var olan `test_architecture.py:189/198` "ports.py yok / config.py yok".
- `uv run --frozen pytest -q tests/test_type_checking.py tests/test_code_standard.py` → çıkış 0, 36 passed (pyright tabanı dahil).
- `uv run --frozen ruff check .` → 0; `ruff check --config pyproject.toml ../evals ../infra` → 0.
- `bash -n infra/host/preflight.sh infra/host/update.sh infra/gpu/fetch-models.sh` → 0.
- `cd frontend && npx vitest run src/features/ops src/lib/errors.test.ts src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts src/enum-maps.test.ts` → çıkış 0, 11 dosya, 111 test geçti.
- `npx tsc -b --noEmit` → 0; değişen dosyalarda `eslint` → 0 ve `prettier --check` → 0.
- Tarih kayması ölçümü (`TZ=America/New_York` / `Europe/Istanbul` ile `Intl` biçimi) → 14 / 15 Oca 2027.
- Tam takım, E2E ve `docker compose config` koşulmadı (tam koşu teslim kapısında; E2E TL istemedi).

Doğrulanamayan risk:
- docs/03, iç modelin (`customer = false`) kapalı ya da emekli adı için gerçek LiteLLM'in `chat_model_not_allowed` 403 döndüreceğini söylüyor. Testteki `FakeLiteLLM` 400 `gateway_rejected` dönüyor. Gerçek geçidin kayıtsız ada takım izni denetiminde 401 verdiği planın §6 notuna dayanıyor; canlı yığında ölçülmedi.
- Prometheus `file_sd`'nin hedef dosyası değişikliğini ne zaman yakaladığı ve kapatmada iki adım arasındaki bekleme sunucuda ölçülmedi (denetmen notuyla aynı).
- Sunucudaki ilk `make gpu-up --remove-orphans` Q4'ten kalan konteyneri kaldırabilir; öncesi ve sonrası listesi TL'ye gösterilmeli (plan Riskler).
- Makefile `GPU_PORTS = $(shell …)`: `model_states.py` hata verirse değişken boş kalıyor ve `gpu-tunnel` yönlendirmesiz `ssh -N` açıyor. Bu `$(shell)` deseni önceden de vardı; yeni durum değeri bu yolu bir kez daha açıyor.
- preflight, yeni sürümün `models.toml`'unu kurulu sürümün `model_states.py`'siyle okuyor (denetmen önerisi; rapor betiği olduğu için risk düşük).

İlgili yollar (worktree kökü /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-my):
- frontend/src/features/ops/components/models-panel.tsx
- frontend/src/features/ops/components/models-panel.test.tsx
- frontend/src/lib/format.ts
- infra/gpu/smoke.py
- infra/gpu/fetch-models.sh
- frontend/src/lib/errors-agent-api.ts
- backend/modules/inference/domain/catalog.py
- backend/apps/ops_api/api/schemas.py
