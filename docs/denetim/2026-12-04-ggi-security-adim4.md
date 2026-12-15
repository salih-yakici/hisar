Veto: YOK (karar ŞARTLI ONAY). İki şart, ikisi de adım 6'dan önce ya da adım 6'da karşılanmalı.

**Karar: ŞARTLI ONAY**

Gerekçe: commit f9361eff yalnızca taban imaj özetini, etiketi ve imaj adının tüketicilerini değiştiriyor. Bizim yalıtım katmanımızın hepsi yerinde ve sürümden bağımsız:
- `start.mjs` değişmedi. Vekil `launchOptions.proxy` ile veriliyor. Vekil ortam değişkenleri çocuk süreçten siliniyor, `--isolated` ve `--no-webmcp` açık.
- Pod tarafı değişmedi: `backend/modules/sandbox/domain/k8s.py:121-130` ve `_add_browser`. Çıkış yalnızca `sandbox-egress:3128`'e, giriş yalnızca sandbox-service'ten. `_SECURE` ayarları (salt okunur kök, ALL drop, ayrıcalık yükseltme yok) ve runAsUser 10001 yerinde.
- Sabit kullanıcıyı Dockerfile'daki `USER 10001` ve pod güvenlik bağlamı birlikte koruyor. Yukarı akışın `USER node` değeri geçersiz kalıyor.
- Taban özetle sabit. Plan, v0.0.86'da `/usr/bin/tini` ve `/app/cli.js` yollarının aynı kaldığını ölçmüş (GGI.md:96-99).

**Sorulan riskler**

1. **isolatedContext**: çıkış denetimini aşamaz.
   - Yeni bağlam (context) tarayıcı sürecinin vekilini devralır: Chromium'da `--proxy-server` süreç geneli bir ayar.
   - Kimlik bilgisi yeni bağlama geçmezse sonuç 407 olur, yani kapalı kalır.
   - Bağlam vekilsiz kalsa bile pod'un NetworkPolicy'si doğrudan çıkışı keser.
   - Kiracılar arası etkisi yok: pod kurum ve oturum başına ayrı.
   - Not: `BrowserTools.run` (`backend/modules/harness/services/browser_tools.py`) argümanları şemaya karşı doğrulamadan MCP'ye geçiriyor. Bizim JSON'daki `additionalProperties:false` yalnızca modele gösteriliyor. Model ya da enjekte edilmiş bir sayfa bu alanı gönderebilir. Etkisi yukarıdaki gibi sınırlı, bulgu değil.

2. **target alanında locator**: onay kapısını aşamaz.
   - WriteGate araç adına bakıyor (`WRITE` kümesi), target'ın biçimine bakmıyor.
   - Salt okunur `browser_snapshot` target'la yalnızca bir alt ağaç seçer.
   - Playwright'ın locator ayrıştırıcısı ifadeyi seçici dizesine çeviriyor. Seçici motorlarında keyfi JS motoru yok.
   - Kod çalışsa bile sayfa bağlamında kalır, çıkışı yine vekil ve NetworkPolicy belirler.
   - Doğrulanamayan nokta: paketin bu yolda `eval` / `new Function` kullanmadığını görmedim (imaj çekilmedi).

3. **Loopback**:
   - Pod içinde loopback'te sandboxd (8080 REST, 9090 gRPC) ve MCP'nin kendisi (8931) dinliyor. Chromium vekili loopback için varsayılan olarak atlar. Playwright ise `<-loopback>` kuralını zorla ekler, böylece loopback de vekile gider ve vekil reddeder. Bu, `PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK` tanımlı değilse geçerli.
   - "Loopback host varsayılan izinli" değişikliği büyük olasılıkla MCP sunucusunun Host başlığı denetimi (`--allowed-hosts`). Biz zaten `*` geçiriyoruz, bu değişiklik bizim için davranışsız.
   - Yine de sürüm değişti ve mevcut `k8s_browser_check.py` loopback'e gezinmeyi denemiyor. Bu yüzden şart 2 var.

