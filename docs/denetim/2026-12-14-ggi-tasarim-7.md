# GGI tasarım kapısı — 7. tur (2026-12-14)

PLAN SÜRÜMÜ: `d205a1c8` — `docs/planlar/GGI.md` (sürüm 7)
KARAR: UYGUN
ÖZET: Sürüm 7, 6. turun iki şartını karşılıyor: 6b çıktısı, security kararı ve 6c sonucu artık ayrı kayıtlara giriyor. Security kural metni plana harfiyen aktarılmış. Uygulama maddeleri kuralı hiçbir yerde gevşetmiyor, yalnızca daraltıyor. Yeni `egress_denials.py` gerekli: sayım ana makinede kubectl ile yapılmak zorunda, agent-service'te yapılamaz. Deneme sırasının değişmesi güvenliği zayıflatmıyor: kesinti yine SAPMA sayılıyor ve yeniden deneme yok. `snapshot.mode` reddedilmiş. Etki haritası tam. ADR-102 madde 5 için TL "devam" kararı kayıtlı. Bulunan eksiklerin üçü de (A) türünde, teslim notu olarak yazıldı.

BULGULAR (önem sırasıyla): yok (aşağıdaki teslim notları ADR-102 madde 2 (A) türündedir).

Doğrulananlar:
- **Kapsam:** `git diff 138d25bb d205a1c8 -- docs/planlar/GGI.md` okundu. `git diff d205a1c8 HEAD` yalnızca `docs/denetim/2026-12-14-tl-karar-GGI-s7.md`'yi ekliyor; plan değişmemiş.
- **TL onayı:** plan commit'inde satır var ("Derle + seçenekleri araştır (Önerilen)"). Sürüm 7 onayı a4d3eca5'teki `2026-12-14-tl-karar-GGI-s7.md` kaydında: "Onaylı, devam (Önerilen)". Bu, K5 devam, K6 ve K7'yi kapsıyor; sürüm 6'daki 138d25bb / 77219629 emsaliyle aynı biçim.
- **Kural metni:** plan :370-376 ile `2026-12-14-ggi-security-loopback-kanit.md`'deki alıntı blok karşılaştırıldı; `diff` boş, metin aynı.
- **Uygulama maddeleri (:378-417):**
  - Madde 1'e `### Error` denetimi eklenmiş.
  - Madde 2 araç hatası, tam `Page URL` eşitliği (normalleştirme yok) ve snapshot'ta `DENIED` istiyor.
  - Madde 3 `LEAK`'i iki metinde arıyor; ayrıca ağaç tek satır ve tek metin olmalı.
  - Vekil sayımı okunamazsa SAPMA veriyor; pencereye pay eklenmiyor.
  - Yasaklar konmuş: yeniden deneme yok, atlatma bayrağı yok, konsol, `kubectl exec` ve `browser_console_messages` kanıt sayılmıyor.
  - Gevşetme yok.
- **Kanıt dosyası:** `scratchpad/ggi-diag/navigate-snapshot-086.txt`'de navigate yanıtında sayfa ağacı yok, yalnızca `[Snapshot](…yml)` bağlantısı var. `browser_snapshot` yanıtında `Page URL: <hedef>/` ve tek satır `"sandbox-egress: method"` görünüyor. Plandaki iddia tutuyor.
- **Kod atıfları:**
  - `k8s_browser_check.py:133-140`: `err` yok sayılıyor, `DENIED` navigate metninde aranıyor.
  - `egress_proxy.py:67-68`: CONNECT olmayan istek çözümsüz olarak `method` ile reddediliyor.
  - `agent_sessions.py:154`: `hex[:8]`.
  - `browser_tools.py:21-24`: model yolu.
  - `infra/Makefile:145-154`, `:146-151` (madde 4).
  - `egress-086.txt`: satırlar JSON; `ts`, `event`, `reason`, `tenant_hint` alanları var.
  - Hepsi tutuyor.
