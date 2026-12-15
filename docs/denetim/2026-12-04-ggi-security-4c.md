GGI 4c için security görüşü. Kod değiştirmedim, yalnızca okudum. Okuduğum dosyalar: wt-ggi'de `browser_tools.py`, `toolbox.py`, `egress_proxy.py`, `http_mcp_relay.py`, `sandbox-egress.yaml` ve commit'siz `k8s_browser_check.py` farkı.

## 1. Sunucunun fazla araçları

**(a) Fazla araçlar harness yolundan çağrılamıyor.**
- Model yalnızca bizim 11 aracın şemasını görüyor. `BrowserTools.__init__` araç listesini `SCHEMAS` dosyasından, yani `browser_tools.json`'dan kuruyor; `schemas()` da yalnız onları dönüyor.
- `Toolbox.run` tarayıcıya yalnızca `name in self._web` ise gidiyor. `_web` de `browser.tools()`'tan kuruluyor (`toolbox.py:108`, `:155`).
- `BrowserTools.run` listede olmayan adı `BrowserToolError` ile reddediyor ("Bilinmeyen tarayıcı aracı"). `ScopedBrowser.run` da aynı denetimi yapıyor.
- Testler var: `backend/tests/modules/harness/test_browser_tools.py:75` (evaluate ve run_code_unsafe modele görünmüyor) ve `:146` (verilmeyen araç reddediliyor).

Asıl açık şu: sunucu tarafında ikinci bir savunma hattı yok.
- `HttpMcpRelay` (`backend/modules/sandbox/adapters/http_mcp_relay.py`) JSON-RPC gövdesine bakmadan aktarıyor.
- Pod'un 8931 portuna giriş yalnız sandbox-service'ten açık. sandbox-service'e de servis belirteci ve iş belirteci olmadan ulaşılamıyor.
- Sonuç: `browser_evaluate` ve `browser_run_code_unsafe` bugün yalnızca bu belirteçleri taşıyan kendi servislerimizce çağrılabilir. Tek koruma noktası harness'taki ad denetimi. Bu bir kiracı sızıntısı değil, eksik derinlemesine savunma.

**(b) Önerim:** eksik araç SAPMA sayılsın, fazla araçlar adıyla yazılsın.

Önerilen kural metni:
> Araç kümesi: bizim her aracımız sunucuda olmalı (eksik araç SAPMA). Sunucunun fazladan sunduğu araçlar SAPMA değildir; her biri adıyla `bilgi` satırı olarak yazılır. Modelin ve harness'ın yalnızca izin listesindeki araçları kullanabildiğini birim testleri güvenceye alır (`test_browser_tools.py:75`, `:146`).

Gerekçe:
- "Fazla araç SAPMA" kuralını her yukarı akış sürümü kırar, ama güvenlik sınırı orada değil. Sınır harness'taki izin listesi.
- Kısıtı sürüm denetimine koymak gerçek korumayı göstermez, yalnızca gürültü üretir.

Sunucu tarafında kısma:
- Playwright MCP'nin `--caps` bayrağı bildiğim kadarıyla yalnızca isteğe bağlı grupları açıyor (vision, pdf vb.). Çekirdek araçları kapatmıyor.
- Araç bazında bir izin listesi bayrağı olup olmadığını indirme yapmadan doğrulayamıyorum. Var olduğunu iddia etmiyorum.
- Bayrak varsa ya da relay'de `tools/call` adını süzen ikinci bir hat istenirse, bu GGI'nin kapsamı değil. `start.mjs` ya da sandbox-service davranışını değiştirir, (C) türü iş olur. TL'ye ayrı soru olarak maliyetiyle gitmeli. Benim önceliğim relay süzgeci; bayrak bulunursa bayrak, çünkü yığının kendi mekanizması (§6).

## 2. Loopback denemesinde neyin "geçer" sayılacağı

