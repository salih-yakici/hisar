# DZ3 — Düzenli denetim düzeltmeleri, 3. dalga: güvenlik ve sağlamlık

**Durum: TL onaylı (2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."), denetmen tasarım kapısı bekliyor.** Kaynak: `docs/denetim/2026-11-22-duzenli-{backend,onyuz,yigin-altyapi}.md`.
TL (2026-11-22): "Tüm hepsini düzelt". DZ2'nin koruma testleri yerindeyken yapılır.

## A. Backend (adım 1–5)

1. **Sözleşme testleri (backend 3).** `tests/contracts/<modül>/` — her sözleşme sahtesi ve Postgres uygulaması aynı
   testle (`params=["sahte", "postgres"]`, emsal `test_sandbox_domains.py`); marketplace dahil. Portal API'nin 70
   sahte sınıfı (`tests/portal_api/fakes.py`, 2770 satır) doğrulanmış sözleşme sahteleriyle değiştirilir,
   dosya sözleşme başına bölünür.
2. **Kira yaşam sinyali (backend 9).** `harness/adapters/redis_gate.py`: kira üyesi giriş kimliğiyle silinir; tutan
   süreç kirasını yaşam sinyaliyle tazeler, süre kısa; üst süre kısıtlardan hesaplanır; bırakma `shield`'lı.
   Çöken koşunun kilidi süresi dolunca kendiliğinden düşer (test: tutan süreç öldürülür → kira biter).
3. **Bağlantı yaratımı saga / idempotency (backend 10).** `connections/services/{mcp,api_connections}_service.py`:
   dış kaynak yaratan açma DBOS iş akışı (durum alanı + idempotent adımlar + zaman aşımı + kayıt); yarım kalan
   bağlantı temizlenir. Uçlar `Idempotency-Key` kabul eder (§5).
4. **İstek durumu nesnede değil (backend 11).** `harness/services/harness.py:195-243` tur sayısı, yedek model
   kararı ve açılan araçlar LangGraph `state_schema` alanlarına taşınır (§6.1 Ç3).
5. **Saat dilimi yapılandırmadan (backend 4).** Kurum ayarı, varsayılanı kurulum ayarından (TL kararı); platform
   sözleşmesinden okunur, SQL'e parametre. 8 sabit nokta kalkar. **Sessiz yakalama (backend 13):** soket
   kapatmada `OSError`'a daraltma, `test_logging` `suppress(Exception)`'ı da kapsar. **Kasasız üretim:**
   `HISAR_ENV=prod` iken kasa yoksa açılışta durulur, `LocalCrypto`'ya düşülmez (§7.16).

## B. Ön yüz (adım 6–7)

6. **Çıkışta taslak temizliği.** `lib/session-state.ts` anahtarları kullanıcı kimliğiyle; `use-logout` tüm
   oturum taslaklarını siler (sohbet taslağı, sihirbaz formu). Test: çıkış → başka kullanıcı girişinde taslak yok.
   **CSV formül etkisizleştirme:** tek `lib/csv.ts` (BOM, `;`, tırnak, `= + - @` önekinin etkisizleştirilmesi), dört
   kopya kalkar. **Onaylayıcı seçici:** hata varken kaydetme engellenir; hata durumu boş durum gibi görünmez
   (`ErrorState`). Koşu deposu (`use-chat-run.ts` modül globali) sağlayıcı / `QueryClient` sahipliğine alınır.
7. **Güvenliğe duyarlı arayüz testleri (ön yüz 4).** Kural düzenleyici (koşul, etki, kanal), onay paneli
   kararları, webhook olay seçimi, sandbox alan listesi için Testing Library davranış testleri; saf kural
   fonksiyonları ayrıca.

## C. Yığın / altyapı (adım 8–9)

8. **Sırlar kasaya (yığın 8).** voice-agent ve watermark belirteçleri `.env` yerine kasadan (diğer servislerle
   aynı yol); `env-sync` ve compose ortamı temizlenir. **Sabit sürüm (yığın 6, 7):** voxcpm Python
   bağımlılıkları kilit + özetle (`uv` kilidi), dcgm-exporter özetli; mcp-demo Python imajı Dockerfile'larla aynı
   özet. `pyproject.toml`'a doğrudan import edilen geçişli
   paketler açık bağımlılık (`mcp`, `langchain-core`, `psycopg-pool`, `botocore`, `kubernetes-asyncio`; sürüm
   kilitteki aynı, yeni paket yok).
9. **CI güvenlik taraması (yığın 13, TL kararı verildi).** `pip-audit` (PyPA) ve `npm audit --omit=dev` (npm'in
   kendisi) CI'da yüksek önemde kırmızı; Trivy imaj taraması gecelik iş; Semgrep şimdilik yok.

## D. Kayıt notu

2026-10-25 tarihli 7 TA commit'inin biçim dışı onay satırı (yığın 14) geçmiş yeniden yazılmadan düzeltilemez
(force-push yok); `docs/denetim/`'e not olarak düşülür, `tl_approval.py` bugün biçimi zaten denetliyor.

## E. Kararlar

| Karar | Önerim |
|---|---|
| Saat dilimi kaynağı | **karar verildi:** kurum ayarı, varsayılanı kurulum ayarı (TL, 2026-11-22) |
| CI güvenlik taraması | **karar verildi:** pip-audit + npm audit CI'da, Trivy gecelik; Semgrep yok (TL, 2026-11-22) |

## F. Doğrulama

Adım başı commit; ruff, pytest (pipefail), ön yüz dörtlüsü; kira için süreç öldürme testi, saga için yarıda
kesilen açma testi (gerçek Postgres + DBOS). Sırlar adımı yerelde `make up-app` ve servis sağlığı. Teslimde
denetmen teslim kapısı. Sunucu: `update.sh --tam` + kasa yazımı (kök gerekirse init.json akışı).
