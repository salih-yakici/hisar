PLAN SÜRÜMÜ: `25d78647ac81e5085d19974b118ce15fc48f90cb` — `docs/planlar/GGI.md` (sürüm 3); tasarım kapısı 3. tur ve adım 5a anayasa değişikliği incelemesi 2. tur (ADR-079 ek 1 düzeltilmiş, §8 "Sandbox tarayıcısı" hücresi, ADR-078 ek 1)
KARAR: UYGUN
ÖZET: ADR-079 ek 1 incelemesindeki iki bulgu da metne harfiyen işlenmiş; §8 hücresi ve ADR-078 eki için önerdiğim yol da izlenmiş. Yeni adımlar 4b ve 4c, security kaydının iki şartını ve şema kaydını doğru sahiplere ve doğru sırayla bağlıyor. Hiçbir adım kabul ölçütünü ya da bir test beklentisini gevşetmiyor. Anayasa paketinde kapı atlatma yolu ya da çelişki bulmadım. Tek karar veriyorum: tasarım ve anayasa paketi aynı plan sürümünde, aynı TL onayıyla.

BULGULAR (önem sırasıyla): yok.

Şartların durumu:
- `2026-12-04-ggi-adr079-ek1.md` bulgu 1 (`expired_at` üst sınırı) → karşılandı. Kural 2: "eklendiği günden en çok 45 gün sonrası; test bugünden en çok 45 gün sonrasını kabul eder". TL sözü "En çok 45 gün (Önerilen)". Ölçüt test edilebilir.
- Aynı kayıt, bulgu 2 (daraltma) → karşılandı. Kural 2: "`purls` ya da `paths` zorunlu; tek pakete daraltılamıyorsa `statement` nedenini yazar ve satır TL kararıyla girer". "Mümkünse" ifadesi kalktı.
- Aynı kayıt, öneriler → karşılandı. Reddedilenler satırı eklendi. Sandbox ve tarayıcı satırları security danışmasına bağlandı.
- Aynı kayıt, ayrıca görüş (§8 hücresi ve ADR-078) → karşılandı:
  - Üç metin harfiyen 5a paketinde.
  - TL için ayrı söz var: "Onayla (Önerilen)".
  - ADR-078'in eski metni (`:3314-3315`) değişmiyor.
  - Paket 5b'den ve teslim kapısından önce yürürlüğe giriyor.
  - `git grep 0.0.83` ile ölçtüm: anayasada başka hücre yok, kodda yalnızca `browser.py:3` var ve o da 4b'de.
- `2026-12-04-ggi-security-adim4.md` şart 1 ve 2 → plana işlendi:
  - 4b: `wait_for` açıklaması yenileniyor, `isolatedContext` açılmıyor.
  - 4c: üst küme kuralı; `required`, var olan alanlar ve diğer üst düzey anahtarlar birebir karşılaştırılıyor.
  - 4c: üç loopback denemesi kalıcı olarak ekleniyor.
  - 4c: `PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK` imaj ortamında denetleniyor; pod tanımında yokluğu ölçülmüş.
  - Adım 6: sunucu denetimi teslimden önce temiz olmalı, sonuç teslim kaydına yazılır.
  - Karşılanıp karşılanmadığını teslimde doğrularım.
- Adım 4'ün (f9361eff) planladığı yerel denetimin koşulmaması plan sürüm 3'te açıkça yazılmış. TL onayıyla doğrulama adım 6'ya (sunucu) taşınmış; gizlenmiş bir sapma kalmadı.

Anayasa değişikliği incelemesi (§10 maddeleri):
1. Kapı daralması ya da muafiyet: muafiyet süreli, en çok 45 gün. Daraltma zorunlu, uzatma TL kararı. Süresi geçen satırı Trivy ve test ikisi de düşürüyor. Atlatma yolu kalmadı.
2. Çelişki: §8 Trivy satırı (`:607`) değişmiyor. Hücrede yalnızca sürüm ve taban değişiyor. ADR-078'in geri dönüş koşulu korunuyor.
3. §8 ile kod tutarlılığı: hücre 0.0.86 diyor; Dockerfile da f9361eff'te 0.0.86.
4. Yetenek iddiaları: Trivy `ignore.go@v0.75.0` birinci turda doğrulandı.
5. ADR biçimi: ADR-079 ek 1'de karar, gerekçe, reddedilenler ve geri dönüş koşulu var.
6. §17: yeni açık konu yok.

TESLİM NOTLARI (teslimde doğrulanır):
1. Adım 5b, `backend/tests/test_pip_audit_ignore.py`: "daraltmasız satırda `statement`'ta daraltma gerekçesinin yokluğu" ölçülebilir bir işaretle denetlenmeli. Örneğin `statement` sabit bir önekle başlamalı ("Daraltılamaz: …"). Önek ADR-079 ek 1 metnine eklenmez; dosya başlık yorumu ile testte aynı olur. Her denetimin kırmızı örneği olmalı: eksik alan, geçmiş tarih, bugün + 46 gün, öneksiz ve daraltmasız satır.
2. Adım 4b: `tests/modules/harness` altında açıklama uzunluğuna bağlı bir beklenti değişirse yeni değer, yeni metinden birebir türetilmeli. Tavan ya da tolerans yükseltilmez (team-workflow › test beklentisini zayıflatmak yasak). Ölçtüm: `test_context_budget.py` `SCHEMAS`'a bağlı değil; beklenti değişmemeli.
3. Adım 4c, üst küme kuralı: hoş görülen her sunucu alanı çıktıda adıyla yazılmalı. Bizim alanlarımızın iç içe şeması (`items`, `enum`, `additionalProperties`) birebir karşılaştırılmalı. Şema kaydının "README iç içe şemayı göstermez" uyarısı bu denetimle kapanır. Adım 6'da çıkan herhangi bir SAPMA işi durdurur; kural gevşetilerek geçilmez.

ÖNERİLER (karar etkilemez):
- ADR-078 ek 1 metnine TL sözü eklenebilir ("TL (2026-12-04): "Onayla (Önerilen)""). ADR-079 ek 1 bu biçimde.
- Kayıt bu metnin ilk satırıyla başlamalı (`tl_approval.py` ilk iki satırı okur).

Dosyalar: /Users/salihyakici/Documents/hisar/docs/planlar/GGI.md (25d78647), /Users/salihyakici/Documents/hisar/docs/ANAYASA.md (:600, :607), /Users/salihyakici/Documents/hisar/docs/adr/README.md (ADR-078, ADR-079), /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/infra/sandbox/k8s_browser_check.py, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ggi/backend/modules/harness/domain/browser_tools.json
