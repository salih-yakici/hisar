# ET — Etki haritası, önce kendi kodumuz, davranışsız taşıma (anayasa değişikliği; Ponytail karşılaştırması)

**Durum: sürüm 2 (2026-11-30). TL onaylı (2026-11-30 — "Onayla (Önerilen)"). Sürüm 1 @ 6079ba7e TL onaylı (2026-11-30 — "4 kuralın hepsini
işleyelim"; K1–K7 "Hepsi önerildiği gibi (Önerilen)"; kayıt `docs/denetim/2026-11-30-tl-karar-et-plan.md`); anayasa
incelemesi ŞARTLI UYGUN (`docs/denetim/2026-11-30-et-anayasa.md`, 6 bulgu, 4 öneri). Sürüm 2 şartları ve önerileri
işler (§ 11 "Şart → madde (sürüm 1 kaydı)"); denetmen yeniden inceleyecek.** Taban: `5ce7a927` (SA2 teslim
kapısı kaydı). Kod yok. Değişen dosyalar: `docs/ANAYASA.md`, `docs/adr/README.md` (yeni ADR), `CLAUDE.md`, `.claude/`
(yedi dosya). Hepsi ajan dışıdır (`team-workflow` › Ajan dışı): TL onayı ve anayasa değişikliği incelemesi gerekir.

**TL isteği (aynen):** "anayasamıza ekleyelim , ancak ana yasada başka bir kural setimiz ile çelişmesin. ana yasa da daha
önemli bir maddeyi ezmesin."

**Kaynak:** yönetici, Ponytail ile karşılaştırma yaptı (github.com/DietrichGebert/ponytail, MIT; `skills/ponytail/SKILL.md`
@ `ebd8654c`). Metni ve lisansı birincil kaynaktan okudum (oturumun geçici dizinine indirildi, depoya kopyalanmadı;
§10 › Kanıt için deneme).

**Boyut:** küçük, yalnızca belge. Yedi ANAYASA yeri, bir ADR, `CLAUDE.md` içinde bir satır, yedi `.claude` dosyası.

**Sıra ve çakışma:** son anayasa değişikliği `3ed1da30` (GS adım 0, ADR-100). O commit'ten bu yana `docs/ANAYASA.md`,
`.claude/` ya da `CLAUDE.md`'ye dokunan açık plan yok (`git log -- docs/ANAYASA.md .claude CLAUDE.md`). SA2 kapandı
(`5ce7a927`). Kapanmış planlar tarihçedir, değiştirilmez. Yeni kural yürürlükten sonra TL onayı alan plan sürümlerine
uygulanır (K7).

---

## 1. Bugün (ölçüldü)

### 1.1 Boşluk 1: tüketici listesi (etki haritası) anayasada yok

- **Genel kural yok.** Yalnızca özel durumlar için kural var:
  - B8, sözleşme için "ekle → taşı → kaldır" (`docs/ANAYASA.md:150–153`);
  - §9 tablosunun "Sözleşmenin kendisi (B8) → onu kullanan her modülün testleri" satırı (`docs/ANAYASA.md:639`);
  - üretilen şema ve enum değerleri için ADR-098 ek 2 / ek 3: `team-workflow` › "Kaynak adımı tüketicinin derlemesini
    kırmaz", `.claude/agents/planner.md:92–106`, `npm run enum-trial`;
  - `.claude` yolları için ADR-098 ek 5 madde 5.

  Modül içi adlar, `evals/`, testler, fikstürler, Makefile, belge ve yol dizgesiyle yüklenen modüller için hiçbir kural
  tüketici listesi istemiyor.
- **Denetmenin tasarım kapısı listesi** (`.claude/agents/auditor.md:51–75`) yalnızca şema tüketicisine bakıyor (madde 11).
  Taşınan ya da silinen adın tüketicisini soran bir madde yok.
- **Bu haftaki iki örnek:**
  - **SA2 tasarım kapısı, bulgu 3** (`docs/denetim/2026-11-28-sa2-tasarim.md`): `run_eval.py` bölünecekti, ama bölünecek
    adların dış tüketicileri planda yoktu. `test_eval_patterns.py` modülü `patterns` adıyla yükleyip `patterns.score`'u
    13 kez kullanıyor. Ayrıca beş `run_*.py`, `retrieval_scoring.py:9` ve `test_eval_retrieval.py:49` da bu adlara
    bağlı. Eksikleri denetmen buldu. Plan sürüm 2'de `git grep` ile tüketici listesi yazıldı (`docs/planlar/SA2.md:55–64`).
  - **SA adım 4** (`27e25a63`): `run_eval.py`'nin `team_eval` içe aktarması `test_eval_patterns` ve `test_eval_retrieval`'ı
    toplama aşamasında kırdı. Adımın hedefli testleri bunu göstermedi; kırık hat sonunda çıktı ve `04666339` ile düzeltildi
    (commit iletisi: "test_eval_patterns / test_eval_retrieval toplamada kırılıyordu").
- **Kendi emsalimiz var:** BK D1 "tüketici haritası" (`docs/planlar/BK.md:520`). Haritayı adımın ilk işi olarak HEAD'de
  yeniden ölçtü (AST taraması, fonksiyon içi içe aktarmalar dahil). Kural bunu genelleştirir.

### 1.2 Boşluk 2: §6 sırasında "kendi kodumuzda var mı" adımı yok

- `docs/ANAYASA.md:385–395` sırası şöyle: 1 yığın, 2 kütüphane, 3 kendi kodumuz. Zaten yazılmış kendi kodumuza bakan bir
  adım yok.
- Aynı ilke yalnızca skill düzeyinde yazılı:
  - `.claude/agents/planner.md:40–41` "Ortak yardımcı";
  - `.claude/skills/backend-gates/SKILL.md:76` "Ortak yardımcılar (önce bunlar; yoksa kendi kodun en son)";
  - `.claude/skills/frontend-gates/SKILL.md:41` "(özellik kendi kopyasını yazmaz)".

  Anayasada kopyaya karşı yalnızca §4.2.7 (üçlü kuralı) ve §1.1 madde 3'teki "kopya ölçüsü" var.
- **"§6 madde 1" numarasına atıf var:** `docs/ANAYASA.md:201` ve `docs/adr/README.md:4211`. Yeniden numaralamak bu
  atıfları kaydırır. Bu yüzden yeni adım **madde 0** olarak eklenir.

### 1.3 Boşluk 3: davranışsız taşıma genel kural değil

- `docs/ANAYASA.md:1064–1065` (§15) şunu söylüyor: "Her taşıma, davranışı koruyan testlerle ve denetmen teslim kapısıyla
  yapılır". Ama bu cümle geçiş bağlamında, eski kodun hedef yapıya taşınması için yazılmış. Ne "hata yönetimi ve
  doğrulama korunur" diyor ne de "taşıma commit'i davranış değiştirmez".
- **Emsaller:**
  - GS adım 4 (`1f6f7eb8`): voice port paketi bölündü, "davranışsız". Paket `__init__`'i aynı adları dışa açıyor
    (harness emsali).
  - SA2 adım 4 (`1522b6a9`): `report` taşındı. Aynı commit'te kullanılmayan parametre de silindi (plan adıyla yazmıştı).
  - BK: B8 sırasıyla **geçici, işaretli** yeniden dışa aktarım yapıldı ve aşama sonunda kaldırıldı
    (`docs/planlar/BK.md:158–168`). Tek kalıcı istisna `OutModel` (K18).
  - SA2 sürüm 2 şunu yazdı: "yeniden ihraç (geriye dönük import) yok (§1.1)".

  Anayasada bu iki uygulamayı birbirine bağlayan bir kural yok.
- **Kalıcı ad riski (birincil kaynak):** checkpoint serileştiricisi sınıfın modül yolunu saklıyor ve geri okurken o yolu
  içe aktarıyor. `langgraph-checkpoint` 4.3.0, `langgraph/checkpoint/serde/jsonplus.py`:
  - `_msgpack_default` → `obj.__class__.__module__`, `obj.__class__.__name__`;
  - geri okuma (msgpack yolu, `ext_hook`, :655–745) → izin listesi denetimi (`_check_allowed`) ve
    `getattr(importlib.import_module(tup[0]), tup[1])`.

  Sonuç: saklanan bir sınıfı taşımak eski checkpoint'lerin okunmasını etkileyebilir. DBOS'ta da kuyruk satırının
  çözümlenmesini değiştiren ad değişikliği boşaltarak dağıtım ister (§8, ADR-096). Bu tür bir taşıma "davranışsız"
  sayılamaz.
- **İnceleme aracı yığında var:** `git diff --color=always --color-moved=dimmed-zebra` taşınan blokları soluk,
  değişenleri renkli gösterir (git 2.51.1; `1f6f7eb8` üzerinde denendi).

### 1.4 Ölçüt metinleri (değişecek yerler)

| Yer | Satır | Bugün |
|---|---|---|
| §1 hedef 4 | 33–35 | "Az kod, doğru mimari … en küçük doğru değişiklik …" |
| §4.2 | 281–299 | 11 madde; taşıma maddesi yok |
| §6 | 385–398 | 1–3 sırası ve hazır çözüm notu |
| §9 "Değişen" tablosu | 636–640 | üç satır |
| §10 adım 2 | 656–657 | Plan içeriği |
| §10 › Kurallar | 698–699 | "Uygulamada plan dışına çıkmak gerekirse durulur …" |
| §12 › Neye bakar | 805–808 | bölüm listesi |
| §13 › Her değişiklik | 826–828 | bitti tanımı |
| §15 son paragraf | 1064–1065 | taşıma cümlesi |
| `CLAUDE.md` | 21–22 | §6 özeti |

**Makine bağı:** anayasayı okuyan testler (`backend/tests/test_modules.py` §2 tablosunu, `test_agent_docs.py` §11 rol
adlarını okuyor) bu değişiklikten etkilenmez. `.claude` dosyalarındaki yol ve çapaları `test_agent_docs.py` denetler.
Yeni metinde yalnızca var olan yollar kullanıldı (§ 6 Doğrulama).

---

## 2. Ponytail karşılaştırması (her satır → bizde → karar)

| Ponytail (aynen, kısaltılmış) | Bizde | Karar |
|---|---|---|
| "List every place your change must reach: callers, tests, fixtures, config, exports" | Genel kural yok (§ 1.1) | **Alındı → M1 etki haritası** (§10) |
| "Bug fix: … grep every caller of the function you touch, then fix the root cause once in the shared code" | Kök neden §1.1 madde 4'te var, çağıran listesi yok | **M1'e girer** (davranışı değişen ad da kapsamda) |
| Ladder 2: "Already in this codebase (a helper, component, service, pattern)? Use it" | Yalnızca skill düzeyinde (§ 1.2) | **Alındı → M2 §6 madde 0** |
| "Code you move or merge keeps its error handling and validation." | §15 cümlesi (yalnızca geçiş bağlamında) | **Alındı → M3 §4.2 madde 12**; §15 cümlesi buna atıf verir |
| "Between options of equal size, take the one that is correct on edge cases." | §1 "en küçük **doğru** değişiklik" | **Bu biçimiyle alınmadı.** Boyutu birinci ölçüt yapar, doğruluğu eşitlik bozucuya düşürür; bu da §1 "temel bir kez doğru kurulur" ile çelişir. Yerine **M4**: §1 hedef 4'e öncelik cümlesi, "önce doğruluk, sonra boyut" (K5) |
| "Keep values in the form the platform already gives you" / "No … type conversion … nobody asked for" | §4.2.7 (spekülatif genellik yok), §4.2.8; sınırda daraltma **zorunlu** (`StrEnum`, Pydantic, `as_object`, DTZ) | **Reddedilmesi önerilir** (K4). Yanlış okunursa sınırdaki tip daraltmayı ve doğrulamayı (§4.2 S kuralları, §7) zayıflatır. Kalan anlamı zaten §4.2.7 karşılıyor |
| "Be lazy about the solution, never about the change itself: finish every part … callers, tests and fixtures your change breaks" | Yok | M1 + M4 (az kod tüketiciye ulaşmayı azaltmaz) |
| "The shortest working diff wins" | §1 hedef 4, aşırı tasarım sınırı | **Reddedildi.** "En kısa diff" ölçütü §1 "temel bir kez doğru kurulur"u ve "bugün biraz daha fazla yapı" ilkesini ezer. M4 bunu metinde açıkça kapatır |
| Ladder 1: "Does it need to exist? Skip features … nobody asked for" | §1 aşırı tasarım sınırı, §4.2.7, §5 "desen ilk tüketiciyle" | Zaten var, ek gerekmez |
| Ladder 3–4: standart kütüphane / kurulu bağımlılık; "Never add a dependency for a few lines" | §6 madde 1–2, §6 "tek kullanımlık küçük yardımcı için yeni bağımlılık eklenmez", §7.14 | Zaten var |
| "Keep the structure the codebase already has: its layers, interfaces and conventions" | §1.1 madde 3, §4 | Zaten var |
| "Comment only the why" | §4.2.9 | Zaten var |
| "Deletion beats addition" | hedef 4 "yazılmayan kod hatasız", §4.2.8 | Zaten var |
| "new non-trivial logic … leaves one small test … Trivial changes need none" | §9 "değişen kısım test edilir", §13 | **Reddedildi.** Bizim kuralımızdan zayıf ("trivial" muafiyeti) |
| "Never cut: validation at trust boundaries, error handling that prevents data loss, security, accessibility" | §7, §4.2.6, §13 › Ekran | Zaten var (daha geniş) |
| "End your reply with … what you skipped or did not check" | `team-workflow` › Rapor "Açık kalanlar", `review-format` "Doğrulanamayan risk" | Zaten var |
| `shortcut: <the limit>, <when to upgrade>` yorumu | §1.1: bilinen sınırlı kısa yol yamadır. Tek yol TL izni + `YAMA(TL izni: <kayıt>)` + §15 kaydı; ya da §15'te yazılı geçiş kodu | **Reddedildi.** Kısa yol borcunu yorumla meşrulaştırır, §1.1'i ezer |
| Seviyeler lite / full / ultra | Anayasa tek bağlayıcı kaynak, kurallar seviyeli değil | **Reddedildi.** "lite" kuralı gevşetir, "ultra" isteği sorgulama işini planner'ın TL soruları zaten yapıyor (§10 adım 2) |
| Ponytail eklentisini / skill'ini kurmak | §11, ADR-098 (önyüklemeli kendi skill'lerimiz); ADR-098 reddedilenler: ECC kurulmadı, yalnızca fikir alındı | **Reddedildi.** İkinci bir kural kaynağı olur. "Shortest diff" ve seviyeler §1 / §1.1 ile çelişir. `.claude/` anayasa düzeyinde korunuyor. Yalnızca dört fikir, kendi metnimizle alınır |

