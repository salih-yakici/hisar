# GGI tasarım kapısı — 8. tur (2026-12-14)

PLAN SÜRÜMÜ: `426c539b86ea79b906ba96050704ee3d5c32bbb7` — `docs/planlar/GGI.md` (sürüm 8)
KARAR: ŞARTLI UYGUN
ÖZET: Sürüm 8, teslim-2'nin bulgu 1 (a)(i) ve (b) şartlarını ve TL'nin 4g kararını içeriyor. 4g teslim-2'deki düzeltmeyle ve emsalle aynı, test planı §9'a uygun, gevşeme yok. Tek (C) sorunu 6c'de: eklenen koşul 2 ("sunucudaki ilk tam koşu esastır, tam çıktı tek koşudan") ile değişmeyen 6c metni ("TL `update.sh` koşar, ardından `make sandbox-check` ve `make sandbox-browser-check`") birbiriyle çelişiyor. `update.sh` denetimleri kendisi koştuğu için sunucudaki "ilk tam koşu"nun hangisi olduğu belirsiz. Teslim-2'yi düşüren belirsizliğin aynısı bu; 6c birleştirmeden sonra yapıldığı için teslim notuyla kapatılamaz.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 › Kurallar (kabul ölçütü ve kapı istisna dışı); ADR-102 madde 2 (C) "kabul ölçütü", "veto alanında ölçüm tabanı"; team-workflow › "tür belirsizse (C)"] docs/planlar/GGI.md@426c539b:581-582, :585, :594 — 6c'de "ilk tam koşu" iki farklı koşuyu gösterebiliyor.
   - Kanıt:
     - :581-582 "TL `update.sh` koşar, ardından `make sandbox-check` ve `make sandbox-browser-check` (gVisor) … İlk tam koşu esastır (6b kuralı)."
     - `infra/host/update.sh:229-249`: `run_check` iki hedefi `make "$2" >"$log" 2>&1` ile kendisi tam olarak koşar (`SANDBOX_ENABLED` açıksa ve `should_run "$PLAN_APP"` doğruysa; `BROWSER_ENABLED=true` ise tarayıcıyı da). Tam çıktı `/tmp/hisar-<hedef>-$STAMP.log`'a gider. Başarısız olursa yalnızca UYARI verir.
     - Bu dalda `infra/sandbox/` değişti; `infra/host/affected.py:26` bu yolu `app` sayıyor. Yani birleştirmeden sonraki `update.sh` denetimleri büyük olasılıkla kendiliğinden koşacak.
     - :594 koşul 2 (security-6b harfiyen): "sunucudaki ilk tam koşu esastır. Kayda ilk tam koşunun tam çıktısı tek koşudan girer".
     - :585 kayda "TL'nin koşu çıktısı"nı istiyor. Bu, `update.sh`'nin `/tmp` günlüğünü değil, sonraki elle koşuyu işaret ediyor.
   - Sonuç: `update.sh` koşusu SAPMA (UYARI) verir, ardından elle koşu temiz çıkarsa plan metni iki biçimde okunabilir. Bu, teslim-2 bulgu 1'deki Koşu 1 / Koşu 2 durumunun sunucudaki karşılığıdır. Koşul 1 harfiyen yazılmış ("herhangi bir SAPMA"), ama hangi koşunun esas olduğu, yani kayda ve kabul ölçütüne hangisinin gireceği belirsiz.
   - Düzeltme (plan sürüm 9, yalnızca 6c metni):
     - `update.sh` hedefi koştuysa sunucudaki ilk tam koşu odur. Tam çıktısı `/tmp/hisar-<hedef>-<STAMP>.log`'dan, değiştirilmeden kayda girer.
     - Elle koşu (`make sandbox-check` / `make sandbox-browser-check`) yalnızca `update.sh` o hedefi atladıysa ilk tam koşudur. Atlama nedenleri: kapalı, "değişmedi" ya da `BROWSER_ENABLED=false`.
     - `update.sh` koşusu SAPMA verdiyse yeniden koşu yapılmaz; koşul 1 uygulanır.
     - :585'teki "TL'nin koşu çıktısı" bu tanıma bağlanır.
     - Bu sürümde kod ya da test değişmez; security-6b koşulları harfiyen kalır.
