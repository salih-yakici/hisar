PLAN SÜRÜMÜ: `d1d484216e1f659e77de5ebf1ee3f0f6713a444d` — `docs/planlar/GGI.md` (sürüm 4)
KARAR: UYGUN
ÖZET: Sürüm 4 yalnızca adım 4c'nin iki kuralını, adım 6 notunu ve Sonraya listesini değiştiriyor. Fazla araç kuralı bir kapı gevşetmesi değil: v3'teki "fazla araç SAPMA" kuralı hiçbir sürümde karşılanamazdı. Bugün commit'li olan denetim de fazla aracı hiç denetlemiyordu. Loopback kuralı v3'e göre sıkılaştı. Sürüm 3 kaydındaki (`25d78647`) TESLİM NOTLARI aynen geçerli; aşağıda tekrar yazdım.

BULGULAR (önem sırasıyla): yok.

Fazla araç kuralı gevşetme mi? (§10 › Anayasa değişikliği incelemesi madde 1'in kapı mantığı, §1.1 madde 5) — Hayır.
- Bugünkü kod fazla aracı hiç denetlemiyor. `k8s_browser_check.py:71-74` (25d78647) yalnızca `for n in SCHEMAS if n not in tools …` döngüsünü kuruyor; sunucudaki fazla araç hiçbir zaman SAPMA olmadı. Sürüm 4'ün kuralı commit'li kodla aynı düzeyde, üstelik fazla araçları adıyla yazdırıyor. "Fazla araç SAPMA" sıkılığı yalnızca onaylanmış ama uygulanmamış v3 metnindeydi.
- v3 kuralı karşılanamazdı. Bizim izin listemiz 11 araç ve bilerek dışarıda bırakılanları içermiyor (`browser.py` docstring'i: `browser_evaluate`, `browser_run_code_unsafe`, dosya yükleme, ekran görüntüsü …). Sunucu bu araçları her sürümde sunuyor. "Fazla araç SAPMA" kuralı denetimi kalıcı olarak kırmızıda tutardı.
- Güvenlik sınırı gerçekten harness'ta, kodda doğruladım:
  - `browser_tools.py:75` listede olmayan adı `BrowserToolError("Bilinmeyen tarayıcı aracı")` ile reddediyor; `:46` kapsam dışını reddediyor.
  - `test_browser_tools.py:75` evaluate ve run_code_unsafe'in modele görünmediğini, `:146` verilmeyen aracın reddedildiğini sınıyor.
- Sunucu tarafında ikinci savunma hattının (relay süzgeci) olmaması bugünkü durum. GGI bu durumu değiştirmiyor. Sonraya listesinde (C) türü bir TL sorusu olarak doğru yere konmuş.

Loopback kuralı:
- Kural ölçülebilir ve sıkı. `egress_proxy.py:95-101` gövdeyi `f"sandbox-egress: {reason}\n"` olarak yazıyor; CONNECT olmayan istek `:68` satırında `_deny(403, "method")` alıyor.
- Doğrudan loopback erişimini gösteren hatalar (`ERR_CONNECTION_REFUSED` / `INVALID_HTTP_RESPONSE` / `EMPTY_RESPONSE`) ve ortam arızası (`ERR_PROXY_CONNECTION_FAILED`) artık geçemiyor.
- playwright-core'un `<-loopback>` zorlaması paket içinde doğrulanmadı. Bu sıkı kuralla yanlış bir "geçer" sonucu çıkamaz. Adım 6'daki koşu bunu ampirik olarak doğrular ve sonuç teslim kaydına yazılır. Yeterli.

Yöneticinin düşündüğü ek: "düz HTTP siteye ulaşmaz" denemesine `"sandbox-egress: method" in text` sıkılığı.
- Görüşüm: bu (A) değil, (B) "teste ekleme" türü. Gerekçeler:
  - Yeni bir beklenti ekliyor; planlanan davranıştan türeyen bir test beklentisi değil (ADR-102 madde 2 A'nın kapsamı dışında).
  - Veto alanındaki denetimin ölçütünü değiştiriyor, gevşetmiyor.
  - Kabul ölçütüne ve sete dokunmuyor. Bu yüzden (C) gerekmiyor.
- Yol:
  - TL'ye tek soru sorulur, kayıt `docs/denetim/<tarih>-tl-karar-ggi-duz-http.md`'ye yazılır.
  - security'nin önerisi zaten `2026-12-04-ggi-security-4c.md` §2'de var; commit'te `Güvenlik danışması:` satırı bulunur.
  - Teknik olarak tutarlı: example.com'a düz HTTP isteği de `:68` dalına düşer.
  - Ek kırmızı riski: denetim, vekil gövdesinin metnine bağlanıyor. Vekilin ileti biçimi değişirse kırmızıya döner. Bu kabul edilebilir.

Şartların durumu: sürüm 3 kaydında şart yok. security veto kararı ŞARTLI ONAY ve sürüyor; şart 2 sürüm 4'ün sıkı kuralıyla karşılanacak, teslimde doğrularım.

TESLİM NOTLARI (teslimde doğrulanır; 1–3 sürüm 3 kaydından aynen):
1. Adım 5b, `test_pip_audit_ignore.py`: daraltmasız satırın gerekçesi ölçülebilir bir işaretle denetlenir (sabit önek, ör. "Daraltılamaz: …"; başlık yorumu ve test aynı). Her denetimin kırmızı örneği olur: eksik alan, geçmiş tarih, bugün + 46 gün, öneksiz ve daraltmasız satır.
2. Adım 4b: harness testlerinde beklenti değişirse yeni değer yeni metinden birebir türetilir; tavan ya da tolerans yükseltilmez.
3. Adım 4c, üst küme kuralı: hoş görülen her sunucu alanı adıyla yazılır. Bizim alanlarımızın iç içe şeması (`items`, `enum`, `additionalProperties`) birebir karşılaştırılır. Adım 6'da çıkan SAPMA işi durdurur; kural gevşetilerek geçilmez.
4. Adım 4c, araç kümesi: fazla araçların `bilgi` satırları adım 6 çıktısıyla teslim kaydına yazılır. Böylece `browser_evaluate` / `browser_run_code_unsafe` gibi dışarıda bırakılanların sunucuda durduğu görünür kalır.

ÖNERİLER (karar etkilemez):
- `BrowserTools.run("browser_evaluate", …)` doğrudan çağrısının `BrowserToolError` verdiğini sınayan bir birim testi yok. `:146` kapsam ya da yazma reddini sınıyor, `:75` modelin görmediğini. Planın "birim testleri güvenceye alır" cümlesini tam karşılamak için agent-engineer'a tek satırlık test eklemek ayrı bir (B) sorusu olarak sorulabilir.

Dosyalar: /Users/salihyakici/Documents/hisar/docs/planlar/GGI.md (d1d48421), /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/infra/sandbox/k8s_browser_check.py, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/backend/modules/sandbox/adapters/egress_proxy.py, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/backend/modules/harness/services/browser_tools.py, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/backend/tests/modules/harness/test_browser_tools.py