---

## 3. Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Tüketici listesini ölçmek | `git grep` (yığında; CI ve gate'lerde zaten kullanılıyor); AST taraması (BK D1 emsali, oturumda tek seferlik); pyright "find references" (kurulu, ama CLI'de referans listesi yok); yeni betik ya da araç | **`git grep`**: ad, modül yolu ve dosya yolu dizgesi aranır (yol dizgesiyle yükleme dahil). AST taraması gerekirse oturumda bir kez yapılır. Yeni betik ya da araç yok: tek kullanımlık, ikinci kullanıcısı yok (§6, planner "yeni yardımcı ancak ikinci kullanıcısı varsa"). İleride bölümünde geri dönüş koşulu var |
| Taşımanın davranışsız olduğunu görmek | `git diff --color-moved` (yığında, git 2.51.1); tek seferlik genel ad kümesi karşılaştırması (BK emsali); yeni test | **`git diff --color=always --color-moved=dimmed-zebra`**: inceleme aracı, kapı değil. Davranışın kanıtı mevcut testlerin değişmeden yeşil kalmasıdır (§9). Yeni test yazılmaz |
| Makineyle denetim | `tl_approval.py`'ye plan bölümü ya da ileti satırı denetimi; plan metnini okuyan test | **Yok, inceleme kapısı yeter** (§ 4.5). Plan metnini okuyan test eski planları kapsayamaz (kapanmış planlar değişmez). Haritanın doğruluğunu ancak yeniden ölçmek gösterir; bunu denetmen yapar. Kaçan tüketiciyi bugün de CI tam takımı, pyright, `tsc -b`, `test_evals_import` ve `test_agent_docs` yakalıyor. Eksik olan zamanlamaydı; onu §9'a eklenen satır kapatır |
| Ponytail'i kurmak | Eklenti ya da skill olarak kurmak; fikir almak | Fikir alınır, kurulmaz (§ 2 son satır) |

Yeni bağımlılık yok, §8 değişmez.

---

## 4. Tasarım

Dört değişiklik var, dördü de mevcut maddelere bağlanıyor. Tekrardan kaçınmak için her biri önce "bu zaten var mı" diye
ölçüldü. Var olan yerde yeni madde açılmadı, o maddeye bir cümle eklendi (§ 4.4).

- **M1 — Etki haritası** (§10'da yeni madde; §10 adım 2, §9, §12, §13'e birer ifade). Plan, var olan bir adın yerini,
  adını, imzasını ya da davranışını değiştiriyorsa ya da adı siliyorsa, her ad için bütün tüketicileri ölçümle listeler.
  Uygulayan ajan yazmadan önce haritayı HEAD'de yeniden ölçer. Listede olmayan tüketici plan dışıdır, ajan durur.
- **M2 — §6 madde 0.** Kendi kodumuzda karşılık var mı? Yalnızca izinli yoldan (B2, §4.1 madde 1, B6) bakılır. Bu adım
  yığını ve çerçeveyi (§6.1, §1.1 madde 1) aşmaz.
- **M3 — §4.2 madde 12.** Taşıma davranışsızdır. §15 cümlesi buna atıf verir.
- **M4 — §1 hedef 4'e öncelik cümlesi.** "En küçük doğru"da ölçüt önce doğruluktur. Az kod sınırı, sözleşmeyi, sözleşme
  testini, §7'yi, §9'u ve tüketiciye ulaşmayı (M1) azaltmaz. TL şartının ("daha önemli bir maddeyi ezmesin") metindeki
  karşılığı budur.

### 4.1 Çelişki analizi — M1 etki haritası

