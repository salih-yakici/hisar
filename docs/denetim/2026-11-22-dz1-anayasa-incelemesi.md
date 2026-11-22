# Anayasa incelemesi — DZ1 adım 1 (5e4adba5)

Tarih: 2026-11-22

PLAN SÜRÜMÜ: `79058e880061450259636ff79dd05f1a8c1533f7` — `docs/planlar/DZ1.md` (sürüm 4, tasarım kapısı UYGUN: `docs/denetim/2026-11-22-dz1-v4-tasarim.md`), §A1–A5. İncelenen değişiklikler: `5e4adba5` (anayasa, ADR, CLAUDE.md ve belgeler) ve `2f2776af` (A1 betiği: `.github/scripts/tl_approval.py`, `backend/tests/test_tl_approval_check.py`, `.github/workflows/ci.yml`). Commit iletisinde şu satır var: `TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."`.

KARAR: **ŞARTLI UYGUN**

ÖZET: Planın A1–A5 kalemleri yapılmış ve kapsam planla aynı. Sürümler, modül sayısı, süreçler ve eklenen 8 alarm gerçekle tutuyor. Betik §10 metnine uyuyor; testleri yeşil. Üç sorun var:
- Yazım muafiyeti artık bir kapı atlatma yolu açıyor: bir denetmen kaydının `KARAR` satırı TL onayı olmadan değiştirilebiliyor.
- Yeni §15.31, §1.1'deki geçiş kodu koşullarını tam karşılamıyor.
- §10'daki "commit'ten önce teslim kapısı" sırası, CI'ın kabul ettiği uygulamayla çelişiyor; bu açık konu §17'de yazılı değil.

Anayasa değişikliği TL onaylı commit'le zaten yürürlükte (§10). Şartlar TL onaylı bir düzeltme commit'iyle karşılanmalı, ardından yeniden inceleme yapılmalı.

## BULGULAR (önem sırasıyla)

1. **[ANAYASA §10 › Otomatik denetim, Kayıt; inceleme maddesi 1: kapı atlatma yolu] `.github/scripts/tl_approval.py` (`NEVER_EXEMPT`, `_typo_only`, `problem`)** — Yazım muafiyeti `docs/denetim/` ve `docs/adr/` altındaki Markdown dosyalarına TL onayı olmadan da işliyor. Betik kaydın içeriğini, atıf yapan commit'teki hâliyle (`git show <commit>:<kayıt>`) okuyor. Bu yüzden şu yol açık: `UYGUN DEĞİL` kaydının `KARAR` satırı yalnızca `Kapı muafı: yazım` satırıyla `UYGUN`a çevrilir, ardından gelen kod commit'i CI'dan geçer. `docs/denetim/README.md` kaydın değiştirilmeyeceğini söylüyor, ama betik bunu denetlemiyor.
   - **Kanıt:** `problem('düzeltme\n\nKapı muafı: yazım', ['docs/denetim/2026-11-22-dz2-tasarim.md'], 'HEAD')` → `None`. `docs/adr/README.md` için de `None`. `docs/denetim/2026-11-22-dz2-tasarim.md:7` satırı bugün `KARAR: **UYGUN DEĞİL**`.
   - **Düzeltme:**
     - (a) `NEVER_EXEMPT`'e `docs/adr/` ve `docs/denetim/` eklenir. §10'daki "(anayasa ve planlar hariç)" ifadesi "(anayasa, ADR, plan ve kayıtlar hariç)" olur.
     - (b) `_one_record`, kaydın eklendiği commit'ten bu yana değişmediğini denetler. Örneğin `git log --format=%H <commit> -- <kayıt>` tek commit döndürmeli; kayıt değiştiyse karar düşmüş sayılır.
     - (c) Her iki dal için birim testi yazılır.
     - (d) §10 metni ve `docs/denetim/README.md` bu denetimi anlatır.

2. **[ANAYASA §1.1 (geçiş kodu koşulu), §15.31, §7.16] `docs/ANAYASA.md` §15.31; `backend/hisar_core/crypto.py:89-97`** — §1.1'e göre geçiş kodunun yama sayılmaması için §15'te "aşaması, kaldırma koşulu" yazılı olmalı ve yeni kullanım yasaklanmalı. §15.31'de üç eksik var:
   - **Aşama yok.** Kaldırma koşulu ("testler ve CI kasayla koşabildiğinde") hiçbir plana ya da aşamaya bağlı değil, yani süresiz.
   - **"Yeni kullanım yasak" kendi içinde çelişiyor.** Testlerin hepsi `make_crypto` üzerinden `LocalCrypto`'yu kullanıyor (testlerde 25 atıf) ve şifreleme isteyen her yeni test de onu kullanmak zorunda.
   - **"Yalnızca yerel test ve CI" bugün mekanizmaya bağlı değil.** `make_crypto`, ortam ne olursa olsun kasa yapılandırılmamışsa `LocalCrypto`'ya sessizce düşüyor. Zorunluluk DZ3 A5'te geliyor (`docs/planlar/DZ3.md:83-86`), ama §15.31 bunu anmıyor.
   - Ayrıca §7.16 hâlâ "Geçiş §15.28" diyor. §15.28 kapandı; geçiş artık §15.31'de.
   - **Düzeltme:** TL iki yoldan birini seçer.
     - (i) **Geçiş kodu olarak kalır.** §15.31'e aşama yazılır: "zorunluluk DZ3 A5: gevşek olmayan ortamda kasa yoksa açılış hatası". "Yeni kullanım" açıkça tanımlanır: yeni üretim çağıranı ya da yeni ortam anahtarı yasak; testler `make_crypto` üzerinden kullanmayı sürdürür. Kaldırma koşulu bir plana ya da aşamaya bağlanır.
     - (ii) **Sınıf yanlışsa düzeltilir.** `LocalCrypto`, `Crypto` portunun kalıcı test bağdaştırıcısıysa geçiş kodu değildir. DZ3 A5 korumasıyla üretim yolundan çıkar, §15.31 silinir, §8 satırı buna göre yazılır.
     - Her iki yolda da §7.16 "Geçiş §15.28 (kapandı); yerel yedek §15.31" olur.