**Şartlar**

1. **Şema kayması ve atlanan yerel denetim.**
   - Plan adım 4 yerelde `make sandbox-image` ve `make sandbox-browser-check` istiyor. Commit "imaj çekilmedi" diyor, yani bu bir plan sapması.
   - `browser_tabs`'a `isolatedContext` geldiği için `k8s_browser_check.py:71-74` "şemalar sabit sürümle aynı" adımında büyük olasılıkla kırmızı verecek.
   - `browser_tools.json` ve `browser.py` docstring'indeki "0.0.83" agent-engineer'ın yolunda ve planın etki haritasında yok. Yönetici türü belirlemeli. Şemayı modele gösterilen yüzeyde değiştirdiği için kararım (C) ya da en azından (A) + security danışması.
   - Teslim kapısından önce tarayıcı denetimi (yerelde ya da sunucuda) temiz olmalı.
2. **Loopback kanıtı.**
   - Tarayıcı denetiminde `browser_navigate` ile `http://127.0.0.1:8080`, `http://localhost:9090` ve `http://127.0.0.1:8931` denenmeli. Üçü de reddedilmeli ya da vekil hata sayfası dönmeli, sandboxd veya MCP içeriği gelmemeli.
   - `docker inspect hisar-sandbox-browser:2` çıktısında `PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK` bulunmamalı.
   - Sonuç teslim kaydına yazılmalı. Biri erişilebilirse karar RET'e döner.
   - Bu adımların kalıcı olarak `k8s_browser_check.py`'ye eklenmesi önerilir (devops yolu). Bu bir eklemedir, beklentiyi gevşetmez.

**Bulgular**

[YÜKSEK] Planlanan yerel tarayıcı denetimi koşulmadı ve şema kayması çözümsüz.
- Dosya: `infra/sandbox/browser/Dockerfile:5`, `backend/modules/harness/domain/browser_tools.json`, `backend/modules/harness/domain/browser.py:3`
- Sorun: Plan adım 4'te istenen `make sandbox-browser-check` koşulmadı (§10, §13). Sabit şemalar hâlâ 0.0.83'e ait. Denetim kırmızı verecek, modele eski şema gösterilecek.
- Çözüm: Şart 1.

[DÜŞÜK] Argümanlar şemaya karşı doğrulanmadan MCP'ye geçiyor.
- Dosya: `backend/modules/harness/services/browser_tools.py` (`run`)
- Sorun: Yukarı akışın eklediği her yeni parametre, bizim JSON'umuzda olmasa da kullanılabilir. Bugünkü etkisi sınırlı.
- Çözüm: İsteğe bağlı. agent-engineer için ayrı soru olarak, bizim şemada olmayan anahtarları reddetmek. Bu plana girmez.

Koşulan testler: koşulmadı. Kararım kodun ve diff'in okunmasına dayanıyor. Commit iletisindeki "hedefli pytest 208 passed" ve compose config sonucu devops'un beyanı, ben yeniden koşmadım.

Doğrulanamayan risk:
- Playwright MCP 0.0.86'nın locator ayrıştırmasında `eval` / `new Function` olmadığı (`npm pack @playwright/mcp@0.0.86` ile bakılmalı).
- isolatedContext'te vekil kimlik bilgisinin davranışı (kapalı kalması bekleniyor).
- gVisor altında Ubuntu/Node 26 tabanının açılması.
- Upstream'deki "loopback izinli" maddesinin tam kapsamı. Yayın notunu ben okumadım, yöneticinin özetine dayanıyorum.

Dosyalar:
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/infra/sandbox/browser/Dockerfile
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/infra/sandbox/browser/start.mjs
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/infra/sandbox/k8s_browser_check.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/backend/modules/harness/domain/browser.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/backend/modules/harness/domain/browser_tools.json
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/backend/modules/harness/services/browser_tools.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/backend/modules/sandbox/domain/k8s.py