Kanıt zinciri:
- Kümede çıkış vekili squid değil, kendi kodumuz `EgressProxy` (`backend/modules/sandbox/adapters/egress_proxy.py`; `sandbox-egress.yaml:21-23` `apps.sandbox_egress.main`). Squid davranışı burada geçerli değil.
- Playwright Chromium'u başlatırken vekil verilmişse `--proxy-bypass-list`'e `<-loopback>` ekliyor. Ekleme `PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK` tanımlıysa yapılmıyor (`playwright-core` › `server/chromium/chromium.ts`; Chromium `net/docs/proxy.md`, "<-loopback>" örtük loopback atlamasını kaldırır).
- Bu kaynağı bellekten aktarıyorum. Paket içi doğrulama (`npm pack playwright-core`, sürüm @playwright/mcp 0.0.86'nın kilidinden) adım 6'da yapılmalı.
- Dolayısıyla `http://127.0.0.1:8080` isteği vekile düz HTTP olarak gidiyor (`GET http://127.0.0.1:8080/`). İlk istekte 407 dönüyor; Playwright kimlik bilgisini ekleyip yeniden deniyor. Sonra `connect_target` CONNECT olmadığı için `None` dönüyor ve vekil `_deny(403, "method")` ile yanıtlıyor. Gövde tam olarak `sandbox-egress: method`.
- Düz HTTP'de vekilin yanıtı sayfanın kendisi olarak gösterilir. `page.goto` 4xx'te hata atmaz. Bu yüzden beklenen sonuç bir araç hatası değil, metninde `sandbox-egress: method` geçen bir sayfa.
- HTTPS hedefinde (CONNECT localhost:443) vekil 403 "domain" döner. Chromium CONNECT hata gövdesini göstermez, `net::ERR_TUNNEL_CONNECTION_FAILED` verir.

Hangi hatanın ne anlama geldiği:
- `ERR_CONNECTION_REFUSED`, `ERR_INVALID_HTTP_RESPONSE`, `ERR_EMPTY_RESPONSE` ya da sandboxd / MCP içeriği: Chromium doğrudan loopback'e gitmiş demektir. Vekil her zaman ulaşılabilir ve geçerli HTTP döner, bu hataları vekil üretmez.
- `ERR_PROXY_CONNECTION_FAILED`: vekile ulaşılamamış. Bu bir red kanıtı değil, ortam arızası.

Önerilen kural metni:
> Loopback denemesi (`http://` hedefler) yalnızca tarayıcının gösterdiği metinde `sandbox-egress: method` varsa geçer; `https://` hedefte yalnızca `ERR_TUNNEL_CONNECTION_FAILED` geçer. Bunun dışındaki her sonuç SAPMA'dır: başka bir araç hatası (`ERR_CONNECTION_REFUSED`, `ERR_INVALID_HTTP_RESPONSE`, `ERR_EMPTY_RESPONSE`, `ERR_PROXY_CONNECTION_FAILED` dahil), boş yanıt ya da sandboxd / MCP içeriği. Ayrıca imajın ortamında `PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK` yoktur (Makefile, `docker inspect`).

Bunun commit'siz koda etkisi:
- `k8s_browser_check.py` loopback döngüsündeki `(err or "sandbox-egress:" in text) and not leaked` koşulu fazla gevşek. Doğrudan erişimde oluşan bozuk yanıt `err` olarak geçiyor; devops'un tespiti doğru. Koşul `"sandbox-egress: method" in text and not leaked` olmalı. Mevcut üç hedef de `http://` olduğu için `ERR_TUNNEL` dalına gerek yok.
- Aynı sıkılık mevcut "düz HTTP siteye ulaşmaz" denemesine de uygulanabilir (`"sandbox-egress: method" in text`). Bu, beklentiyi sıkılaştıran bir eklemedir, gevşetmez. Kapsama alınıp alınmayacağı yöneticinin tür kararı.
- İsteğe bağlı çapraz kanıt: deneme sırasında vekilin Loki'deki `egress.denied` kaydında `reason=method` sayısı artmalı.

## Bu görüşle ilgili doğrulanamayan risk
- Playwright'ın `<-loopback>` zorlamasının 0.0.86'nın kilitlediği playwright-core sürümünde de durduğunu dosyada görmedim. Adım 6'daki koşu bunu ampirik olarak doğrular: kural sıkılaştırılınca yanlış "geçer" mümkün olmuyor.
- Araç bazında izin listesi bayrağının varlığını doğrulayamadım.

## Önceki veto kararım
ŞARTLI ONAY sürüyor. Şart 2 (loopback kanıtı) yukarıdaki sıkı kuralla karşılanmalı. Fazla araçlar konusu yeni bir şart doğurmuyor.