- **§6, `egress_denials.py`:**
  - Betik agent-service'te stdin'den koşuyor; orada kubectl ve küme erişimi yok, olmamalı da.
  - Sayım ana makinede koşmak zorunda. Yalnızca standart kütüphane kullanıyor; `k8s_escape_check.py` emsaline uyuyor.
  - Saf sayım fonksiyonu test edilebilir; satır içi Makefile Python'u test edilemezdi.
  - Loki küme pod günlüğünü toplamıyor (planın ölçümü).
  - Gerekli, fazladan soyutlama yok.
- **§1.1:**
  - `snapshot.mode: explicit` yama olarak reddedilmiş (:229, :269).
  - Birincil kaynak: Playwright MCP README (main) `snapshot.mode` için yalnızca `'full' | 'none'` belgeliyor, `--output-mode` geçmiyor.
  - Varsayılan `full` iken 0.0.86 navigate yanıtı bağlantı veriyor (kanıt dosyası). Belgeli ayarla satır içi ağaç alınamıyor; seçilen A yolu modelin kendi yolu.
- **Kesinti ve deneme sırası:**
  - Kural kesintiyi yine SAPMA sayıyor (madde 1, test durumu :409-410); yeniden deneme yok.
  - 4d karar kuralı (:468-471) TL s7 kaydıyla aynı: tek kesinti, URL uyuşmazlığı ya da sızıntıda dur.
  - HTTPS ret denemelerinin denetimi değişmiyor. Sıra değişikliği kanıt koşulunu düşürmüyor.
  - Modelin yolundaki kullanılabilirlik etkisi Sonraya'da.
  - Yama değil: kanıt bastırılmıyor, yalnızca deneme bağımsızlığı sağlanıyor.
- **Test ve sahiplik:**
  - Test `importlib` ile yükleniyor; emsal `test_update_plan.py:17-20` ve `test_gpu_targets.py:12` gerçek.
  - `mcp==1.30.0` ve `httpx` backend bağımlılığı.
  - 4e içe aktarmayı yan etkisiz yapıyor.
  - Adlar İngilizce; `test_english_code.py` infra Python dosyalarını da tarıyor.
  - Test dosyası test-engineer yolunda; değişikliği yapan devops yazıyor (team-workflow › Testi kim yazar).
  - security vetosu 4f'te commit başına, ayrı kayıtta.
- **Etki haritası (:277-297):** `git grep -n "sandbox-browser-check\|sandbox-egress: method\|k8s_browser_check\|egress_denials\|test_browser_check_rule"` kendim koştum. Çıkan tüketicilerin hepsi haritada: `Makefile:145,154`, `update.sh:247`, `docs/08:231-233`, `docs/16:126`, `sov-bt.md:78`, `.env.example:172`, `2026-10-tarama.md:108`, `browser.py:4`.
  - `infra/host/affected.py`: `infra/Makefile` IGNORED, `infra/sandbox/` APP; değişmesi gerekmiyor.
  - `test_agent_docs.py:508` hedef adına bakıyor; hedef adı değişmiyor.
  - 4e ayrı ve davranışsız bir adım (§4.2.12).

Şartların durumu (önceki kayıt `2026-12-14-ggi-tasarim-6.md`, ŞARTLI UYGUN):
- **Bulgu 1 (6c sonucu teslim kaydına "ek satır" olamaz) → karşılandı.** Kayıt `docs/denetim/<tarih>-ggi-sunucu-dogrulama.md`; atıf veren yerler:
  - :86-87 (kabul ölçütü)
  - :100 (sayfa 1 tablosu)
  - :526-528 (6c; "Teslim kaydı değişmez")
- **Bulgu 2 (6b çıktısı ve security kararı) → karşılandı.** Kayıtlar `<tarih>-ggi-tarayici-denetimi.md` (:501-508) ve `<tarih>-ggi-security-6b.md` (:510). Teslim 2. tur bu ikisine ve `ggi-security-4f`'e atıf veriyor (:514, :561). Plan metninde "teslim kaydına" ifadesi yalnızca tarihçe tablolarında kalmış (:596, :603).
- **Öneriler:**
  - `.env` gerekçesi → karşılandı (:204-210).
  - `SANDBOX_BROWSER_IMAGE` `grep -c` denetimine eklendi → karşılandı (:517-521).
  - ADR-102 madde 5 → K5 soruldu; TL "devam" (s7 kaydı).

