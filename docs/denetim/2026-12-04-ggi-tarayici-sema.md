## Playwright MCP v0.0.83 → v0.0.86: izin listesindeki araç şemaları

**Kısaca:** sandbox-browser-check kırmızıya düşer: 11 aracın 2'sinde şema farkı var. Çalışma zamanında araç çağrıları bozulmaz. Farkların ikisi de isteğe bağlı: biri yeni bir alan, diğeri yalnızca bir açıklama metni.

**Kaynak:** Hiçbir şey indirmedim, imaj çekmedim. microsoft/playwright-mcp deposunun v0.0.83 ve v0.0.86 etiketlerindeki README'yi `gh api` ile okuyup karşılaştırdım. Bu README araç parametrelerinden `update-readme.js` ile üretiliyor. İki etiket arasında depoda araç kodu değişmemiş; yalnızca Playwright sürümü değişmiş (1.64.0-alpha → 1.66.0-alpha-2026-11-18). Araçlar bu Playwright paketinin içinde geliyor.

**Check nasıl karşılaştırıyor:** Alt küme değil, birebir eşitlik. `infra/sandbox/k8s_browser_check.py` her araç için `json.dumps(sunucunun inputSchema'sı, sort_keys=True) != json.dumps(SCHEMAS[n]["parameters"], sort_keys=True)` koşuluna bakıyor. Yani açıklama metnindeki tek bir fark ya da yeni bir isteğe bağlı alan da "SAPMA" sayılır. Aracın kendi üst açıklaması karşılaştırılmıyor, yalnızca parametre şeması.

| Araç | v0.0.86 farkı | Check | Çalışma zamanı |
|---|---|---|---|
| browser_navigate, navigate_back, snapshot, click, type, fill_form, select_option, press_key, handle_dialog | yok (README'deki parametre ve açıklama satırları aynı; `target` açıklaması iki sürümde de aynı, 15 geçiş) | geçer | etkilenmez |
| browser_wait_for | `time` alanının açıklamasına bir cümle eklenmiş: "When combined with text or textGone, serves as a timeout…". Aracın üst açıklaması da uzamış ("…waits for the first one to happen"). Alan ve zorunluluk değişmemiş. | **SAPMA** (alan açıklaması inputSchema'nın içinde) | etkilenmez |
| browser_tabs | yeni isteğe bağlı alan `isolatedContext` (string). Zorunlu alan hâlâ yalnızca `action`. | **SAPMA** | etkilenmez; modelin gördüğü şemada bu alan yok |

Sorudaki diğer iki alan izin listemizde değil:
- `maxResults` `browser_find`'a eklenmiş; bu araç bizde yok.
- `all` `browser_network_requests`'e eklenmiş; bu araç da bizde yok.

**Tahminler:**
- **(a) Check:** çıkış kodu 1 olur. "şemalar sabit sürümle aynı" satırı `['browser_wait_for', 'browser_tabs']` listesiyle SAPMA verir. Diğer satırlar (gezinme, vekilin reddi, oturumun sürmesi) şema farkından etkilenmez.
- **(b) Çalışma zamanı:** bozulmaz. Kaldırılan ya da adı değişen araç veya alan yok, yeni zorunlu alan yok. Bizim gönderdiğimiz argümanlar yeni şemanın alt kümesi; sunucudaki `additionalProperties: false` kuralına da uyuyorlar.
- **(c)** Evet: farkların hepsi isteğe bağlı bir alan ya da açıklama metni. Commit iletisinde anılan "target locator" değişikliği izin listemizdeki araçların şemasında görünmüyor.

**Gerekli değişiklikler:**
1. **`backend/modules/harness/domain/browser_tools.json`** (veri, davranış): `browser_wait_for` girdisi 0.0.86'dan yenilenmeli; hem `time` alanının açıklaması hem aracın üst açıklaması. Model yeni metni görür, küçük bir davranış etkisi.
2. **`browser_tabs` için karar gerekiyor.** İki seçenek var:
   - `isolatedContext` alanını JSON'a eklemek. Bu modele yeni bir yetenek açar (ayrı çerez ve depolama bağlamında sekme). Vekil `launchOptions.proxy` ile tarayıcı düzeyinde verildiği için yeni bağlamda da geçerli olmalı, ama bu doğrulanmadı. Yeni yetenek olduğu için `security` görüşü gerekir.
   - Ya da check'i "sunucu şeması bizimkinin üst kümesi, zorunlu alanlar aynı" mantığına çevirmek. Bu da `infra/sandbox/k8s_browser_check.py`'de davranış değişikliği olur.

   Ya bu alanı ekleyip check'i olduğu gibi bırakırız ya da check'i değiştiririz. Hiçbiri yapılmazsa check sürekli kırmızı kalır.
3. **`backend/modules/harness/domain/browser.py:3`** (belge cümlesi): "Playwright MCP 0.0.83" ifadesi "0.0.86" olmalı.

**Doğrulanamayanlar:**
- README iç içe öğe şemalarını, enum listelerini ve `additionalProperties` değerini göstermiyor. Bu yüzden `browser_fill_form` alanlarının iç şemasındaki ya da `browser_click` modifier enum'undaki bir değişikliği bu yöntemle göremem. Kesin sonucu sunucuda koşulacak check verir (GGI adım 6).
- `hisar_tool` içindeki `StructuredTool` sözlük biçimli şemayla ekstra argümanı ayıklıyor mu, bakmadım. Model `isolatedContext`'i görmediği için risk düşük.

Hiçbir dosyaya yazmadım. Karşılaştırdığım iki README dosyası şurada:
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/pwmcp/README-v0.0.83.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/pwmcp/README-v0.0.86.md