| Mevcut madde | İlişki | Çelişki? | Öncelik / metindeki çözüm |
|---|---|---|---|
| §1 hedefler (5 "değişiklik yerel kalır") | Harita yerelliği ölçer; modüller arası tüketici sözleşme üzerinden olmalı | Yok | Harita sınırı gevşetmez. Başka modülün iç adına tüketici çıkarsa bu B2 ihlalidir, haritaya "güncellenir" diye yazılarak meşrulaşmaz (hedef 5: sınır düzeltilir) |
| §1 aşırı tasarım sınırı | Harita yeni soyutlama getirmez | Yok | — |
| §1.1 | Tüketiciyi bozmamak için kalıcı yeniden dışa aktarım "eksiği telafi" / "yanına ekleme" şüphesidir | Yok | M3: kalıcı yeniden dışa aktarım §1.1 madde 3; geçici olanı yalnızca B8 ara adımı |
| §4 (katman, `apps/` tablosu, dosya boyutu) | Bölme haritayı doğurur | Yok | Harita katman kuralını değiştirmez. Tüketicinin yeni yoldan içe aktarması da §4 tablosuna uymalı |
| §4.2 | — | Yok | — |
| §5 | — | Yok | — |
| §6, §6.1 | — | Yok | — |
| §7 (7.9 göç, 7.10 kısıt, 7.5 model rolü) | Tablo / sütun, kısıt anahtarı ve rol adı da "ad"dır | Yok | §7 kuralları aynen geçerli. Harita "ekle → dağıt → kaldır"ı ya da "yeni kısıt anahtarında bütün servisler yeniden kurulur"u değiştirmez, yalnızca tüketiciyi listeler |
| B8, §13 › Modüller arası | Sözleşme tüketicisi için zaten kural var | Yok | Harita sözleşme tüketicisini de listeler, sırayı B8 belirler (metinde: "B8 / §7.9 sırası") |
| §9 | Hedefli test tüketicinin testini içermeliydi (SA kırığı) | Yok, genişletir | Yeni satır ekleniyor, eski satırlar değişmez. CI'da tam takım (§9) ve "tam koşu sonda" (TL 2026-11-25) aynen kalır |
| §10 "Uygulamada plan dışına çıkmak gerekirse durulur" | Listede olmayan tüketici bu kuralın bir hâlidir | Yok | Yeni madde var olan kurala atıf verir, ikinci bir dur kuralı yazmaz |
| §10 yönetici kapanış kararı (ADR-098 ek 5 madde 1) | Listede olmayan tüketiciyi yönetici ekleyebilir mi? | Olası boşluk | Kapatıldı: plan dışıdır (ek 5 madde 1 a), kapanış kararına girmez (metinde) |
| §10 Kapsam / ADR-098 ek 5 madde 5 (`.claude` yolları) | `.claude` atfı da tüketicidir | Yok | Haritada `.claude/` aranır. Yol güncellemesi ek 5 madde 5'e göre aynı commit'te yapılır |
| §11 sahiplik | Başka sahipli tüketici | Yok | Ayrı adım olur, ya da kapalı listedeyse bağlı dosya, ya da TL istisnası. Harita sahiplik istisnası açmaz |
| §12 | Denetmen haritayı kendisi yeniden ölçer | Yok | "Neye bakar"a ekleniyor |
| §13 | Öz-kontrol | Yok | Bitti tanımına bir ifade |
| §15 | Taban dosyası tüketici sayılmaz | Yok | Taban satırı taban taşımayla (madde 32) güncellenir |
| §17 | Dış uçların dış istemcileri listelenemez | Yok | Metinde: dış uçta ADR-099 ve §13 › Uç nokta geçerli, iç tüketiciler listelenir. Yeni açık boşluk yok |
| ADR-096 (DBOS adı) | Kuyruk / iş akışı adı tüketicisi kuyruktaki satırdır | Yok | Haritada "boşaltarak dağıtım" adımı yazılır (M3 kalıcı ad cümlesi) |
| ADR-099 (dış uç) | — | Yok | Yukarıda |
| `team-workflow` | Akış 5, "Dur ve rapor et", görev özeti | Yok | Birer ifade eklenir. "Kaynak adımı tüketicinin derlemesini kırmaz" aynen kalır (şema için özel biçim) |
| `review-format` | Dar liste yok | Yok | Yeni dar liste "Taşıma ve etki" |
| `backend-gates` / `frontend-gates` | "Geliştirirken" hedefli test listesi | Yok | Tüketici testleri eklenir |
| Rol dosyaları | `planner` (iskelet, iş bölümü), `auditor` (tasarım / teslim maddesi), `reviewer` (sıra 5) | Yok | Değişir (§ 5). Mühendis rolleri değişmez: `team-workflow` ve gate'ler hepsine önyüklü (ADR-098 madde 2), `.claude/README.md` "ajan ve skill dosyaları anayasayı tekrar etmez" diyor |

### 4.2 Çelişki analizi — M2 §6 madde 0 (kendi kodumuzda var mı)

| Mevcut madde | İlişki | Çelişki? | Öncelik / metindeki çözüm |
|---|---|---|---|
| §1 hedef 4, aşırı tasarım | Az kod: ikinci kopya yazılmaz | Yok | — |
| §1.1 madde 1 (hazır yeteneği atlamak) | Kendi kodumuz yığını yeniden yazıyorsa onu kullanmak yamayı sürdürür | **Olası çelişki** | **Kapatıldı:** madde 0 kendi kodumuzu yığının önüne koymaz. Bulunan kod yığının bir yeteneğini yeniden yazıyorsa ya da taban listesindeki ihlalli bir öğeyse örnek alınmaz, genişletilmez; madde 1'e geçilir, bulgu planda yazılır. "§1.1 madde 1 ve §6.1 Ç2 bu adımdan önce gelir" (metinde) |
| §1.1 madde 3 (kopya ölçüsü) | Aynı ilke | Yok | Madde 0 "ikinci kopya yazılmaz (§4.2.7)" der, kopya ölçüsü aynen kalır |
| §3 B2 (yalnızca sözleşme), §4.1 madde 1 (özellikler birbirini import etmez) | Başka modülün iç kodunu "yeniden kullanmak" B2 ihlalidir | **Olası çelişki** | **Kapatıldı:** yalnızca izinli yoldan. Başka modülün karşılığı sözleşme üzerinden, sözleşmede yoksa sahibin adımıyla sözleşmeye çıkar. Başka özelliğinki `lib` / `components/shared`'e taşınır (M3) |
| §3 B6 (çekirdekte iş kavramı yok) | Ortak kodu `hisar_core`'a taşıma isteği | **Olası çelişki** | **Kapatıldı:** "iş kavramı `hisar_core`'a taşınmaz (B6)" (metinde) |
| §4 | — | Yok | — |
| §4.2.7 (üçlü kuralı) | Aynı ilke | Yok | Madde 0 üçlü kuralını değiştirmez. İkinci kopya gerekçeyle planda yazılır (§1.1 madde 3), üçüncüde ortak yere taşınır |
| §5 "desen ilk gerçek tüketiciyle", "tek uygulamalı iç arayüz yok" | Yeniden kullanım için soyutlama kurma isteği | Yok | Madde 0 var olanı kullanır, yeni soyutlama istemez. Yeni yardımcı ancak ikinci kullanıcısı varsa (`planner`) |
| §6 madde 1–3 | Sıranın başına ekleniyor | Yok | Numara korunur (madde 0), "§6 madde 1" atıfları geçerli kalır (§ 1.2) |
| §6.1 Ç1, Ç2, Ç5 | Harness'ta kendi kodumuz yalnızca çerçevenin bilmediği alanda olabilir | **Olası çelişki** | **Kapatıldı:** §6.1 madde 0'dan önce gelir. Çerçevede karşılığı olan işi yapan kendi kodumuz kullanılmaz (Ç2). Ç1'in izin verdiği sarmalayıcı (`GatewayChatModel`) kullanılır |
| §7 | — | Yok | — |
| §8 | — | Yok | — |
| §9 | — | Yok | — |
| §10, §12 hazır çözüm notu | Notta kendi kodumuzdaki arama da yazılır | Yok | §6 son paragrafına bir ifade |
| §13, §15 | Taban listesindeki kod örnek alınmaz | Yok | Metinde |
| §17 | — | Yok | — |
| `backend-gates` / `frontend-gates` › Ortak yardımcılar | Aynı ilke, skill düzeyinde | Yok, **tekrar riski** | Skill tablosu tekrar edilmez. Madde 0 tabloya atıf verir, skill başlığının altına "(§6 madde 0)" atfı eklenir |
| `planner` (Yazmadan önce 4) | Aynı ilke | Yok | Atıf ve hazır çözüm notuna yazma |
| `auditor` (tasarım kapısı 4) | Hazır çözüm notu denetimi | Yok | "kendi kodumuzda (§6 madde 0)" eklenir |
| `review-format`, `reviewer` | Kopya denetimi (`reviewer` Yazmadan önce 4) zaten var | Yok | Dar listeye bir madde |
| `CLAUDE.md` özeti | "önce kullandığımız yığının yeteneği" yazıyor | **Tutarsızlık doğar** | Özet güncellenir (§ 5 adım A1). Madde 0 yığını geçmez ifadesi özette de yer alır |

### 4.3 Çelişki analizi — M3 §4.2 madde 12 (taşıma davranışsız)

| Mevcut madde | İlişki | Çelişki? | Öncelik / metindeki çözüm |
|---|---|---|---|
| §1 hedef 1, 4, 5 | Bölme yapıyı düzeltir | Yok | — |
| §1.1 madde 3 | Kalıcı yeniden dışa aktarım | Yok, netleştirir | Kalıcı yeniden dışa aktarım §1.1 madde 3'tür. İstisna paketin kendi yüzü (§4 `contract/`, `ports/` `__init__`; GS adım 4 emsali) ve TL kararı (BK K18 `OutModel`) |
| §1.1 madde 4 (belirtiyi bastırmak) | Taşırken testi gevşetmek | Yok | "Testler yalnızca içe aktarma yolu değişerek yeşil kalır" |
| B8, §7.9 (ekle → taşı → kaldır) | Başka sahipli tüketicide geçici yeniden dışa aktarım | Yok | Geçici olan yalnızca B8 ara adımıdır: işaretli, kaldırma adımı aynı planda (BK emsali) |
| §4 dosya boyutu (300 / 400), `contract/` ve `ports/` paketi (M4, M6) | Bölmenin asıl sebebi | Yok | Bölme yeni Protocol ya da soyutlama getirmez (§4 "Protocol yalnızca sınırda", §5) |
| §4.2.6 (hata yutulmaz) | Taşınan kodda taban ihlali varsa | **Olası gerilim** | **Kapatıldı:** ihlal taban taşımayla birlikte taşınır (§15 madde 32). Davranışı değiştiren düzeltmesi ayrı commit'tir. Cırcır kuralı aynen geçerli (yeni ihlal yok, düzeltilen silinir) |
| §4.2.8 (ölü kod yok) | Taşırken ölü kodu silmek | Yok | Planın adıyla yazdığı davranışsız temizlik aynı commit'te olabilir (SA2 adım 4 emsali) |
| §4.2 › Kod standardı, izin listeleri | Taşınan dosyanın izin girdisi | Yok | Taban taşıma ve dosya yolu yeniden adlandırması §15'e göre yapılır. İzin listesi değişikliği ADR eki ister (aynen) |
| §5 | Bölme desen getirmez | Yok | — |
| §6, §6.1 | — | Yok | — |
| §7, §8 DBOS, ADR-096, checkpoint | Kalıcı saklanan ya da süreçler arası çözümlenen ad | **Olası çelişki** ("davranışsız" sanılıp veri bozulur) | **Kapatıldı:** böyle bir ad değişiyorsa taşıma davranışsız sayılmaz, veri ve dağıtım uyumu planda yazılır (ADR-096, §7.9, B8, ADR-099). Kanıt § 1.3 (langgraph-checkpoint 4.3.0) |
| §9 | Davranışın kanıtı mevcut testler | Yok | — |
| §10 adım başı commit | Taşıma ayrı commit | Yok | Plan taşımayı ayrı adım yazar (K6) |
| ADR-098 ek 4 madde 2 a (pyproject strict satırı), ek 5 madde 5 (`.claude` yolu) | Taşımanın zorunlu sonuçları | Yok | Metinde "aynı commit'te yalnızca zorunlu sonuçlar" listesinde |
| §12, §13 | Teslim kapısı bakar | Yok | `auditor` teslim maddesi |
| §15 son paragraf | **Tekrar** (aynı ilke, geçiş bağlamında) | Tekrar riski | Yeni ikinci tanım yazılmaz. §15 cümlesi "(§4.2.12)" atfıyla bağlanır |
| §15 madde 32 (taban taşıma) | Davranışsız taşımanın taban karşılığı | Yok | Atıf |
| §17 | — | Yok | — |
| `team-workflow` | "`.claude` yolları" trailer'ı | Yok | Değişmez |
| `review-format` | Yeni dar liste | Yok | — |
| `backend-gates` / `frontend-gates` | — | Yok | "Geliştirirken" satırı (tüketici testleri) |
| Rol dosyaları | `planner` iş bölümü, `auditor` teslim maddesi | Yok | § 5 |

