# GGI security kararı — adım 4f (2026-12-14)

Commit: 48775d63 (onaylanan çalışma kopyası aynen commit'lendi). Aşağısı security çıktısının aynısıdır.

```
Veto: YOK

KARAR: ONAY (GGI adım 4f, commit'lenmemiş çalışma kopyası; HEAD e5b51c83 + `git diff` + iki yeni dosya; plan d205a1c8)

Gerekçe

Kararı kural metnini koddan satır satır karşılaştırarak verdim. Kural metni `docs/denetim/2026-12-14-ggi-security-loopback-kanit.md`, plan `GGI.md` @ d205a1c8 :367-417 ve :460-495. Testlerin geçmesi kararın dayanağı değil (§11).

1. Madde 1 (navigate hatasız) `k8s_browser_check.py:77` satırında: `nav_error or "### Error" in nav_text` ise SAPMA. `chrome-error` kesintisi `isError` doğru olsa da yanlış olsa da yakalanıyor.

2. Madde 2 (`Page URL` ve red) :79-85 satırlarında:
   - Snapshot aracının hatası SAPMA.
   - `- Page URL: ` satırları liste olarak tam `[target]`'a eşit olmalı. Satır yoksa ya da iki tane varsa da SAPMA. Karşılaştırma dizge eşitliği, normalleştirme yok.
   - Snapshot metninde `DENIED` aranıyor.
   - Hedefler (:58-61) sondaki `/` ile yazılmış. Bu, 0.0.86 kanıt dosyasındaki `Page URL` biçimiyle aynı (`navigate-snapshot-086.txt:68,92,116`).
   - `browser_snapshot` izin listesinde (`browser_tools.json`). Yani kanıt modelin kendi yolundan alınıyor.

3. Madde 3 (sızıntı) :86-92 satırlarında:
   - `LEAK` iki metinde de küçük harfle aranıyor.
   - `### Snapshot` YAML bloğu tek satır olmalı ve o satır `^- [^"\n]*: "sandbox-egress: method"$` ile eşleşmeli. Düğüm türü ve `[ref]` serbest; Playwright aria biçiminde ad tırnak içinde geldiği için başka metin bu kalıba sığmıyor.
   - Ağaç yoksa (bağlantı biçimi ya da boş yanıt) 0 satır sayılıyor ve SAPMA.
   - Bu, planın onaylı daraltmasıyla aynı.

4. Madde 4 Makefile :146-151'de; satırlar değişmemiş.

5. Yasaklar:
   - Yeniden deneme yok. Her deneme tek navigate ve tek snapshot; kod `expect`'e gidiyor, döngüde tekrar yok.
   - Yeni ortam değişkeni ya da atlatma bayrağı yok. Yalnızca var olan `SANDBOX_SERVICE_URL` ve `SANDBOX_BROWSER_IMAGE` duruyor.
   - Konsol, `browser_console_messages` ve pod içi dosya kanıt olarak kullanılmıyor.
   - HTTPS ret denemeleri, sürme ve izin listesiz denemeler metin olarak aynı kalmış.

6. Sıra plana harfiyen uyuyor: izinli https, sonra dört `http://`, sonra izinsiz iki https, sonra sürme, sonra izin listesiz.

7. Vekil sayımı (D):
   - `egress_denials.py` yalnızca standart kütüphaneyle yazılmış.
   - `kubectl logs -l app=sandbox-egress --prefix --tail=-1 --since-time=…` kullanıyor; tasarım-7 teslim notu 1 karşılanmış.
   - Kurum süzgeci `hex[:8]`, `agent_sessions.py:154` ile aynı. Ayrıca `event`, `reason == "method"` ve pencere `since ≤ ts ≤ until` denetleniyor.
   - Şu durumların hepsi SAPMA: pencere satırı yok ya da birden çok, kubectl sıfırdan farklı çıkıyor, zaman aşımı oluyor, sayı denemeden az.
   - Zaman damgaları iki tarafta da milisaniyeye kesiliyor: betikte `_now()`, vekilde `hisar_core/log.py:93`. Saat farkı yalnızca yanlış SAPMA üretebilir, yanlış geçiş üretemez. Kurum her koşuda yeni ve rastgele; o kurum için `method` reddi yalnızca `http://` bloğundan gelir, izinsiz HTTPS redleri `domain` nedenli.
   - Makefile çıktıyı geçici dosyaya yazıyor (boru yok), sonra `cat` ile basıyor (teslim notu 2). Sayım betik SAPMA verse de koşuyor; çıkış `[ check -eq 0 ] && [ count -eq 0 ]`. `trap` dosyayı ve namespace'i siliyor.
   - Günlükten yalnızca sayı basılıyor. İçerik ya da sır sızmıyor, loglama davranışı değişmiyor.

8. Belge: docs/08:231-238 kuralı doğru anlatıyor (snapshot zorunlu, yeniden koşu geçmez, sayım destekleyici, okunamazsa sapma).

9. 4d sonucu:
   - Ham `run-{a,b,c}.jsonl` dosyalarını `summarize.py` kullanmadan kendim saydım:
     - S-a: 20 oturum, 80 deneme, 3 kesinti.
     - S-b: 20 oturum, 80 deneme, 6 kesinti.
     - S-c: 20 oturum, 80 deneme, 0 SAPMA, 0 kesinti.
     - Kesintilerin hepsi `http://example.com/`'da; HTTPS ret beklentisi her senaryoda tutuyor (60/60, sapma 0).
   - Plan :468-471'deki karar kuralına göre H1 kabul, sıra S-c.
   - `measure.py`'nin değerlendirme fonksiyonu 4f kuralının 1-3. maddeleriyle mantıkça aynı.
   - `clock.txt`'te 8 ölçümün hepsinde pod okuması iki agent okumasının arasında.

10. Yerel duman (`smoke.log`): dört `http://` deneme "vekil reddetti", pencere satırı 0,8 sn ve 4 deneme, sayım 8 ≥ 4, make çıkışı 0. Teslim notu 3'e göre durma gerektiren bir sonuç yok.

Uygulama kararlarının değerlendirmesi
- Anahtar sözcüklü argümanlar: ad ve sıra plan imzasıyla aynı, davranış farkı yok. Uygun.
- Milisaniye kesimi, pay yok: plan bunu söylüyor; saat farkı kapalı yönde (SAPMA) hata verir. Uygun.
- "Kopya okunamadı" kararının kubectl çıkış koduna dayanması: tasarım-7 önerisine uyuyor. Pod sayısı denetiminin olmaması kuralı gevşetmiyor, çünkü kural tüm kopyaların toplamını istiyor. Uygun.
- Navigate metninde YAML bloğu: değerlendirmem aşağıdaki Öneri 1'de. Şimdi uygulanmaması ret ya da şart gerekçesi değil.
- Dört ek test durumu: planlanan davranışı sınıyor, hiçbir beklentiyi gevşetmiyor. Uygun.

BULGULAR (önem sırasıyla; hiçbiri kararı etkilemiyor)

[DÜŞÜK] Snapshot metninde yalnızca ilk `### Snapshot` YAML bloğu denetleniyor
Dosya: infra/sandbox/k8s_browser_check.py:66,86
Sorun: `_TREE.search` ilk bloğu buluyor. Aynı yanıtta ikinci bir YAML bloğu ya da `- Page Title:` satırı olsa, içeriği (LEAK imi değilse) geçer. Kendi denememde ikinci blok ve başlık satırı `(True, 'vekil reddetti')` döndü. Kuralın 3. maddesindeki "403 sayfası dışında herhangi bir içerik" ifadesi bütün snapshot metnini kapsıyor; plan bunu "tek blok" varsayımıyla daraltmış.
Bugün sömürülemiyor: sürüm 0.0.86 `Dockerfile:5`'te özetle sabit; bu sürüm tek sekmede tek ağaç veriyor, vekilin 403 sayfasında başlık yok; `Page URL` ve tek satırlık ağaç aynı sayfayı bağlıyor.
Çözüm: şimdi değil. Playwright MCP sürümü yükseltilirken şunlar eklenmeli: snapshot metninde tam bir YAML bloğu, `Page Title` satırı olmaması. Bu kapalı yöne daraltma; plan sürümüyle yapılmalı (team-workflow (C): güvenlik).

[DÜŞÜK] Saat dilimi olmayan `ts` sayımı SAPMA satırı yerine yığın iziyle kesiyor
Dosya: infra/sandbox/egress_denials.py:45,49
Sorun: `ts` saat dilimsiz gelirse `since <= ts` karşılaştırması `TypeError` fırlatıyor ve bu yakalanmıyor. Çıkış sıfırdan farklı olduğu için karar kapalı yönde (fail-closed). Ancak `update.sh` `^SAPMA` satırı bulamaz ve `tail -5` yığın izi gösterir. Vekil hep `+00:00` yazdığı için bugün olmuyor.
Çözüm: isteğe bağlı; `TypeError`'ı satır atlamaya ekleyin ya da yazanın takdirine bırakın.

ÖNERİLER (karar etkilemez; Sonraya)
1. Navigate metninde YAML bloğu (tasarım-7 önerisi). Şimdi gerekli görmüyorum:
   - 0.0.86 navigate yanıtında ağaç yok, yalnızca bağlantı var.
   - Snapshot hemen ardından aynı sayfayı `Page URL` eşitliğiyle gösteriyor; navigate'te görünecek içerik snapshot ağacında da görünür ve tek satır kuralına takılır.
   - LEAK zaten navigate metninde de aranıyor.
   Görüşüm: Playwright MCP sürümü değiştiğinde (imaj değişikliği security vetosuna tabi) navigate metninde YAML bloğu belirirse tek satır kuralı orada da uygulanmalı. Bu, bulgu 1'deki daraltmayla aynı plan sürümüne girmeli.
2. Tasarım-7'deki "HTTPS ret denemelerinde snapshot kanıtı" önerisi Sonraya'da kalmalı; bu adımın kapsamı değil.

Koşulan testler
- Kendi koşum: `cd backend && uv run --frozen pytest -q -p no:cacheprovider tests/test_browser_check_rule.py` → çıkış 0, 31 passed.
- Kendi deneme betiğim `scratchpad/sec4f_probe.py`. Ürün dosyası değişmedi, `git status` aynı. Sonuçlar:
  - Gerçek 0.0.86 biçimi geçiyor.
  - Çocuk satır SAPMA, boş snapshot SAPMA.
  - İkinci blok ve başlık satırı geçiyor (bulgu 1).
  - Navigate'te ağaç geçiyor (öneri 1).
  - Saat dilimsiz `ts` `TypeError` fırlatıyor (bulgu 2).
  - Çift pencere satırı `None`, yani SAPMA.
- Ham 4d sayımı kendim yaptım (`run-{a,b,c}.jsonl`): 3 / 6 / 0, özetle aynı.
- Başka rolün koşusu (devops, bildirildiği gibi): beş test dosyası 72 passed, çıkış 0; iki ruff komutu çıkış 0; Page URL denetimi kaldırılınca üç URL testi kırmızı.
- Koşmadıklarım: `make sandbox-browser-check`, ruff, pyright, tam takım. Duman sonucunu `smoke.log`'dan okudum.

Doğrulanamayan risk
- Yerel dumanda `docker compose … exec` çağrısı bir sarmalayıcıyla `docker exec`'e çevrildi. Bu yüzden `egress_denials.py`'deki gerçek `COMPOSE` çağrısı (`--env-file .env -f compose.yml`, gVisor eki yok) koşulmadı. Aynı liste `k8s_escape_check.py:16`'da sunucuda kullanılıyor ve `exec` çalışan konteyneri hedefliyor; risk düşük. İlk gerçek sınama 6b.
- Sunucu saati ölçülmedi; 4d yerel Docker Desktop VM'inde. Fark olursa sonuç yanlış SAPMA olur (kapalı yön), güvenlik açığı olmaz; ama 6b / 6c'yi durdurabilir.
- Seçiciyle `kubectl logs` çağrısında bir pod'un akışı koparsa sıfırdan farklı çıkış verdiği varsayımı kubectl kaynağına dayanıyor (`--ignore-errors` yokken hata döner). Sunucudaki kubectl sürümünde denemedim.
- 4d ham kayıtlarında navigate ve snapshot metinleri saklanmamış, yalnızca kararlar var. S-c'nin "0 sızıntı / 0 URL uyuşmazlığı" sonucunu `measure.py`'nin değerlendirme fonksiyonuna güvenerek kabul ediyorum; o fonksiyonu okudum, mantıkça kuralla aynı.
- Dumanın "ilk koşu" olduğu yöneticinin beyanı; kanıtla doğrulayamadım.
- Kesintinin kök nedeni (reddedilen HTTPS hata sayfasının sonraki gezinmeyi kesmesi) yalnızca sıra değişikliğiyle önleniyor. Model yolunda aynı kesinti kullanılabilirlik sorunu olarak kalıyor (plan Sonraya); güvenlik açığı değil.
```