2. [ANAYASA §10 › Kurallar; ADR-102 madde 2 (C) "kabul ölçütü"] docs/planlar/GGI.md@426c539b:84, :535-537, :549-550 — 6b'deki esas koşunun sınırı tek anlamlı değil.
   - Kanıt:
     - Kabul ölçütü (:84) "4g'den sonraki ilk tam koşuda temiz" diyor.
     - 4g (:535-537) bir yerel duman istiyor: `make sandbox-browser-check COMPOSE="…"` tam bir koşudur, 4g kodunu taşır, sonucu iletide yazılır.
     - 6b (:549-550): "Önkoşul: 4g commit'i ve security-4g kaydı … Koşudan önce başka tam koşu yapılmaz."
     - Duman da 6b koşusundan önce yapılan bir tam koşu. "4g'den sonra" 4g kodu mu, 4g commit'i mi, belli değil.
     - Sürüm 7'de bu aynı sınır 4f için "4f commit'inden sonra" diye açıkça yazılmıştı (d205a1c8:491, :499).
   - Düzeltme: kabul ölçütü ve 6b'de "4g commit'inden ve security-4g kaydından sonraki ilk tam koşu" yazılır. "Koşudan önce başka tam koşu yapılmaz" cümlesi "4g commit'inden sonra 6b koşusundan önce başka tam koşu yapılmaz; 4g dumanı commit'ten öncedir" biçimini alır. Bulgu 1 ile aynı sürümde yapılır.

Şartların durumu (önceki kayıt 2026-12-14-ggi-teslim-2.md, ŞARTLI UYGUN):
- Bulgu 1 (a)(i) (4g + "4g'den sonraki ilk tam koşu" + tam çıktı yeni kayda): karşılandı.
  - Neden: 4g (:525-545), 6b (:546-555), kabul ölçütü (:82-85) ve Doğrulama yazılı. 4g'nin TL kaydıyla (`2026-12-14-tl-karar-GGI-4g.md`) ve teslim-2'nin düzeltme metniyle aynı; `k8s_escape_check.py:16` önerisi de alınmış.
  - Ayrıca: tek koşudan tam çıktı, ayrı kayıt (`ggi-tarayici-denetimi-2`) ve "başka koşudan satır alınmaz" yazılı. Önceki kayıt değişmiyor.
  - Kalan: sınır tanımı bulgu 2'de.