3. **[ANAYASA §10 sıra 8–9 ↔ uygulama; inceleme maddesi 6: §17] `docs/ANAYASA.md` §10 kod bloğu** — 8. adım "Teslim kapısı → aşama sonunda, commit'ten önce", 9. adım "TL onayı → commit / push" diyor. Bugünkü uygulamada ise adım commit'leri teslim kapısından önce `main`'e giriyor (`5e4adba5`, `2f2776af`, `2a47f6ab`, `84e4483e`). CI bunları yalnızca tasarım kaydıyla kabul ediyor. Plan bunu A1'de "Açık nokta (TL'ye raporda)" olarak bırakmış, ama anayasada kayıt yok. Bugün yazılı kural ile CI'ın zorladığı kural ayrışıyor.
   - **Düzeltme:** TL karar verene kadar §17'ye bir satır eklenir: "aşama içi adım commit'lerinin teslim kapısından önce `main`'e girmesi; push TL isteyince". TL karar verince §10'daki 8–9. adım buna göre yazılır ve ADR eki düşülür.

4. **[ANAYASA §13 (belge güncel)] `docs/08-dagitim.md` alarm tablosu (~620-650)** — 8 alarm eklenmiş, ama kural dosyalarında bulunup tabloda olmayan 4 alarm daha var: `JobsFailing`, `JobsWaitingTooLong`, `OpenBaoDown`, `OpenBaoSealed`. Bunlar belgede yalnızca düz metinde geçiyor (`docs/08:280`, `:441`, `:492`).
   - **Kanıt:** `infra/observability` altında 34 `alert:` var. Tablo ile karşılaştırınca bu 4'ü eksik çıkıyor.
   - **Düzeltme:** 4 satır eklenir. `OpenBaoSealed` satırı B5'teki yeni ifadeyle yazılır.

5. **[ANAYASA §2 › Süreçler] `docs/ANAYASA.md:112`** — A3 süreç listesini gerçeğe göre düzelttiğini söylüyor, ama aynı cümlede `rag-service` hâlâ `apps/ingest_worker` altında gösteriliyor. Gerçekte süreç `apps/rag_service`'te.
   - **Kanıt:** `infra/compose.yml:832` `command: ["uvicorn", "apps.rag_service.main:app", …]`; `backend/apps/rag_service/main.py` var.
   - **Düzeltme:** "`rag-service` (`apps/rag_service`) + `ingest-worker` (`apps/ingest_worker`)".

6. **[ANAYASA §8 › Gözlem (durum sütunu); §13] `docs/ANAYASA.md:494`** — Satır "uygulama ve GPU sunucusunda node-exporter … yürürlükte" diyor. Ama `infra/compose.yml`'de node-exporter yok, ne `5e4adba5`'te ne HEAD'de; yalnızca `compose.gpu.yml:22`'de var. Uygulama sunucusu tarafı DZ1 B3 ile gelecek. Planın A3 kalemi bu metni önceden yazmayı öngörüyor; ADR-093 gerekçeyi veriyor.
   - **Düzeltme:** B3 aynı aşamada (DZ1) teslim kapısından önce tamamlanır. Teslim kapısında compose'da gerçekten bulunduğu denetlenir. B3 ertelenirse satır "(uygulama sunucusunda DZ1 B3)" diye düzeltilir.