TESLİM NOTLARI (teslimde doğrulanır):
1. **`infra/sandbox/egress_denials.py` (4f) — `kubectl logs` komutuna `--tail=-1` eklenmeli.**
   - Plan komutu (:400-401) `-l app=sandbox-egress --since-time=…` ama `--tail` vermiyor.
   - Seçiciyle çağrıldığında kubectl `--tail` verilmemişse pod başına son 10 satırı döndürüyor (kubectl `pkg/cmd/logs/logs.go` `ToLogOptions`: `len(o.Selector) > 0 && o.Tail == -1 && !o.TailSpecified` → `selectorTail = 10`). `--since-time` bunu kaldırmıyor.
   - Yeni sırada `http://` bloğundan sonra iki HTTPS reddi geliyor. Sunucuda başka kiracıların trafiği ve `auth` redleri de var (`egress-086.txt`). Pencere satırları kesilir, sayım eksik çıkar ve özellikle 6c'de yanlış SAPMA verir.
   - Karşılayan adım: 4f; komut iletide görünür.
2. **`infra/Makefile:145-154` (4f) — betik çıktısı aynı koşuda stdout'a basılmalı.** Betik çıktısı geçici dosyaya yazılıyor (:397-398). Dosya içeriği çıkış kodu kaybolmadan stdout'a da basılmalı. Yoksa `update.sh` `run_check` günlüğünde ve 6b / 6c kayıtlarında beklenen satırlar (:501-508, :526) bulunmaz. Karşılayan adım: 4f; yerel duman çıktısı iletide.
3. **4f yerel duman (:491) — SAPMA kararsızlık bulgusudur.**
   - Kesinti, `Page URL` uyuşmazlığı, sızıntı ya da eksik sayım çıkarsa bu, security kuralındaki "kararsızlık ayrı bulgu" ve TL s7 kaydındaki "tek kesinti, URL uyuşmazlığı ya da sızıntı → iş durur" kapsamındadır.
   - İş durur; 6b'nin temiz çıkması dumanı geçersiz kılmaz.
   - Uygulama hatası düzeltilip yeniden koşulduysa iletide gerekçesiyle yazılır.
   - Karşılayan adım: 4f iletisi ve security'nin 4f kaydı.

ÖNERİLER (karar etkilemez):
- **Navigate metninde YAML bloğu:** madde 3'ün "403 sayfası dışında içerik" koşulu yalnızca snapshot'taki YAML bloğunda uygulanıyor. 0.0.86'da navigate metninde ağaç yok (kanıt dosyası). Snapshot aynı sayfayı gösterdiği için bugün açık yok. Ancak sürüm yükselişine karşı navigate metninde YAML bloğu belirirse aynı tek satır kuralı uygulanabilir; security 4f'te değerlendirebilir.
- **Kopya okunamadı kararı:** `egress_denials.py`'de "bir kopya okunamadı" kararı kubectl'in çıkış koduna ya da hata çıktısına dayanmalı, önekin yokluğuna değil. Bir kopyaya hiç red düşmemesi olağan dağılımda mümkün (2/6, 3/5 ölçüldü).
- **4e'de `_job()`:** `_job()` içinde `asyncio.run` var. Bu çağrı async `main()`'in içine değil, eşzamanlı `__main__` girişine taşınmalı; yoksa çalışan döngüde hata verir.
- **HTTPS ret denemeleri:** mevcut 4c denetimi her araç hatasını "reddedildi" sayıyor; kesinti de buna dahil. Kapsam dışı; Sonraya'ya snapshot kanıtıyla eşitleme maddesi olarak eklenebilir.

Koşulan testler: koşulmadı. Bu bir tasarım kapısı; ölçüm `git show`, `git diff`, `git grep`, kanıt dosyalarının okunması ve birincil kaynaklarla yapıldı (kubectl logs.go, Playwright MCP README).
Doğrulanamayan risk: H1 (kesintinin nedeni) bu turda ölçülmedi; 4d'ye bağlı ve durma kuralı planda.