### 4.4 Çelişki analizi — M4 §1 hedef 4 öncelik cümlesi (4b'nin yerine)

| Mevcut madde | İlişki | Çelişki? | Öncelik / metindeki çözüm |
|---|---|---|---|
| §1 "temel bir kez doğru kurulur", aşırı tasarım sınırı | Cümle bu ilkeyi az kod ölçütüne karşı korur | Yok, pekiştirir | Aşırı tasarım sınırının "her zaman gereklidir" listesi adıyla anılır: modül sınırı, sözleşme, sözleşme testi |
| §1.1 | — | Yok | — |
| §4, §4.2, §5, §6, §6.1 | — | Yok | — |
| §7 | Değişmezler | Yok | Cümlede "§7 değişmezleri" adıyla geçer |
| §9 | Test kapsamı | Yok | Cümlede "§9 test kapsamı" adıyla geçer |
| §10 (M1) | Tüketiciye ulaşma | Yok | Cümlede "değişikliğin bütün tüketicilere ulaşması (§10 etki haritası)" |
| §12, §13, §15, §17 | — | Yok | — |
| Skill ve rol dosyaları | — | Yok | Değişiklik gerekmez (`CLAUDE.md` özeti dışında) |

### 4.5 Makineyle denetim değerlendirmesi

**Öneri: yeni makine denetimi yok. Denetim inceleme kapısıyla yapılır** (`auditor` tasarım ve teslim maddesi,
`reviewer` dar listesi).

Gerekçeler:
- **M1:** planın doğruluğu ancak yeniden ölçülerek görülür. Plan metnini okuyan bir test yalnızca bölüm başlığını
  denetleyebilir. Kapanmış planlar değişmediği için bu test tarih ölçütü de taşımak zorunda kalır (kırılgan, fazladan
  kod, §1 aşırı tasarım). Kaçan tüketiciyi bugün de makine yakalıyor:
  - CI tam takımı;
  - `tests/test_type_checking.py` (pyright);
  - `npx tsc -b --noEmit`;
  - `tests/test_evals_import.py`;
  - `.claude` yolları için `tests/test_agent_docs.py`.

  Eksik olan, yakalamanın zamanıydı: adım yerine hat sonunda yakalanıyordu. Onu §9'daki yeni satır ve gate'lerin
  "Geliştirirken" maddesi kapatır.
- **M2:** anlamsal bir yargı, makineyle karar verilemez. Kopyanın makine tarafı zaten var: S10 "üç ve daha çok yerde
  kopya blok yok", ön yüzde S17.
- **M3:** davranışın kanıtı mevcut testlerdir. `git diff --color-moved` inceleme aracıdır. `Taşıma:` gibi bir ileti satırı
  davranışı doğrulamaz, yalnızca beyan olur. Bu yüzden önerilmez.
- **Geri dönüş:** İleride bölümüne bakın.

### 4.6 Yürürlük ve süreç (§10, §11, §12; ADR)

- **ADR gerekli:** §10 › ADR gerekenler, "bu anayasanın değişmesi". Öneri yeni ADR-101 (K1). Gerekçe: §1, §4.2, §6,
  §9, §10, §12, §13, §15 ve `.claude` metinlerini birlikte değiştiren, kendi geri dönüş koşulu olan bağımsız bir karar.
  ADR-055 ekleri kuruluş dönemine, ADR-098 ekleri ekip yapısına ait.
- **Sıra (SON / BK emsali):**
  1. Bu plan ve içindeki taslak TL onayıyla commit'lenir (`TL onayı:` satırı).
  2. Denetmen o SHA'da anayasa değişikliği incelemesi yapar (§12 "Anayasa ve §8 değişikliği: ADR ile birlikte
     inceleme"). Kaydı yönetici aynen yazar (`docs/denetim/<tarih>-et-anayasa-incelemesi.md`).
  3. UYGUN ise A1: taslak tek commit'te harfiyen uygulanır. Yalnızca `<…>` yer tutucuları doldurulur (tarih, SHA,
     kayıt adı). Commit TL onaylıdır. §10 gereği `Denetim:` satırı istemez (yalnızca anayasa / ADR / `CLAUDE.md` /
     `.claude/` değişiyor), ama iletide inceleme kaydına atıf verilir.
  4. Teslim kapısı: denetmen A1 diff'inin taslakla aynı olduğuna ve `test_agent_docs` ile `tl_approval`'ın yeşil olduğuna
     bakar (§10 "teslim kapısı her plan için").
- ŞARTLI UYGUN çıkarsa şartlar plana işlenir, yeni sürüm TL'ye gösterilir ve yeniden incelenir. Plan değişirse önceki
  karar düşer (§10).

---

## 5. Adımlar ve sahipler

| Adım | Sahip | Dosyalar | Test / doğrulama | Belge |
|---|---|---|---|---|
| P | planner (bu belge) → TL onayı | `docs/planlar/ET.md` | — | — |
| İ | `auditor`: anayasa değişikliği incelemesi (kayıt: yönetici) | okuma: ET @ onay SHA | — | `docs/denetim/<tarih>-et-anayasa-incelemesi.md` |
| A1 | Ajan dışı. TL onaylı tek commit, yönetici (ana oturum) uygular, metin § 7'den harfiyen | `docs/adr/README.md` (ADR-101), `docs/ANAYASA.md` (§ 7.2 a–i), `CLAUDE.md` (§ 7.3), `.claude/agents/{planner,auditor,reviewer}.md`, `.claude/skills/{team-workflow,review-format,backend-gates,frontend-gates}/SKILL.md` (§ 7.4) | `cd backend && uv run pytest -q tests/test_agent_docs.py tests/test_modules.py` (çıkış 0); `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına (çıkış 0); `git diff --stat` yalnızca bu 10 dosya | ADR-101 |
| T | `auditor`: teslim kapısı | A1 commit'i | A1 diff = § 7 taslağı | kayıt (yönetici) |

Bağımsızlık: planner kendi planını incelemez. Kod adımı yok, göç yok, reviewer adımı yok (kod değişmiyor). Mühendis rol
dosyaları değişmez (§ 4.1 son satır).

---

## 6. Doğrulama

- `cd backend && uv run pytest -q tests/test_agent_docs.py tests/test_modules.py`. Çıkış kodu okunur, `| tail` ile
  zincirlenmez. Yeni metinde kullanılan yollar var:
  - `docs/denetim/2026-11-28-sa2-tasarim.md`;
  - `backend/tests/test_eval_patterns.py`, `backend/tests/test_evals_import.py`;
  - `.claude/skills/backend-gates`, `.claude/skills/frontend-gates`.

  Yeni `dosya::Sembol` çapası yok. Yalnızca npm ve make komutları denetlenir, yeni npm / make komutu da yok.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına koşulur, çıkış kodu okunur.
- E2E yok, kod gate'i yok (kod değişmiyor).

---

## 7. Önerilen metin (taslak; ANAYASA henüz değişmedi)

Biçim: hedef, eski (aynen), yeni. `<…>` A1'de doldurulur.

### 7.1 ADR-101 (`docs/adr/README.md`, ADR-100'ün ardına, `---` ayırıcısıyla)