7. **[ANAYASA §10 › ADR biçimi (gerekçe doğruluğu)] `docs/adr/README.md` ADR-093 › Bağlam** — "son 30 günde 64 plana karşılık 2 denetmen kaydı" yanlış. 64, `10a14aad~1`'de `docs/planlar/` altındaki **toplam** plan dosyası sayısı. 2026-10-23'ten beri eklenen ya da değişen farklı plan dosyası 34–38 arası (117 plan commit'i). 2 kayıt sayısı doğru. Gerekçenin yönü değişmiyor.
   - **Düzeltme:** "son 30 günde 34 plan dosyası (117 plan commit'i) / 2 denetmen kaydı" ya da "toplam 64 plan".

## Doğrulananlar (bulgu değil)

- `backend/uv.lock`: dnspython 2.9.0, langgraph-checkpoint-postgres 3.1.3. §8'deki öteki sabitler de lock ile tutuyor: langchain-mcp-adapters 0.3.2, mcp 1.30.0.
- `backend/modules/` ve `backend/tests/modules/` altında 11 modül var. §15.20'deki "on bir" ve CLAUDE.md listesi §2 tablosuyla aynı.
- `apps/litellm_admin` var (`compose.yml:874`) ve `infra/watermark` var. §2'ye eklenen iki süreç doğru.
- Eklenen 8 alarmın hepsi kural dosyalarında var. Tabloda olup kuralda olmayan alarm yok.
- §7.2 ile §15.28'deki SR ifadesi tutarlı.
- `.claude/`, CLAUDE.md, ANAYASA ve alan belgelerinde "dönüşüm dönemi" ya da "denetmen pasif" kalıntısı yok.
- ADR-093'te karar, gerekçe, reddedilenler ve geri dönüş koşulu var. ADR-092 eki her iki kalem için gerekçe ve geri dönüş koşulu yazıyor.
- Betiğin §10 metniyle tutarlılığı:
  - kapsam yolları, üç muafiyet ve karar ifadesi plandakiyle birebir aynı;
  - 7 hex alt sınırı, atalık ve plan farkı denetleniyor;
  - `RECORD_CHECK_AFTER = 5e4adba5…` olduğu için `2f2776af` ve sonrası denetleniyor.
- Ölçümler: `python3 .github/scripts/tl_approval.py 5e4adba5~1 HEAD` → "5 commit denetlendi, 0 sorunlu"; `uv run pytest -q tests/test_tl_approval_check.py` → 10 test geçti. CI'da `fetch-depth: 0` var.

## ÖNERİLER (karar etkilemez)

- Betik, kaydın `PLAN SÜRÜMÜ` satırındaki her hex dizisini kabul ediyor. Örneğin v4 kaydının satırında sürüm 3'ün SHA'sı `9df94e1f` de geçiyor. Bugün plan farkı denetimi bunu örtüyor. Yine de README biçimine uyup yalnızca ilk SHA'nın alınması daha kesin olur.
- Kök dizindeki dosyalar (`.gitignore`, `README.md`) kayıt kapsamı dışında. Bu §10'daki Kapsam ile tutarlı. Kök dizinde ileride yapılandırma dosyası çıkarsa kapsam yeniden gözden geçirilmeli.
- Anayasa, ADR ve `.claude/` değişikliğinden sonraki denetmen incelemesi CI'da izlenmiyor. Muafiyet (i) bu incelemeye dayanıyor.
- Rol dosyalarının hiçbiri (`backend.md`, `frontend.md` …) commit iletisindeki `Denetim:` satırından söz etmiyor. Uygulayan rollere bir satır eklenmesi CI kırılmalarını önler. Bu `.claude` değişikliği olduğu için TL onayı ister.
- TL'nin kişisel bellek notu "Dönüşümde tek onaycı TL" artık eskimiş; TL'nin bilgisine.

## Kaynaklar

- `git show 79058e88:docs/planlar/DZ1.md`; `git show 5e4adba5` (`docs/ANAYASA.md`, `docs/adr/README.md`, `CLAUDE.md`, `docs/08-dagitim.md`, `docs/20-donusum-plani.md`, `docs/denetim/README.md`); `git show 2f2776af` (`.github/scripts/tl_approval.py`, `.github/workflows/ci.yml`, `backend/tests/test_tl_approval_check.py`)
- `/Users/salihyakici/Documents/hisar/backend/uv.lock`, `/Users/salihyakici/Documents/hisar/backend/modules/`, `/Users/salihyakici/Documents/hisar/backend/apps/`, `/Users/salihyakici/Documents/hisar/infra/compose.yml`, `/Users/salihyakici/Documents/hisar/infra/compose.gpu.yml`, `/Users/salihyakici/Documents/hisar/infra/observability/` (alarm kuralları)
- `/Users/salihyakici/Documents/hisar/backend/hisar_core/crypto.py`, `/Users/salihyakici/Documents/hisar/docs/planlar/DZ3.md` (A5 kasasız üretim), `/Users/salihyakici/Documents/hisar/docs/denetim/2026-11-22-duzenli-yigin-altyapi.md`, `/Users/salihyakici/Documents/hisar/docs/denetim/2026-11-22-dz1-v4-tasarim.md`, `/Users/salihyakici/Documents/hisar/docs/denetim/2026-11-22-dz2-tasarim.md`
- Ölçüm komutları: `python3 .github/scripts/tl_approval.py 5e4adba5~1 HEAD`; `uv run pytest -q tests/test_tl_approval_check.py`; `problem()` ile muafiyet yoklaması; `git ls-tree` / `git log --since=2026-10-23` ile plan ve kayıt sayımı.
