# Plan: KA — Kalan açık işler (TL onayıyla uygulanıyor)

Dört bağımsız iş; her biri ayrı onaylanabilir. Önerilen sıra: **UY → A (skill) → B (prova)**; C sunucuda bir komutla doğrulanır, D
takvimle (2026-11-10).

## A. Asistan skill sınırı (kod, küçük)
**Durum:** `MAX_SKILLS = 6` kodda (`studio/contract/definition.py`), ön yüzde de sabit (`assistants/schemas.ts`). AM §3.3
sınırı yükseltmeyi öngörüyordu; AM3'te yapılmadı. Katalogda 19 skill var.

1. `limits.toml` `skills_per_assistant` (`tools_per_assistant` deseni; `docs/11`, panel). Sabit kalkar, sınır `validated`'a
   parametreyle gelir, ön yüzde yalnızca tavan, kurumun sınırı sunucuda (`mcp_per_assistant` deseni; API'den okumak gerekmedi). Önerilen varsayılan 20. Yeni anahtar: bütün uygulama servisleri yeniden
   kurulur. Düşürmek var olan asistanı bozmaz, yalnızca kayıtta denetlenir.
2. Ölçüm (TL, sunucu): `make eval-skills`: 20 ve 6 skill'li asistan; doğru skill seçimi ve koşu jetonu.
3. **Anlamsal skill seçimi yapılmaz**, ölçüm yanlış seçim gösterirse ayrı plan (gömme ve tablo ister).

**Sonuç (2026-11-01):** `make eval-skills`: 20 skill 27/27, 6 skill 12/12 doğru; koşu başına 3.078 ve 1.381 jeton. Anlamsal seçim
gerekmedi, 20 kaldı. Kısa sentetik açıklamalarla ölçüldü; uzun açıklamalı skill jetonu artırır.
**Ölçüm hatası (2026-11-01):** üstteki jetonlar `system.md`'siz. Kurallarla: 20 skill 27/27, 6 skill 12/12; koşu başına 4.353 ve 2.767 jeton.

Doğrulama: studio testleri, tam takım, ruff, `tsc -b`, eslint, prettier, tarayıcıda sihirbaz.

## B. SV provası (TL ile, sunucuda; ürün kodu yok)
**Durum:** SV plan adımları 1, 2 ve belge taslağı (`docs/demo/sov-bt.md`) hazır; prova yapılmadı. UY'den sonra yapılır: demoda
üretilen belgelerde uydurma görünmesin.

1. **TL hazırlar:** etkinlik tarihi ve biçimi, demo Jira hesabı (kişisel değil), Entra demo tenant'ı ya da SSO'yu sihirbazdan
   göstermek, sunucuda kod çalıştırma durumu (`SANDBOX_ENABLED`; gVisor kapalıysa ana gösterim çalışmaz).
2. Demo kurumu portal akışıyla, alan adı izin listesi; her kaynağın tarayıcıyla açılışı tek tek, açılmayana B yolu.
3. Ana gösterim ve güven kısmı üç kez baştan sona; süre, sonuç sayılarının tutarlılığı, uydurma var mı.
4. Takılanlar düzeltilir (talimat ve skill), `sov-bt.md` kesinleşir; "bozulursa" yedekleri (hazır görev geçmişi, PDF) çekilir.

## C. Üretim sertifikası (kod yok)
**Durum:** TL'ye göre Traefik yeniden başlayınca düzeldi. Dışarıdan (2026-11-01) dört ad geçerli; görünen WAF'ın sertifikası:
`*.bulutpark.cloud`, SSL2BUY, bitiş **2026-12-25** (yenileme ağ ekibinde, süre 8 hafta). WAF ile sunucu arasını yalnızca sunucuda
`openssl s_client` gösterir; TL koşar. Traefik hâlâ kendi varsayılan sertifikasını sunuyorsa ACME işi açık kalır: 80 portu ağ
ekibine sorulur (`docs/16`).

## D. GB ikinci aşama ve yeniden tarama (takvimli)
**Durum:** yüklü sürümler değişmedi (2026-11-01). En az iki haftalık olma tarihleri: undici 7.30.1 (geçti), fast-uri 3.1.9
(11-02), certifi 2026.10.19 (11-03), body-parser 2.4.0 (11-05), qs 6.16.2 (11-10).

1. Hepsi 2026-11-10'da tek commit (`GB.md` adım 4); bir paket için önce gerekirse ayrı.
2. Yeniden tarama: pip-audit, npm audit, Trivy; o gün çıkan yeni bulgular listelenir; `docs/guvenlik/2026-10-tarama.md`, `docs/09`.
3. Sunucuda `update.sh`.

**Pillow ayrı karar:** 12.3.0'da 37 açık, 5 kritik; 13.0.0 2026-10-30'da iki haftayı doldurdu. TL kararı (2026-10-28) "sonra,
ayrı kararla" olduğundan bu planda yok. Ana sürüm atlaması ve sandbox imajının yeniden kurulumu gerekir.
