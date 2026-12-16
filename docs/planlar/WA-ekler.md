# WA — ekler (harfiyen metin; yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle)

Taslak, K1–K3'ün önerilen cevaplarıyla yazıldı. TL başka seçenek seçerse metin o seçeneğe göre değişir.

## Ek 1 — `docs/ANAYASA.md` §8, "Port arkasında" sınıfına yeni satır ("Dış (frontier) modeller" satırından sonra)

```markdown
| | Web araması | Brave Search API (dış hizmet; platformun tek hesabı, ön ödemeli; anahtar kasada; istek yalnızca agent-service ve runs-worker'dan, `mcp-egress` vekilinde yalnızca `api.search.brave.com`; sonuç saklanmaz) | yürürlükte (WA, ADR-107) | `WebSearch` portu (harness) → başka sağlayıcı (SearXNG vb.) adaptörle |
```

## Ek 2 — `docs/adr/README.md` sonuna

```markdown
## ADR-107 — Asistanın web araması: platform anahtarlı Brave Search (WA, 2026-12-16)

**Bağlam.** Asistanlar internette arayıp sayfa açabilmeli. Tarayıcıyla (ADR-078) arama sayfası açmak kalıcı değil:
Google arama sayfası bot engeliyle `net::ERR_ABORTED` döndü. Google Custom Search JSON API yeni müşteri almıyor ve
2027-01-01'de kapanıyor. TL (2026-12-16): "biz kendimiz yapalım, token bizde dursun. Müşterinin işi görülsün".
Anahtar platformun; kurum anahtar girmez, kurulum yapmaz; maliyet platformda.

**Karar.**
1. **Sağlayıcı ve biçim.** Brave Search API, yerleşik araç `web_search` (`BUILTIN_TOOLS`). Asistan başına bilinçli
   açılır, varsayılan kapalı. Kurulum bayrağı `WEB_SEARCH_ENABLED`; portal `/auth/me` › `features.web_search`.
   Kanallar tarayıcıyla aynı: portal, önizleme, değerlendirme, API, görev. Gömülü pencere ve seste yok.
2. **Çağrı yolu.** harness'ın `WebSearch` portu, httpx adaptörü (`trust_env=False`, vekil açık, sabit adres,
   `tool_call_timeout_s`). Çıkış `mcp-egress`'ten: agent-service ve runs-worker sabit adresle `egress` ağında, squid
   bu iki kaynağa yalnızca `api.search.brave.com:443` izni verir. Anahtar `BRAVE_API_KEY`: kasada
   `hisar/agent-service`, `hisar/runs-worker` (`.env` tohum, `make bao-import`).
3. **Veri.** Sorgu kurumun koruma kurallarıyla maskelenir (guard `TenantMasking`) ve sonra gider. Sorgu ve sonuç
   loglanmaz, saklanmaz, önbelleğe alınmaz. Sonuç yalnızca koşunun model bağlamında kalır. Ayarda "sorgu yurt
   dışındaki arama hizmetine gider" notu gösterilir.
4. **Sayaç ve sınır.** `web_search_usage` (harness; kurum, kurumun saat diliminde ay, asistan, sayı; RLS, içerik
   yok). Arama öncesinde ayrılır. Aylık sınır `web_searches_per_month` (tenant kısıtı; önerilen varsayılan 300, 0 =
   sınırsız; operatör değiştirir). Dolunca araç Türkçe hata döner, koşu sürer.

**Reddedilenler.** LiteLLM `search_tools` (Brave sağlayıcısı v1.103.4'te var): hata logu sorgu metnini tam adresle
basıyor (ölçüldü). `langchain_community` BraveSearch: yığında yok. connections REST bağlantısı: kurum başına
kurulum ve kurum satırında platform anahtarı. Tarayıcıyla arama sayfası: bot engeli. Sonuç önbelleği: Brave
koşullarında saklama özel plan ister. Google Custom Search: yeni müşteri yok, kapanıyor. SearXNG: şimdilik yok (TL).

**Bilinen risk.** Brave Search planında sıfır veri saklama yok (kurumsal planda var). Maskelenmemiş iş bilgisi
sorguya girebilir; karar asistanı açan kurumun. İzin listesi kipindeki kurumda sonuç siteleri tarayıcıyla açılmaz
(ADR-081).

**Geri dönüş koşulu.** `WEB_SEARCH_ENABLED=false` aracı hiçbir koşuya vermez; tanımlardaki `web_search` saklanır ve
açılınca geçerli olur. Sağlayıcı değişirse yalnızca adaptör ve vekil kuralı değişir.
```