```markdown
## ADR-101 — Etki haritası, önce kendi kodumuz, davranışsız taşıma (ET, 2026-<AA-GG>)

**Durum:** kabul (TL <tarih>: "<söz>"). Plan `docs/planlar/ET.md` sürüm <n> @ `<sha>`; anayasa incelemesi
`docs/denetim/<kayıt>.md` (UYGUN). TL şartı (2026-11-30): "anayasamıza ekleyelim , ancak ana yasada başka bir kural
setimiz ile çelişmesin. ana yasa da daha önemli bir maddeyi ezmesin."

**Bağlam.** Ponytail (github.com/DietrichGebert/ponytail, MIT, `skills/ponytail/SKILL.md` @ `ebd8654c`) karşılaştırması üç
boşluk gösterdi. (1) Değişen, taşınan ya da silinen adın tüketici listesini yalnızca sözleşme (B8) ve üretilen şema
(ADR-098 ek 2 / 3) için istiyorduk. SA2 tasarım kapısı bulgu 3'te (`docs/denetim/2026-11-28-sa2-tasarim.md`)
`run_eval.py` bölmesinin dış tüketicileri planda yoktu. SA adım 4'te (`27e25a63`) iki test toplamada kırıldı ve kırık
ancak hat sonunda görüldü (`04666339`). (2) §6 sırası, zaten yazılmış kendi kodumuza bakmıyordu; ilke yalnızca skill
düzeyindeydi. (3) Davranışsız taşıma yalnızca §15'te, geçiş bağlamında yazılıydı; geçici ve kalıcı yeniden dışa aktarımı
ayıran kural yoktu.

**Karar.**
1. **Etki haritası (§10).** Var olan bir adın yerini, adını, imzasını ya da davranışını değiştiren ya da onu silen plan,
   her ad için tüketicileri ölçümle listeler (arama komutu ve sonucu). Her tüketicinin güncelleyeni ve adımı, B8 / §7.9
   sırası ya da "değişmez, çünkü …" yazılır. Uygulayan ajan yazmadan önce haritayı güncel HEAD'de yeniden ölçer.
   Listede olmayan tüketici plan dışıdır: durulur. Yönetici kapanış kararına girmez (ADR-098 ek 5 madde 1 a).
   Tüketicinin testleri adımın hedefli testine girer (§9 tablosuna satır). **Hafif yol (TL K2, hız):** yalnızca
   tanımlandığı dosyada kullanılan ad için haritada tek `git grep` satırı yeter (komut ve "yalnızca bu dosya" sonucu).
   Dosya ya da modül taşımada arama kümesine dosya adı ve kaynak / hedef üst dizin öneki de girer (dizin tarayıcıları,
   önek listeleri). Dinamik kurulan ad ve saklanan veri `git grep` ile ölçülemez; bunlar §4.2.12'nin kalıcı ad
   cümlesine ve §7.9 / ADR-096'ya göre planda yazılır. Başka sahipli tüketici ayrı adımdır; kapalı listedeki kaynağa
   bağlı dosya, ADR-098 ek 5 madde 5 `.claude` yolu ve TL istisnası hariç (§11).
2. **§6 madde 0.** Kod yazmadan önce kendi kodumuzda karşılık aranır: sözleşmeler, `hisar_core`, `apps/shared`, ön yüzde
   `lib/` ve `components/shared/`. Yalnızca izinli yoldan bakılır (B2, §4.1 madde 1, B6). Madde 0 yığını ve çerçeveyi
   geçmez: yığının yeteneğini yeniden yazan kod ya da taban listesindeki ihlalli öğe örnek alınmaz (§1.1 madde 1, §6.1
   Ç2). Hazır çözüm notu kendi kodumuzdaki aramayı da yazar. §6 madde 3 "ancak hiçbiri yoksa yeni kendi kodumuz" diye
   eşitlenir.
3. **§4.2 madde 12.** Taşıma davranışsızdır. Hata yönetimi, doğrulama ve davranış korunur. Aynı commit'te yalnızca
   zorunlu sonuçlar ve planın adıyla yazdığı davranışsız temizlik bulunur. Geçici yeniden dışa aktarım yalnızca B8 ara
   adımıdır; kalıcı olanı §1.1 madde 3 sayılır (paketin kendi yüzü ve TL kararı hariç). Kalıcı saklanan ya da süreçler
   arası çözümlenen ad değişiyorsa taşıma davranışsız sayılmaz. §15 son paragrafı bu maddeye atıf verir.
4. **§1 hedef 4 öncelik cümlesi.** "En küçük doğru değişiklik"te ölçüt önce doğruluktur, uç durumlar dahil. Az kod şunları
   hiçbir zaman azaltmaz: modül sınırı, sözleşme, sözleşme testi, §7, §9 ve tüketiciye ulaşma.
5. `.claude/agents/{planner,auditor,reviewer}.md`, `.claude/skills/{team-workflow,review-format,backend-gates,frontend-gates}`
   ve `CLAUDE.md` bu kararlarla aynı commit'te güncellenir. Mühendis rol dosyaları değişmez: `team-workflow` ve gate'ler
   hepsine önyüklü.

**Gerekçe.** Tüketiciyi plan zamanında ölçmek, sahipler arası iş bölümünü ve adım sırasını tasarım kapısında görünür
kılar; kırık hat sonunda değil, adımda yakalanır. Madde 0 ikinci kopyayı önler ve var olan "üçlü kuralı"nı tamamlar.
Davranışsız taşıma, incelemenin taşınan bloğu değişmemiş olarak görmesini (`git diff --color-moved`) ve davranış
değişikliğinin ayrı commit'te tek başına incelenmesini sağlar. Kalıcı ad uyarısının birincil kaynağı:
langgraph-checkpoint 4.3.0 `langgraph/checkpoint/serde/jsonplus.py` sınıfın modül yolunu saklar
(`_msgpack_default`) ve geri okurken izin listesi denetiminden (`_check_allowed`) sonra içe aktarır (`ext_hook`,
`importlib.import_module(tup[0])`). DBOS adı için ADR-096.

**Yürürlük.** A1 commit'iyle. Kural A1'den sonra TL onayı alan plan sürümlerine uygulanır; A1'den önce UYGUN almış
planların tasarım ve teslim kapısında etki haritası ve taşıma maddeleri aranmaz (TL K7).

**Reddedilenler.**
- Ponytail'i eklenti ya da skill olarak kurmak: ikinci kural kaynağı olur; "shortest working diff wins" ve seviyeler
  §1 / §1.1 ile çelişir; ADR-098'deki ECC emsali.
- `shortcut:` yorumuyla kısa yol borcu: §1.1 kısa yolu yalnızca TL izni ve `YAMA(TL izni: <kayıt>)` ile kabul eder.
- Seviyeler (lite / full / ultra): anayasa seviyeli değil.
- "Eşit büyüklükte uç durumda doğru olanı seç" (Ponytail biçimi): boyutu birinci ölçüt yapar. Yerine madde 4.
- "Değer platformun verdiği biçimde": sınırdaki tip daraltmayı ve doğrulamayı zayıflatacak biçimde okunabilir; kalan
  anlamı §4.2.7 karşılıyor (TL K4).
- "Trivial değişiklik teste gerek duymaz": §9'dan zayıf.
- Plan metnini ya da `Taşıma:` ileti satırını makineyle denetlemek: haritanın doğruluğunu ölçmez, kapanmış planlar
  değişmez. Kaçan tüketiciyi CI tam takımı, pyright, `tsc -b` ve `test_evals_import` zaten yakalıyor.
- Tüketici listesi için yeni betik: tek kullanımlık, `git grep` yeterli.

**Geri dönüş.**
- Yürürlükten sonraki üç plan içinde, haritası olan bir planda yine listede olmayan bir tüketici yüzünden hat sonu ya da
  teslim kırığı çıkarsa yeniden değerlendirilir: tüketiciyi AST ile listeleyen bir araç (`tools/`, devops) ya da plan
  denetimi, TL kararıyla.
- Yük: harita üç kez ölçülür (planner, uygulayan ajan, denetmen) ve listede olmayan tüketici 2. adıma döndürür. TL,
  yürürlükten sonraki ilk üç planda yükü açıkça değerlendirir; orantısız bulursa eşik madde 1'de daraltılır, yalnızca
  taşıma / silme / yeniden adlandırma kalır (TL K2 alternatifi).
- Madde 0 bir planda yığın yerine kendi kodumuzun seçilmesine gerekçe olarak kullanılırsa (denetmen bulgusu), madde 0'ın
  metni yeniden yazılır. Her değişiklik bu ADR'nin eki olur.
```

### 7.2 `docs/ANAYASA.md`

**a. §1 hedef 4 (`docs/ANAYASA.md:33–35`).** Eski:
```markdown
4. **Az kod, doğru mimari.** Yazılmayan kod hatasız ve bakımsızdır. Önce hazır çözüm (§6), sonra en küçük doğru
   değişiklik. Yamalı bohça kabul edilmez: bir özellik mevcut yapıya oturmuyorsa yapı düzeltilir, yanına yama
   eklenmez (§1.1).
```
Yeni:
```markdown
4. **Az kod, doğru mimari.** Yazılmayan kod hatasız ve bakımsızdır. Önce hazır çözüm (§6), sonra en küçük doğru
   değişiklik. **"En küçük doğru"da ölçüt önce doğruluktur** (uç durumlar dahil); boyut ancak doğru seçenekler
   arasında karar verir. Az kod; aşırı tasarım sınırının her zaman gerekli saydığı modül sınırını, sözleşmeyi ve
   sözleşme testini, §7 değişmezlerini, §9 test kapsamını ve değişikliğin bütün tüketicilere ulaşmasını (§10 › Etki
   haritası) hiçbir zaman azaltmaz. Yamalı bohça kabul edilmez: bir özellik mevcut yapıya oturmuyorsa yapı düzeltilir,
   yanına yama eklenmez (§1.1).
```

