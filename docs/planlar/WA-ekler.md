# WA — ekler (harfiyen metin; yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle)

Sürüm 2 (2026-12-16). TL'nin K1–K3 kararları ve 1. tur kararları 1–4 (`docs/denetim/2026-12-16-wa.md` bölüm 2)
işlendi.

## Ek 0 — `docs/ANAYASA.md` §2, harness satırı (tam satır değişir)

Eski:

```markdown
| **harness** (ajan çalışma zamanı) | Çalıştırma, checkpoint, onay, araç yürütme, alt asistan, kurum webhook'u (çalıştırma ve modül olayları — ilki ses, ADR-100), üretilen dosya | `runs` `checkpoints` `checkpoint_blobs` `checkpoint_writes` `checkpoint_migrations` `mcp_pending_actions` `generated_files` `tenant_webhooks` `webhook_deliveries` `agent_tasks` `task_events` `task_auto_writes` `task_level_changes` `task_settings` `store` `store_vectors` `store_migrations` | **Evet** — yayındaki asistan şartnamesi (spec) + port'larla |
```

Yeni:

```markdown
| **harness** (ajan çalışma zamanı) | Çalıştırma, checkpoint, onay, araç yürütme, alt asistan, kurum webhook'u (çalıştırma ve modül olayları — ilki ses, ADR-100), üretilen dosya, web araması sayacı (ADR-107) | `runs` `checkpoints` `checkpoint_blobs` `checkpoint_writes` `checkpoint_migrations` `mcp_pending_actions` `generated_files` `tenant_webhooks` `webhook_deliveries` `agent_tasks` `task_events` `task_auto_writes` `task_level_changes` `task_settings` `store` `store_vectors` `store_migrations` `web_search_usage` | **Evet** — yayındaki asistan şartnamesi (spec) + port'larla |
```

## Ek 1 — `docs/ANAYASA.md` §7 madde 6

Eski:

```markdown
6. **Müşterinin anahtarı aşağıya geçer**; servis kendi anahtarıyla harcama yapmaz (ADR-009). **Tek istisna:** alma
   hattı gömmesi, soru konuları ve araç kataloğu gömmesi platform maliyetidir; sistem anahtarıyla yapılır, harcama
   platform hesabına yazılır. Başka istisna yoktur (geçiş kaydı §15.16).
```

Yeni:

```markdown
6. **Müşterinin anahtarı aşağıya geçer**; servis kendi anahtarıyla harcama yapmaz (ADR-009). **İki istisna:** (a) alma
   hattı gömmesi, soru konuları ve araç kataloğu gömmesi platform maliyetidir; sistem anahtarıyla yapılır, harcama
   platform hesabına yazılır. (b) Web araması (ADR-107) platform maliyetidir; platformun arama anahtarıyla yapılır,
   kurum ve asistan başına `web_search_usage` sayacına atfedilir. Başka istisna yoktur (geçiş kaydı §15.16).
```

## Ek 2 — `docs/ANAYASA.md` §8, "Port arkasında" sınıfına yeni satır ("Dış (frontier) modeller" satırından sonra)

```markdown
| | Web araması | Brave Search API (dış hizmet; platformun tek hesabı, ön ödemeli; anahtar kasada; kurum ayarıyla açılır, varsayılan kapalı; sorgu guard-service iç ucuyla maskelenir; istek yalnızca agent-service ve runs-worker'dan, internal `search-egress` ağı ve `mcp-egress` vekiliyle yalnızca `api.search.brave.com`; sonuç önbelleğe alınmaz) | yürürlükte (WA, ADR-107) | `WebSearch` portu (harness) → başka sağlayıcı (SearXNG vb.) adaptörle |
```

## Ek 3 — `docs/adr/README.md` sonuna