- Bulgu 1 (b) (6c'ye security-6b koşul 1–2): metin olarak karşılandı.
  - Koşul 1: liste (loopback, düz HTTP, izinsiz alan adı, özel adres, imaj ortamı, okunamayan sayım), "aynı oturumda", `BROWSER_ENABLED=false` / `SANDBOX_ENABLED=false`, `make up-app`, "düzeltme kapısı beklenmez" ve §15.27 security-6b ile kelimesi kelimesine aynı.
  - "Tarayıcı kısmı yalnızca açıksa işler" security'nin "Koşul 1 yalnızca açıksa işler" cümlesiyle aynı. Sandbox kısmını koşulsuz bırakıyor, yani daha dar ve gevşeme değil.
  - Koşul 2: kalem listesi aynı. Ancak 6c'nin geri kalanıyla çelişiyor (bulgu 1).
- Bulgu 2 (c8f64da6 (B) kaydı): karşılandı. `docs/denetim/2026-12-14-tl-karar-GGI-4g.md` madde 3; commit değişmedi.

Doğrulanan, sorun bulunmayan:
- **TL onayı:**
  - 426c539b iletisinde `TL onayı: 2026-12-14 — "Küçük düzeltme + yeniden koşu (Önerilen)"` satırı var.
  - Plan onayı ayrıca `2026-12-14-tl-karar-GGI-s8.md`'de, aynı SHA ile.
  - Kapsamdaki fark yalnızca `docs/planlar/GGI.md` (148+ / 50-).
- **§6 (COMPOSE ortam değişkeniyle geçiyor):**
  - Emsal ölçüldü: `infra/openbao/bao_admin.py:119,195,629,688`, `infra/totp_code.py:126` ve ayrıca `backend/tests/live/conftest.py:74` aynı satırı kullanıyor: `shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))`.
  - Makefile tarafında emsal `infra/Makefile:38,70,124` (`COMPOSE="$(COMPOSE)"`).
  - Varsayılan dizginin `shlex.split` sonucu, bugünkü sabit liste ile (`egress_denials.py:21`, `k8s_escape_check.py:16`) birebir aynı.
  - (b), (c) ve (d) seçeneklerinin reddi doğru: betikler `python3 sandbox/<betik>.py` ile koşuyor ve `infra/` kökünden içe aktarma yolları yok.
- **Kapalı yön ve gevşeme:**
  - Okuma başarısız olursa yine SAPMA (`egress_denials.py:79-81`); security-4g bunu açıkça denetleyecek.
  - Kural, sayım, deneme listesi ve çıkış kodları değişmiyor.
  - 6b daha sıkı: TL terminali, `.env` bağı yok, yeniden koşu yok.
  - Durma kuralı aynı ("iş durur, düzeltme yeni plan sürümüyle"). Gevşeme bulmadım.
- **Test planı (§9):**
  - Birim test, `importlib` deseni (`test_browser_check_rule.py:16-21`, depoda yaygın).
  - Her betik için `COMPOSE` verili ve verilmemiş iki durum var; dış süreç sınırında sahte koşucu kullanılıyor, iç fonksiyon mock'lanmıyor; elle kırmızı deneme var.
  - İki betik de içe aktarılınca yan etkisiz (`egress_denials.py:88`, `k8s_escape_check.py:257`). `k8s_escape_check.py:22`'deki modül düzeyi `sys.argv` okuması pytest altında zararsız.
  - E2E yok. Kod değiştiği için tam koşu teslimden önce yeniden yapılacak.
- **Etki haritası (§10):**
  - Planın iki `git grep`'ini yeniden koştum. Davranışı değişen tüketiciler (`Makefile:158,172`, iki belge dizgesi) ve değişmeyenler (`update.sh:245,247`, `docs/08:237,256`, `affected.py:26`, `test_browser_check_rule.py`) planda.
  - `restart_drill.py:19` gerekçeyle Sonraya'da.
  - Kalıcı ad ya da başka sahipli tüketici yok.
- **Kural kapsamı:** değişmiyor (§ ADR / kural: "Sürüm 8: yok").

TESLİM NOTLARI: yok (ŞARTLI UYGUN)

ÖNERİLER (karar etkilemez):
- Sürüm 8 grep'i hedef adını anan şu satırları da döndürüyor; etki haritasındaki "Değişmez" listesine tek cümleyle eklenebilir (hedef adı, ne denetlediği ve çıkış sözleşmesi aynı):
  - `docs/16-uretim-gecisi.md:21,126,199,203`
  - `infra/.env.example:168`
  - `infra/host/update.sh:99`
  - `infra/scripts/sandbox-init.sh:38`
  - `.claude/agents/devops.md:178`
  - ANAYASA:1092 ve ADR satırları (tarihsel)
- Yeni test `sys.modules["egress_denials"]`'ı `test_browser_check_rule.py` ile aynı adla yüklerse, sıra bağımlılığı olmadığını iki dosya birlikte koşulduğunda gösterin (planın koşu komutu zaten ikisini birlikte koşuyor).

Koşulan testler: koşulmadı (tasarım kapısı, plan incelemesi). Ölçümler:
- `git diff d205a1c8 426c539b -- docs/planlar/GGI.md`
- `git grep -n "egress_denials\|k8s_escape_check\|sandbox-check\b" -- . ':!docs/planlar' ':!docs/denetim' ':!evals/reports'`
- `git grep -n 'COMPOSE' -- 'infra/**/*.py' infra/Makefile`
- `infra/host/update.sh:225-250` ve iki betiğin kaynağının okunması

Doğrulanamayan risk:
- Sunucuda `should_run "$PLAN_APP"` sonucu ve `BROWSER_ENABLED` değeri bilinmiyor, bu yüzden `update.sh` denetimlerinin 6c'de kendiliğinden koşup koşmayacağını kesin söyleyemem. Bulgu 1'in düzeltmesi iki durumu da kapsamalı.