**b. §4.2 yeni madde 12 (`docs/ANAYASA.md:299`, madde 11'in ardına).** Ekle:
```markdown
12. **Taşıma davranışsızdır.** Taşınan, bölünen, birleştirilen ya da yeniden adlandırılan kod hata yönetimini,
    doğrulamasını ve davranışını korur. Taşıma commit'inde yalnızca taşımanın zorunlu sonuçları (içe aktarma yolları,
    etki haritasındaki tüketiciler — §10, kaynağa bağlı dosyalar, `.claude` yolları — ADR-098 ek 5 madde 5, taban
    taşıma — §15 madde 32) ve planın adıyla yazdığı davranışsız temizlik (madde 8) bulunur; düzeltme ve yeni davranış
    ayrı commit'tir, taşınan koddaki taban ihlali tabanıyla taşınır, düzeltmesi ayrı commit'tedir. Mevcut testler
    yalnızca içe aktarma yolu (ve gerekiyorsa test dosyasının yeri, §9 düzeni) değişerek yeşil kalır. Eski yerde yeniden dışa aktarım yalnızca B8 / §7.9'un işaretli ara
    adımıdır, kaldırma adımı aynı planda; tüketiciyi güncellememek için kalıcı yeniden dışa aktarım §1.1 madde 3'tür
    (paketin kendi yüzü — §4 `contract/`, `ports/` paketinin `__init__`'i — ve TL kararıyla kalıcı istisna hariç).
    Kalıcı saklanan ya da süreçler arası çözümlenen bir ad (DBOS iş akışı / sınıf / kuyruk adı, checkpoint'te saklanan
    sınıf yolu, olay adı, URL, tablo) değişiyorsa taşıma davranışsız sayılmaz; veri ve dağıtım uyumu planda (§8,
    ADR-096, §7.9, B8, ADR-099).
```

**c. §6 sırası ve hazır çözüm notu (`docs/ANAYASA.md:385–398`).** Eski (ilk iki satır):
```markdown
**Kod yazmadan önce, sırayla** (her modülde, özellikle yeni modül ve modül genişlemesinde):

1. **Kullandığımız yığın bunu zaten çözüyor mu?** §8'deki her bileşen: LangGraph / LangChain, LiteLLM, PostgreSQL
```
Yeni:
```markdown
**Kod yazmadan önce, sırayla** (her modülde, özellikle yeni modül ve modül genişlemesinde):

0. **Kendi kodumuzda bu iş zaten var mı?** Modül sözleşmeleri (`modules.<m>.contract`), `hisar_core`, `apps/shared`,
   ön yüzde `lib/` ve `components/shared/`; ortak yardımcı listeleri `backend-gates` / `frontend-gates` › Ortak
   yardımcılar. Varsa çevresindeki kodun kullandığı gibi kullanılır; ikinci kopya yazılmaz (§4.2.7). Yalnızca izinli
   yoldan: başka modülün karşılığı sözleşmesinden (B2; sözleşmede yoksa sahibin adımıyla sözleşmeye çıkar), başka
   özelliğinki `lib` / `components/shared`'e taşınarak (§4.1 madde 1, §4.2.12); iş kavramı `hisar_core`'a taşınmaz
   (B6). Bu adım kendi kodumuzu yığının önüne koymaz: bulunan kod yığının ya da çerçevenin bir yeteneğini yeniden
   yazıyorsa ya da taban listesindeki ihlalli bir öğeyse (§15) örnek alınmaz ve genişletilmez, madde 1'e geçilir ve
   bulgu planda yazılır (§1.1 madde 1 ve §6.1 Ç2 bu adımdan önce gelir).
1. **Kullandığımız yığın bunu zaten çözüyor mu?** §8'deki her bileşen: LangGraph / LangChain, LiteLLM, PostgreSQL
```
Eski (`docs/ANAYASA.md:394`, madde 3'ün ilk satırı):
```markdown
3. **Ancak ikisi de yoksa kendi kodumuz** — en küçük haliyle, port arkasında, ileride hazır çözüme geçilebilecek
```
Yeni:
```markdown
3. **Ancak hiçbiri yoksa yeni kendi kodumuz** — en küçük haliyle, port arkasında, ileride hazır çözüme geçilebilecek
```
Eski (`docs/ANAYASA.md:397–398`):
```markdown
Tasarım kapısında (§10, §12) plan bir **"hazır çözüm notu"** içerir: hangi seçeneklere bakıldı, neden seçildi /
reddedildi. Not yoksa ya da yığında karşılığı olan bir şey yeniden yazılıyorsa denetmen bulgusudur.
```
Yeni:
```markdown
Tasarım kapısında (§10, §12) plan bir **"hazır çözüm notu"** içerir: kendi kodumuzda nereye bakıldı (arama ve
sonucu), hangi seçeneklere bakıldı, neden seçildi / reddedildi. Not yoksa ya da yığında ya da kendi kodumuzda
karşılığı olan bir şey yeniden yazılıyorsa denetmen bulgusudur.
```

**d. §9 "Değişen" tablosu (`docs/ANAYASA.md:636–640`).** Eski:
```markdown
| Sözleşmenin kendisi (B8) | yukarıdakiler + onu kullanan her modülün testleri |
| `hisar_core`, göç altyapısı, bağlama | tam takım |
```
Yeni:
```markdown
| Sözleşmenin kendisi (B8) | yukarıdakiler + onu kullanan her modülün testleri |
| Bir ad taşındı, yeniden adlandırıldı, silindi ya da imzası / davranışı değişti (sözleşme dışında da) | ilk satır + etki haritasındaki (§10) her tüketicinin testleri (tüketici test dosyasıysa kendisi); tür denetimi (`tests/test_type_checking.py`, ön yüzde `tsc -b`) yalnızca taşıma, yeniden adlandırma, silme ve imza değişikliğinde |
| `hisar_core`, göç altyapısı, bağlama | tam takım |
```

**e. §10 adım 2 (`docs/ANAYASA.md:656–657`).** Eski:
```text
2. Plan         (planner)   → modül(ler), sözleşme taslağı (docs/03, docs/02, contract.py), hazır çözüm notu (§6),
                              yama şüphesi varsa "Yama değildir, çünkü …" (§1.1), test planı (§9). docs/ altında.
```
Yeni:
```text
2. Plan         (planner)   → modül(ler), sözleşme taslağı (docs/03, docs/02, contract.py), etki haritası (§10),
                              hazır çözüm notu (§6), yama şüphesi varsa "Yama değildir, çünkü …" (§1.1), test planı
                              (§9). docs/ altında.
```

**f. §10 › Kurallar, yeni madde (`docs/ANAYASA.md:699`, "Uygulamada plan dışına çıkmak gerekirse durulur …" maddesinin
ardına).** Ekle:
```markdown
- **Etki haritası.** Plan var olan bir adın (fonksiyon, sınıf, sabit, modül, dosya, uç, olay, kısıt anahtarı, tablo /
  sütun) yerini, adını, imzasını ya da davranışını değiştiriyor ya da onu siliyorsa her ad için bütün tüketicileri
  ölçümle yazar: arama komutu (`git grep`: ad, modül yolu ve dosya yolu dizgesi — içe aktarma, yol dizgesiyle yükleme,
  testler, fikstürler, `evals/`, yapılandırma, dışa aktarım, `infra/`, CI, alan belgeleri, `.claude/`; dosya ya da
  modül taşımada ayrıca dosya adı ve kaynak / hedef üst dizin öneki — dizin tarayıcıları ve önek listeleri) ve
  sonucu; her tüketici için güncelleyen sahip ve adım, B8 / §7.9 sırası ya da "değişmez, çünkü …". **Hafif yol:**
  yalnızca tanımlandığı dosyada kullanılan ad için tek `git grep` satırı (komut ve "yalnızca bu dosya" sonucu) yeter.
  Dinamik kurulan ad ve saklanan veri (DBOS satırı, checkpoint) `git grep` ile ölçülemez; bunlar §4.2.12'nin kalıcı
  ad cümlesine ve §7.9 / ADR-096'ya göre planda yazılır. Tarihçe (`docs/planlar/`, `docs/denetim/`, `docs/adr/`,
  `evals/reports/`) tüketici değildir; dış uçta dış istemciler listelenemez, ADR-099 ve §13 › Uç nokta geçerlidir, iç
  tüketiciler listelenir. Başka sahipli tüketici iş bölümüne adım olarak girer (§11); kapalı listedeki kaynağa bağlı
  dosya (`team-workflow` › Kaynağa bağlı dosyalar), ADR-098 ek 5 madde 5 `.claude` yolu ve TL istisnası (ADR-098 ek 5
  madde 4) hariç — bunlar kaynağın commit'ine girer. Üretilen şema tüketicileri için ADR-098 ek 2 / ek 3 sırası aynen
  geçerlidir. Uygulayan ajan yazmadan önce haritayı güncel HEAD'de
  yeniden ölçer; listede olmayan tüketici plan dışıdır (yukarıdaki madde) ve yönetici kapanış kararına girmez
  (ADR-098 ek 5 madde 1 a). Yalnızca ekleme yapan plan "Etki haritası: yok (yalnızca ekleme)" yazar (ADR-101).
```

**g. §12 › Neye bakar (`docs/ANAYASA.md:805–808`).** Eski:
```markdown
**Neye bakar:** §1.1 yama yasağı, §2 modül ve tablo sahipliği, §3 sınır kuralları, §4 katman ve boyut, §5 desenlerin
doğru yerde ve doğru kullanımı (idempotency, outbox, saga, kira), §6 önce hazır çözüm ve §6.1 çerçeve kullanımı, §7
değişmezler, §8 yığın tablosuna uyum ve değiştirilebilirlik, §9 test seviyeleri, §16 büyüme yolu, planlanan amaçtan
sapma, gereksiz karmaşıklık ve teknik borç.
```
Yeni:
```markdown
**Neye bakar:** §1.1 yama yasağı, §2 modül ve tablo sahipliği, §3 sınır kuralları, §4 katman ve boyut, §4.2.12
davranışsız taşıma, §5 desenlerin doğru yerde ve doğru kullanımı (idempotency, outbox, saga, kira), §6 önce hazır
çözüm (madde 0 dahil) ve §6.1 çerçeve kullanımı, §7 değişmezler, §8 yığın tablosuna uyum ve değiştirilebilirlik, §9
test seviyeleri, §10 etki haritasının ölçümle ve eksiksiz yazılması (kendisi yeniden ölçer), §16 büyüme yolu,
planlanan amaçtan sapma, gereksiz karmaşıklık ve teknik borç.
```

**h. §13 › Her değişiklik (`docs/ANAYASA.md:826–828`).** Eski parça:
```markdown
yeni tablo bir modüle atanmış;
yeni kalıp §5'teki ihtiyaç noktasında; belge ve sözleşme güncel.
```
Yeni parça:
```markdown
yeni tablo bir modüle atanmış;
yeni kalıp §5'teki ihtiyaç noktasında; etki haritasındaki (§10) her tüketici güncel ya da değişmediği gerekçeli;
belge ve sözleşme güncel.
```

**i. §15 son paragraf (`docs/ANAYASA.md:1064–1065`).** Eski:
```markdown
Yeni kod hedef yapıya (§4) yazılır; mevcut kod plandaki aşamasında ya da dokunulduğunda taşınır. Her taşıma, davranışı
koruyan testlerle ve denetmen teslim kapısıyla yapılır.
```
Yeni:
```markdown
Yeni kod hedef yapıya (§4) yazılır; mevcut kod plandaki aşamasında ya da dokunulduğunda taşınır. Her taşıma davranışsızdır
(§4.2.12); davranışı koruyan testlerle ve denetmen teslim kapısıyla yapılır.
```

### 7.3 `CLAUDE.md` (21–22)

Eski:
```markdown
- **Az kod, doğru mimari; önce hazır çözüm (§6):** önce kullandığımız yığının yeteneği, sonra olgun ve lisansı
  uygun kütüphane, ancak ikisi de yoksa kendi kodumuz. Ajan katmanı LangGraph + LangChain v1 (§6.1). Yama yok.
```
Yeni:
```markdown
- **Az kod, doğru mimari; önce hazır çözüm (§6):** yığının yeteneği ve kendi kodumuzda zaten olan (yığını / çerçeveyi
  yeniden yazmayan sözleşme, ortak yardımcı; ikinci kopya yok), sonra olgun ve lisansı uygun kütüphane, ancak hiçbiri
  yoksa yeni kendi kodumuz. Az kod sınırı, sözleşmeyi, testi ve değişmezleri azaltmaz (§1). Değişen adın bütün
  tüketicileri planda (etki haritası, §10); taşıma davranışsız (§4.2.12). Ajan katmanı LangGraph + LangChain v1
  (§6.1). Yama yok.
```

### 7.4 `.claude/`

**a. `.claude/agents/planner.md` › Plan iskeleti (fence içi, "## Hazır çözüm notu (§6)" satırının ardına).** Ekle:
```text
## Etki haritası (§10)      değişen / taşınan / silinen ad → arama komutu, tüketiciler, güncelleyen sahip ve adım
                             ya da "değişmez, çünkü …"; yalnızca eklemede "yok (yalnızca ekleme)"
```

**b. `.claude/agents/planner.md` › Yazmadan önce madde 4 (`:40–41`).** Eski:
```markdown
4. **Ortak yardımcı:** `backend-gates` / `frontend-gates` › Ortak yardımcılar tablosundaki karşılığı plana adıyla yaz;
   yeni yardımcı ancak ikinci kullanıcısı varsa.
```
Yeni:
```markdown
4. **Önce kendi kodumuz (§6 madde 0):** `backend-gates` / `frontend-gates` › Ortak yardımcılar tablosundaki ve modül
   sözleşmelerindeki karşılığı plana adıyla, aramayı hazır çözüm notuna yaz; yığını yeniden yazan kod ya da taban
   listesindeki ihlalli öğe örnek alınmaz. Yeni yardımcı ancak ikinci kullanıcısı varsa.
```

**c. `.claude/agents/planner.md` › İş bölümü (ilk maddenin ardına).** Ekle:
```markdown
- **Etki haritası iş bölümünü belirler (§10):** her tüketici bir adıma ve sahibine bağlanır; başka sahipli tüketici
  ayrı adım (kapalı listedeki bağlı dosya, `.claude` yolu ve TL istisnası hariç); yalnızca tanımlandığı dosyada
  kullanılan ad için tek `git grep` satırı yeter (hafif yol); tüketicinin testi o adımın hedefli testine girer (§9). Taşıma / bölme
  ayrı, davranışsız adımdır (§4.2.12), davranış değişikliği sonraki adım. Ders: `docs/denetim/2026-11-28-sa2-tasarim.md`
  bulgu 3.
```

**d. `.claude/agents/auditor.md` › Tasarım kapısı madde 4 (`:56–57`).** Eski:
```markdown
4. **Hazır çözüm notu** var mı (§6)? Yığında (LangGraph, LiteLLM, Postgres, Redis, FastAPI, TanStack …) ya da olgun bir
   kütüphanede karşılığı olan bir şey yeniden mi yazılıyor? Önerilen kütüphanenin lisansı ve bakımı uygun mu?
```
Yeni:
```markdown
4. **Hazır çözüm notu** var mı (§6)? Kendi kodumuzda (§6 madde 0: sözleşme, ortak yardımcı), yığında (LangGraph,
   LiteLLM, Postgres, Redis, FastAPI, TanStack …) ya da olgun bir kütüphanede karşılığı olan bir şey yeniden mi
   yazılıyor? Madde 0 yığının önüne geçirilmiş mi? Önerilen kütüphanenin lisansı ve bakımı uygun mu?
```

**e. `.claude/agents/auditor.md` › Tasarım kapısı, yeni madde 12 (madde 11'in ardına).** Ekle:
```markdown
12. **Etki haritası (§10) ve taşıma (§4.2.12):** var olan bir adı değiştiren, taşıyan ya da silen planda her ad için
    arama komutu ve tüketici listesi var mı? Listeyi kendin yeniden ölç (`git grep`: ad, modül yolu, yol dizgesiyle
    yükleme; dosya / modül taşımada dosya adı ve kaynak / hedef üst dizin öneki — dizin tarayıcıları, önek listeleri);
    bu yöntemle bulunan eksik tüketici bulgudur. Dinamik kurulan ad ve saklanan veri `git grep` ile ölçülemez: planda
    §4.2.12 kalıcı ad cümlesine ve §7.9 / ADR-096'ya göre yazılmış mı? Yalnızca tanımlandığı dosyada kullanılan ad tek
    arama satırıyla geçer (hafif yol). Her tüketicinin güncelleyeni, adımı ve hedefli testi yazılı mı; başka sahipli
    tüketici adım olarak var mı (kaynağa bağlı dosya, `.claude` yolu ve TL istisnası hariç)? Kural yalnızca ADR-101
    yürürlüğünden sonra TL onayı alan plan sürümlerine uygulanır. Taşıma ayrı ve davranışsız adım mı; kalıcı ad (DBOS, checkpoint, olay, URL, tablo) değişiyorsa
    uyum planda mı; kalıcı yeniden dışa aktarım var mı (§1.1 madde 3)?
```

**f. `.claude/agents/auditor.md` › Teslim kapısı, yeni madde 12 (madde 11'in ardına).** Ekle:
```markdown
12. **Taşıma ve etki (§4.2.12, §10):** taşıma commit'i davranışsız mı (`git diff --color=always
    --color-moved=dimmed-zebra <sha>^ <sha>`: taşınan bloklar değişmemiş; testler yalnızca içe aktarma yoluyla
    değişmiş)? Commit'lerin dokunduğu tüketiciler etki haritasında mı, haritadaki her tüketici güncellenmiş ya da
    gerekçeyle değişmemiş mi? Geçici yeniden dışa aktarım aşama sonunda kalkmış mı? (ADR-101 yürürlüğünden önce UYGUN almış planlarda bu madde aranmaz.)
```

**g. `.claude/agents/reviewer.md` › İnceleme sırası madde 5.** Eski:
```markdown
5. **Değişen yüzeyin listesi** — FastAPI, React, dış API sözleşmesi, göç (`review-format`).
```
Yeni:
```markdown
5. **Değişen yüzeyin listesi** — FastAPI, React, dış API sözleşmesi, göç, taşıma ve etki (`review-format`).
```

**h. `.claude/skills/team-workflow/SKILL.md` › Akış madde 5 (`:84`).** Eski:
```markdown
5. **Uygulama** — sahip ajan yalnızca UYGUN planın kapsamını yazar; adım başı commit, `Denetim:` satırıyla; push yok.
```
Yeni:
```markdown
5. **Uygulama** — sahip ajan yalnızca UYGUN planın kapsamını yazar; yazmadan önce planın etki haritasını güncel HEAD'de
   yeniden ölçer (§10); adım başı commit, `Denetim:` satırıyla; push yok.
```

**i. `.claude/skills/team-workflow/SKILL.md` › "Dur ve rapor et" (`:94–96`).** Eski parça:
```markdown
**Dur ve rapor et:** plan dışı değişiklik, yeni bağımlılık ya da
teknoloji (§6, §8),
```
Yeni parça:
```markdown
**Dur ve rapor et:** plan dışı değişiklik (etki haritasında olmayan tüketici dahil, §10), yeni bağımlılık ya da
teknoloji (§6, §8),
```

**j. `.claude/skills/team-workflow/SKILL.md` › Görev özeti (fence içi, `Kabul:` satırının ardına).** Ekle:
```text
Etki:       <plandaki etki haritası satırları; yazmadan önce HEAD'de yeniden ölç, listede olmayan tüketici → dur>
```

**k. `.claude/skills/review-format/SKILL.md`, yeni dar liste ("## Göç" bölümünden önce).** Ekle:
```markdown
## Taşıma ve etki (§4.2.12, §10 › Etki haritası)

- [ ] Taşıma / bölme commit'i davranışsız: `git diff --color=always --color-moved=dimmed-zebra` çıktısında taşınan
      bloklar değişmemiş; hata yönetimi, doğrulama, varsayılan değer ve log satırı aynen.
- [ ] Testler yalnızca içe aktarma yolu için değişmiş; beklenti değişmemiş.
- [ ] Dokunulan her tüketici planın etki haritasında; haritada olup dokunulmayan tüketici gerekçeli.
- [ ] Eski yerde yeniden dışa aktarım yok ya da B8 ara adımı olarak işaretli ve kaldırma adımı planda.
- [ ] Sözleşmede ya da ortak yardımcıda karşılığı olan iş yeniden yazılmamış (§6 madde 0).
```

**l. `.claude/skills/backend-gates/SKILL.md` › Geliştirirken (`:33–35`).** Eski:
```markdown
- **Geliştirirken (§9):** değişen modül için
  `uv run pytest -q tests/modules/<m> tests/contracts/<m> tests/test_architecture.py tests/test_modules.py`;
  sözleşme değiştiyse onu kullanan modüllerin testleri de; `hisar_core`, göç altyapısı ya da bağlama değiştiyse tam takım.
```
Yeni:
```markdown
- **Geliştirirken (§9):** değişen modül için
  `uv run pytest -q tests/modules/<m> tests/contracts/<m> tests/test_architecture.py tests/test_modules.py`;
  sözleşme değiştiyse onu kullanan modüllerin testleri de; bir ad taşındı, yeniden adlandırıldı ya da silindiyse etki
  haritasındaki (§10) her tüketicinin testi de (ör. `tests/test_eval_patterns.py`, `tests/test_evals_import.py`: SA
  adım 4'te hedefli koşuda yoktu, toplama kırığı hat sonunda çıktı); `hisar_core`, göç altyapısı ya da bağlama
  değiştiyse tam takım.
```

**m. `.claude/skills/backend-gates/SKILL.md` › Ortak yardımcılar başlığının altı (`:76`, tablodan önce).** Ekle:
```markdown
§6 madde 0: kod yazmadan önce bu tabloda ve modül sözleşmelerinde karşılık aranır; yığını yeniden yazan kod ya da
taban listesindeki ihlalli öğe örnek alınmaz.
```

**n. `.claude/skills/frontend-gates/SKILL.md` › Geliştirirken (`:33–36`).** Eski parça:
```markdown
  `npm run enum-trial -- --remove <Şema>=<değer>`.
```
Yeni parça:
```markdown
  `npm run enum-trial -- --remove <Şema>=<değer>`. Bileşen, hook ya da `lib` dışa aktarımı taşındı, yeniden
  adlandırıldı ya da silindiyse etki haritasındaki (§10) tüketicilerin vitest dizinleri ve `npx tsc -b --noEmit`.
```

**o. `.claude/skills/frontend-gates/SKILL.md` › Ortak yardımcılar başlığının altı (`:41`, tablodan önce).** Ekle:
```markdown
§6 madde 0: kod yazmadan önce bu tabloda karşılık aranır; başka özelliğin kodu `lib` / `components/shared`'e
taşınarak kullanılır (§4.1 madde 1, taşıma davranışsız §4.2.12).
```

---

## 8. Testler

Kod yok. §9 seviyelerinden yalnızca mimari kategorisindeki belge denetimi çalışır: `tests/test_agent_docs.py` (yol,
çapa, skill atfı, önyükleme, sahiplik matrisi) ve `tests/test_modules.py` (§2 tablosunu okur, değişmez). Komutlar
§ 6'da. E2E yok.

## 9. İleride

- Geri dönüş koşulları gerçekleşirse ADR-101 eki çıkar: listede olmayan tüketici yüzünden yeni kırık olursa tüketiciyi
  AST ile listeleyen bir `tools/` aracı (devops, TL kararıyla); harita yükü orantısız çıkarsa eşik daraltılır.
- `docs/vendor/` içine Ponytail metninin kopyalanması önerilmez; kaynak bağlantısı ve SHA ADR-101'de.

## 10. TL kararları

Kayıt `docs/denetim/2026-11-30-tl-karar-et-plan.md`. K1–K7 için TL'nin sözü (aynen): "Hepsi önerildiği gibi
(Önerilen)". Plan için: "4 kuralın hepsini işleyelim". Sürüm 2'de açık soru yok.

| No | Konu | Karar | Reddedilen |
|---|---|---|---|
| K1 | ADR biçimi | Yeni ADR-101 | ADR-055 eki 3, ADR-098 ek 6 |
| K2 | Haritanın eşiği | Yer, ad, imza ya da davranış değişikliği ve silme (hata düzeltmede çağıranlar dahil). **Hafif yol:** yalnızca tanımlandığı dosyada kullanılan ad için tek `git grep` satırı; yalnızca eklemede "yok" (sürüm 2'de metne ve ADR karar 1'e işlendi) | Yalnızca taşıma / silme / yeniden adlandırma (ADR-101 geri dönüşünde yedek) |
| K3 | Listede olmayan tüketici | Dur ve rapor et; yönetici kapanış kararına girmez | Yönetici kararıyla haritaya ekleme |
| K4 | "Değer platform biçiminde" | Alınmaz | §4.2.7'ye dar cümle |
| K5 | "Eşit büyüklükte uç durum" | Ponytail biçimi alınmaz; yerine M4 öncelik cümlesi | Hiç ekleme |
| K6 | Taşıma ayrı commit | Evet | Aynı commit, iletide ayrı başlık |
| K7 | Yürürlük ve kapsam | Önce inceleme, sonra tek A1; kural A1'den sonra TL onayı alan plan sürümlerine (sürüm 2'de ADR-101 "Yürürlük" satırına ve `auditor` maddelerine işlendi) | Önce commit; açık planlara hemen |

**Hız kaygısı (TL: "iyice yavaşlamamalıyız"):** iki daraltma açıkça yazıldı. (1) Hafif yol: dosya içi ad için tek arama
satırı, ayrı tüketici tablosu yok. (2) Tür denetimi (pyright testi, `tsc -b`) yalnızca taşıma, yeniden adlandırma,
silme ve imza değişikliğinde hedefli koşuya girer; yalnızca davranış değişikliğinde girmez. Tam koşu yine yalnızca
sonda (TL 2026-11-25). ADR-101 geri dönüşü: TL ilk üç planda yükü değerlendirir.

## 11. İzleme

| İstek | Madde |
|---|---|
| "anayasamıza ekleyelim" | § 7 önerilen metin, A1 |
| "ana yasada başka bir kural setimiz ile çelişmesin" | § 4.1–4.4 çelişki tabloları; "olası çelişki" satırlarının her biri metinde kapatıldı (§6 madde 0: §1.1 / §6.1 / B2 / B6; §4.2.12: §4.2.6, kalıcı ad; M1: yönetici kapanış kararı) |
| "ana yasa da daha önemli bir maddeyi ezmesin" | M4 (§1 hedef 4 öncelik cümlesi), §6 madde 0'daki "yığının önüne koymaz", "en kısa diff" ve `shortcut:` reddi (§ 2), §9 satırı eklenir ama eski satır silinmez |
| Yönetici: etki haritası | M1: § 7.2 e, f, d, g, h; `.claude` § 7.4 a, c, e, h–l, n |
| Yönetici: kod tabanında var mı | M2: § 7.2 c; § 7.4 b, d, m, o; `CLAUDE.md` |
| Yönetici: taşıma kuralı | M3: § 7.2 b, i; § 7.4 c, f, k |
| Yönetici: isteğe bağlı küçükler | K4 (alınmadı), K5 → M4 |
| Yönetici: alınmayacaklar | § 2 (`shortcut:`, seviyeler, kurulum) ve ADR-101 Reddedilenler |
| Yönetici: süreç, ADR, rol / skill güncellemeleri, makine denetimi | § 4.5, § 4.6, § 5, K1, K7 |

### Şart → madde (sürüm 1 kaydı, `docs/denetim/2026-11-30-et-anayasa.md`)

| Şart / öneri | Madde (sürüm 2) |
|---|---|
| 1 — sahiplik istisnaları | § 7.2 f ("kapalı listedeki kaynağa bağlı dosya …, `.claude` yolu ve TL istisnası hariç"); ADR-101 karar 1; § 7.4 c, e |
| 2a — K2 hafif yolu | § 7.2 f "Hafif yol"; ADR-101 karar 1; § 7.4 c, e; § 10 |
| 2b — K7 yürürlük | ADR-101 "Yürürlük"; § 7.4 e ve f (yürürlük öncesi planlarda aranmaz) |
| 3 — `git grep`'in sınırı | § 7.2 f (dosya adı + üst dizin öneki; dinamik ad ve saklanan veri → §4.2.12, §7.9 / ADR-096); ADR-101 karar 1; § 7.4 e |
| 4 — `CLAUDE.md` öncelik sırası, §6 madde 3 | § 7.3 (sıra kalktı, önerilen biçim); § 7.2 c (madde 3 "Ancak hiçbiri yoksa yeni kendi kodumuz"); ADR-101 karar 2 |
| 5 — §9 satırı | § 7.2 d ("ilk satır + …"; tür denetimi yalnızca taşıma / yeniden adlandırma / silme / imza) |
| 6 — tarihçe | § 7.2 f (`evals/reports/` eklendi) |
| Öneri: jsonplus alıntısı | § 1.3 ve ADR-101 Gerekçe (msgpack yolu, `ext_hook`, `_check_allowed`) |
| Öneri: test dosyası yeri | § 7.2 b ("ve gerekiyorsa test dosyasının yeri, §9 düzeni") |
| Öneri: "taban listesindeki ihlalli öğe" | § 7.2 c; ADR-101 karar 2; § 7.4 b, m; § 4.2 tablosu |
| Öneri: ilk üç planda yük | ADR-101 Geri dönüş |

## 12. Sürüm notu

Sürüm 1 (2026-11-30): ilk taslak.

Sürüm 2 (2026-11-30): anayasa incelemesi ŞARTLI UYGUN (`docs/denetim/2026-11-30-et-anayasa.md`), 6 şart ve 4 öneri
işlendi (§ 11 "Şart → madde"). TL kararları K1–K7 § 10'a tablo olarak yazıldı. Değişen bölümler: Durum, § 1.3, § 4.2
tablosu, § 7.1 (ADR-101 karar 1, 2; Gerekçe; Yürürlük; Geri dönüş), § 7.2 b, c, d, f, § 7.3, § 7.4 b, c, e, f, m,
§ 10, § 11.