```markdown
## ADR-107 — Asistanın web araması: platform anahtarlı Brave Search (WA, 2026-12-16)

**Bağlam.** Asistanlar internette arayıp sayfa açabilmeli. Tarayıcıyla (ADR-078) arama sayfası açmak kalıcı değil:
Google arama sayfası bot engeliyle `net::ERR_ABORTED` döndü. Google Custom Search JSON API yeni müşteri almıyor ve
2027-01-01'de kapanıyor. TL (2026-12-16): "biz kendimiz yapalım, token bizde dursun. Müşterinin işi görülsün".
Anahtar platformun; kurum anahtar girmez; maliyet platformda.

**Karar.**
1. **Verinin binadan çıkmaması bu özellikte bilinçli olarak askıya alınır, kurum açar.** Sorgu yurt dışındaki arama
   hizmetine gider. Kurum ayarı `web_search_allowed` (kısıt bayrağı) varsayılan kapalıdır. Yalnızca
   `harness.tasks.limits` izinli kişi (varsayılan kurum sahibi) açar. Değişiklik `audit_log`'a (`limit.changed`,
   "kurum:" izi) yazılır. Asistandaki "İnternette ara" yalnızca kurum açıkken etkilidir. Kurum ve asistan ayarında
   "sorgu yurt dışındaki arama hizmetine gider" notu gösterilir. Hukuki ön koşullar TL'dedir: veri işleme ya da
   standart sözleşme, KVKK md. 9 bildirimi, alt işleyen listesi.
2. **Biçim.** Yerleşik araç `web_search` (`BUILTIN_TOOLS`); asistan başına açılır, varsayılan kapalı. Kurulum bayrağı
   `WEB_SEARCH_ENABLED`, portalda `features.web_search`. Kanallar tarayıcıyla aynıdır: portal, önizleme,
   değerlendirme, API ve görev. Değerlendirme raporu web aramasını işaretler. Gömülü pencere, ses ve telefonda arama
   yok.
3. **Çağrı yolu.** Çağrı harness'ın `WebSearch` portu ve httpx adaptörüyle yapılır (`trust_env=False`, sabit
   adres, sorgu `params=`, `tool_call_timeout_s`). Hata yolu sorgu taşımaz: `from None` kullanılır, `exc_info`
   yoktur. Çıkış internal `search-egress` ağından geçer; üyeleri agent-service, runs-worker ve `mcp-egress`tir.
   squid bu alt ağa iç adres reddinden sonra yalnızca `CONNECT api.search.brave.com:443` izni verir, gerisini
   reddeder. Anahtar `BRAVE_API_KEY` yalnızca `hisar/agent-service` ve `hisar/runs-worker` kasa girdilerindedir
   (`.env` tohum, `make bao-import`).
4. **Veri.** Sorgu gönderimden önce guard-service iç ucuyla (`/internal/mask`, çağıran başına belirteç) kurumun
   koruma kurallarıyla maskelenir. Maskeleme yapılamazsa arama yapılmaz (fail-closed). Log, metrik, sayaç tablosu ve
   vekil kaydında sorgu ve sonuç yoktur. Koşu içeriği olarak mevcut saklama ve silme kurallarıyla checkpoint'te
   kalır. Sonuç önbelleğe alınmaz.
5. **Maliyet ve sınır.** Web araması platform maliyetidir (§7.6 istisnası b). Sayaç `web_search_usage`'tır (harness;
   kurum, kurumun saat diliminde ay, asistan, sayı; RLS, içerik yok). Ayırma aramadan önce kurum başına kilitle
   yapılır; sağlayıcı hata verse de sayılır. Aylık sınır `web_searches_per_month` (önerilen varsayılan 300, 0 =
   sınırsız) operatörün kararıdır. Dolunca araç Türkçe hata döner, koşu sürer.
6. **Kalite.** Sıfır sonuç, sınır, sağlayıcı hatası ve maskeleme hatası kaynak korumasında dayanak sayılmaz. Araç
   açıklaması belge önceliğini, adres gösterimini ve sonuçtaki talimatın uygulanmamasını söyler. Sonuç numarasız
   döner. Ölçüm `eval-retrieval` ve `eval-fabrication` setlerine eklenen sahte web senaryolarıyla yapılır.

**Reddedilenler.**
- LiteLLM `search_tools`: Brave sağlayıcısı v1.103.4'te var, ama hata logu sorguyu tam adresle basıyor (ölçüldü).
- `langchain_community` BraveSearch: yığında yok.
- connections REST bağlantısı: kurum kurulumu ister.
- Tarayıcıyla arama sayfası: bot engeli.
- Ajan süreçlerine guard modül rolü: kurumun koruma kuralını yazma yetkisi açık sürece geçerdi.
- Sabit adresli dar kural: kopyayla ölçeklenmez.
- Kurum internet kipine bağlamak: sandbox kararıyla karışır.
- Sonuç önbelleği: Brave koşullarında saklama özel plan ister.
- Google Custom Search: kapanıyor.
- SearXNG: şimdilik yok (TL).

**Bilinen risk.** Brave Search planında sıfır veri saklama yok (kurumsal planda var). Maskeleme yalnızca kurumun
kuralındaki varlıkları yakalar. İzin listesi kipindeki kurumda sonuç siteleri tarayıcıyla açılmaz (ADR-081).

**Geri dönüş koşulu.** `WEB_SEARCH_ENABLED=false` ya da kurum bayrağının 0 olması aracı hiçbir koşuya vermez.
Tanımlardaki `web_search` saklanır. Sağlayıcı değişirse yalnızca adaptör ve vekil kuralı değişir.
```
