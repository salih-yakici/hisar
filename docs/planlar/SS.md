# SS — Süreç sadeleştirme: kısa plan, az sürüm, az soru; denetim kapıları aynen

**Durum: sürüm 2 (2026-12-04). Sürüm 1 @ dd28f040 anayasa incelemesi ŞARTLI UYGUN
(`docs/denetim/2026-12-04-ss-anayasa.md`); dört bulgu ve öneriler işlendi (sıkılaştırma; K1–K3 değişmedi), şart tablosu
§ "Şart → madde (sürüm 1 kaydı)".** TL onayı (sürüm 1): 2026-12-04 — "Yönetici, kapalı listeyle (Önerilen)" /
"Beklemesin, teslimde doğrulansın (Önerilen)" / "Yalnız önemli olanlar (Önerilen)". TL onayı (sürüm 2): 2026-12-04 —
"Evet, gönder (Önerilen)". Dal `claude/surec` (main 561cfe74). Kod yok; anayasa, ADR ve `.claude` metin değişikliği. Metin farkı:
`docs/planlar/SS-anayasa.md` (taslak sürüm 2).

## Sayfa 1 — TL için (karar belgesi)

**TL'nin sözleri (2026-12-03, aynen):** "Bizim her iş 10 tane sürüme dönüşüyor, arada bende artık kayboluyorum. …
Bu durum normal mi yapımıza güvenebilir miyim?" · "Evet bg bittikten sonra süreci sadeleştirelim. Döngüler çok uzun,
yapı büyüdüğü için kod kontrolünü kaybetmeyelim ama, denetim olsun yine ama." · "Süreci sadeleştirelim."

**Neden (BG'de ölçüldü):**

- 10 plan sürümü ve 10 tasarım turu, 2 teslim turu yaşandı. Aralıktaki 33 commit'in 27'si yalnızca plan ya da kayıt,
  6'sı kod (`git rev-list d11c0db4..561cfe74`).
- Sürümlerin yalnızca üçü TL'nin gerçek kararıydı: sürüm 1, sürüm 5 (adım 4 çıktı, adım 5'in kapısı) ve sürüm 8
  (sadeleştirme).
- Denetmenin değerli bulguları üç sürümde geldi (2, 3, 4): ölçümün yanlış sayması, checkpoint'e giren alan ve
  dayanaksız kanıt tablosu. Bunlar kalmalı.
- Kalan sürümler iki türdendi:
  - Uygulamada çıkan bir test beklentisi ya da belge cümlesi (sürüm 9, 10). Her biri yeni plan, yeni TL onayı ve yeni
    denetim turu demekti.
  - Yöneticinin genişlettiği kapsam (K8 genel kuralı, sürüm 6–7). Sürüm 8'de TL kararıyla geri alındı.
- TL'ye 10 plan onayı ve en az 14 karar sorusu gitti. YI ve BB'de de üçer tasarım turu oldu.

**Yapımıza güvenebilir misiniz:** kod tarafında evet. Kapılar hataları yakaladı:

- YI'da denetmen, yapılmamış yazmayı "yapıldı" sayan tanımı koddan önce buldu.
- BG'de teslim kapısı, yöneticinin yetkisiz iki kararını buldu.

Sorun karar katmanında. Önemli karar, küçük onayların arasında gözden kaçabiliyor.

**Ne değişir (KALIR listesi aynen kalır):**

- **Kalan:** tasarım kapısı (koddan önce), hat sonu reviewer, tek tam koşu, teslim kapısı, TL onayıyla commit ve push,
  kayıt ve CI denetimi (`tl_approval.py` değişmez), veto alanları, sahiplik, yama yasağı ve değişmezler.
- **1. Plan iki parça olur.** İlk sayfa sizin içindir: ne, neden, en çok 3 karar sorusu (her biri öneriyle), kabul
  ölçütü, adımlar ve sahipler, risk. Teknik ek denetmen içindir.
- **2. Yeni plan sürümü yalnızca önemli değişiklikte açılır.** Önemli değişiklik şunlardır: amaç ya da iş listesi,
  kabul ölçütü, dış yüzey, veri, güvenlik, bağımlılık, hazır çözüm seçimi ya da yama.
- **3. Uygulamada çıkan küçük işler yöneticinin kayıtlı kararıdır (K1).** Bunlar test beklentisi, belge cümlesi ya da
  çağıran kod olabilir. Yönetici her birini kayda yazar ve iş sonunda size tek listeyle raporlar.
- **4. Ara konular tek soruyla çözülür.** Kullanıcıya görünen bir metin gibi konularda size tek soru gelir. Yeni plan
  sürümü açılmaz.
- **5. Denetmenin küçük bulgusu kodu bekletmez (K2).** Karar "UYGUN, teslim notlu" olur ve not teslimde doğrulanır.
  Büyük bulguda bugünkü gibi kod durur.
- **6. Etki listesi planda kısalır (K3).** Planda yalnızca kırılabilecek yerler ve sözleşme tüketicileri yazılır;
  testleri ve belgeleri ajan uygulamada bulur, reviewer ve teslim kapısı denetler.
- **Sürüm 2:** denetmen kuralları sıkılaştırdı: küçük işte test zayıflatılamaz, çağıranlar her işte aranır.
- **7. Yönetici kapsamı kendiliğinden genişletmez.** Genişletme önerisi önce size ayrı soru olarak gelir.
- **8. Tur sınırı:** tasarımda üçüncü tur gerekirse size tek soru gelir: "böl / daralt / devam".
- **9. İş sonunda tek özet gelir.** Özette yapılanlar, yönetici kararları, açık riskler ve ölçüm bulunur.

**Kabul ölçütü:** sonraki üç planda iş başına en çok 2 plan sürümü ve en çok 2 tasarım turu. TL'ye plan başına en çok
3 karar sorusu, uygulama boyunca en çok 1 ara soru. Teslim kapısı yöneticinin yetki dışı kararını yakalarsa o tür karar
yeniden TL'ye döner (geri dönüş koşulu, ADR-102 taslağı).

**Kararlarınız (3):**

- **K1 — Uygulamada çıkan küçük işler kimin kararı?**
  - Öneri: kalıcı olarak yöneticinin olsun. Kapalı bir liste olacak: test beklentisi, belge cümlesi, çağıran kod, plan
    metniyle gerçekleşenin davranışsız farkı.
  - Her karar kayda ve commit satırına yazılır, teslimde size tek tabloyla gelir. Kullanıcıya görünen metin ve ölçüm
    yöntemi gibi ara konular size tek soru olarak gelir, plan sürümü açılmaz.
  - Alternatif: bugünkü kural (ADR-098 ek 5). Bu kuralda her plan için ayrı yetki kaydı gerekir; listede olmayan her
    tüketici yeni sürüm açar.
- **K2 — Denetmenin küçük bulguları kodu bekletsin mi?**
  - Öneri: "UYGUN, teslim notlu". Denetmen yalnızca uygulamada kapanabilecek bulguları (eksik test satırı, belge
    cümlesi, liste tamamlama) not yazar ve kodu açar; teslim kapısı her notu tek tek doğrular.
  - "ŞARTLI UYGUN kod izni değildir" kuralı aynen kalır. CI betiği de değişmez.
  - Alternatif A: ŞARTLI UYGUN kod izni olsun. Bunun için betik, anayasa ve `CLAUDE.md` değişir; büyük şart da kodu
    başlatır, bu yüzden daha gevşektir.
  - Alternatif B: bugünkü gibi kalsın.
- **K3 — Planda etki listesi ne kadar ayrıntılı olsun?**
  - Öneri: planda yalnızca taşınan, silinen, adı ya da imzası değişen adların bütün tüketicileri yazılır. Davranışı
    değişen adda ise yalnızca sözleşme, dış yüzey, üretilen şema, saklanan veri ve başka modül tüketicileri yazılır.
  - Aynı değişikliğin testleri, eval betikleri ve belgeleri uygulamada bulunur. ADR-101'in kendi geri dönüş maddesi bu
    değerlendirmeyi öngörüyor.
  - Alternatif: ADR-101'in dar seçeneği, yani yalnızca taşıma, silme ve ad değişikliği. Daha da kısadır ama sözleşme
    davranışı değişikliğini kaçırır.

**Adımlar:**

| Adım | İş | Sahip |
|---|---|---|
| 0 | Bu plan ve `SS-anayasa.md` TL onayıyla commit; denetmen anayasa incelemesi (§12) | planner yazar; yönetici commit'ler; auditor |
| A1 | Onaylı metinler tek commit'te: ANAYASA §10/§12, ADR-102, `.claude` (team-workflow, planner, auditor, review-format), `docs/denetim/README.md`, `CLAUDE.md` | yönetici (ajan dışı dosyalar, TL onayıyla) |

**Risk:** yönetici yetkisi kötü kullanılırsa kontrol azalır. Bunu üç şey dengeler: kapalı liste, her kararın kaydı ve
teslim kapısının tek tek denetimi. Liste dışı karar teslimde bulgu olur ve o tür karar yeniden TL'ye döner.

---

## Teknik ek (denetmen için)

### Bugün (ölçüldü, HEAD 561cfe74)

**BG sürüm sınıflaması** (`docs/planlar/BG.md` Durum; kayıtlar `docs/denetim/2026-12-03-bg-*.md`):

| Sürüm | Tetik | Tür | Yeni kurala göre |
|---|---|---|---|
| 1 | İlk plan | Karar (K1–K7) | Sürüm 1 |
| 2 | Tasarım Ş1–Ş8 + bulgu 9 | Ş3 (ölçüm tespiti), Ş4 (checkpoint kalıcı ad), Ş6, Ş8 gerçek; Ş1, Ş2, Ş5, Ş7, bulgu 9 harita / tablo satırı | Sürüm 2 (gerçek bulgular); harita satırları teslim notu |
| 3 | Ş9–Ş11 | Ş9 ölçüm doğruluğu (gerçek); Ş10 harita; Ş11 gerekçe | Sürüm 2 içinde ya da teslim notu |
| 4 | Ş12 | Kanıt tablosu düzeltmesi (§6 yetenek iddiası) | Teslim notu |
| 5 | TL kararları + iki uygulama tüketicisi | Adım 4 çıkar, adım 5 kapısı: karar; `test_eval_compaction.py` ve `ToolTrace`: tüketici | Karar: TL kararı kaydı; tüketici: yönetici uygulama kararı |
| 6–7 | K8 (a) genel kural, Ş13, Ş14 | Yönetici kaynaklı kapsam genişlemesi | Önce TL'ye ayrı soru; plana girmez |
| 8 | TL sadeleştirmesi | Karar (kapsam geri alındı) | Gerekmezdi |
| 9 | Adım 5'te iki uygulama tüketicisi (test beklentisi, docs/19 sırası) + 8. tur DÜŞÜK | Tüketici / belge | Yönetici uygulama kararı |
| 10 | Teslim Ş15 (tek etiket a7128f56, özet tespiti afa68944, test satırı 66b14974) | Kullanıcıya görünen metin + ölçüm yöntemi + plan metni farkı | Etiket ve ölçüm yöntemi: TL tek soru (kayıt); test satırı: uygulama kararı |

- **Sayılar:** BG için 10 tasarım kaydı, 2 teslim, 2 hat sonu, 2 ai-quality veto, 3 TL karar kaydı. Plan dosyası 748
  satır. YI'da 3 tasarım turu (`2026-12-03-yi-tasarim{,-2,-3}.md`), BB'de 3 tur
  (`2026-12-03-bb-tasarim{,-2,-3}.md`).
- **Denetmen bulgu türleri:** BG tasarım bulgularının çoğu `[ANAYASA §10 Etki haritası, ADR-101]` etiketli (tur 1:
  9 bulgudan 5'i; tur 2: 3'ten 1'i; tur 5: 1/1; tur 6: 2/2). Gerçek doğruluk bulguları da var: BG Ş3, Ş4, Ş9, YI
  tur 1 bulgu 1 (§7.8) ve YI tur 2 YÜKSEK.
- **Sürüm açtıran mekanizma:** `.github/scripts/tl_approval.py:30` yalnızca `KARAR: UYGUN`'u kabul eder; `:79–90`'a
  göre plan, `PLAN SÜRÜMÜ` SHA'sından beri değişmemiş olmalı. Bu yüzden plana yazılan her tüketici satırı yeni sürüm,
  yeni TL onayı ve yeni denetim demek. `Yönetici kararı:` satırını betik denetlemez (`git grep -n "Yönetici" -- .github`
  boş). Önerinin hiçbir maddesi betiği değiştirmez.
- **Bugünkü kurallar:**
  - ANAYASA §10 › "TL'ye ulaşılamıyorsa", "ŞARTLI UYGUN kod izni değildir", "Uygulamada plan dışına çıkmak
    gerekirse durulur", "Etki haritası" (listede olmayan tüketici plan dışıdır ve kapanış kararına girmez).
  - ADR-098 ek 5 madde 1: plan başına TL yetkisi; (c) listesinde "kabul ölçütü ve test planı" ile "kullanıcıya görünen
    davranış" var.
  - ADR-101 Geri dönüş: "TL, yürürlükten sonraki ilk üç planda yükü açıkça değerlendirir; orantısız bulursa eşik madde
    1'de daraltılır". BG bu üç plandan biridir; K3 bu değerlendirmedir.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Küçük bulguda kodu bekletmemek | (a) ŞARTLI'yı kod izni yapmak; (b) UYGUN + "TESLİM NOTLARI" bölümü; (c) bugünkü | (b): `tl_approval.py` DECISION regex'i (`:30`) ve test `backend/tests/test_tl_approval_check.py` değişmez; ayrım denetmenin bulguyu sınıflamasında |
| Uygulamada çıkan tüketiciyi plansız kaydetmek | (a) plan sürümü (bugün); (b) ADR-098 ek 5 kayıt + `Yönetici kararı:` satırı; (c) yeni betik | (b) var olan mekanizma; kapsam ve kalıcılık genişler, yeni araç yok |
| Etki haritası yükü | ADR-101 geri dönüş seçeneği (yalnızca taşıma / silme / ad); AST aracı (ADR-101'de reddedildi); öneri (kıran + sözleşme tüketicisi) | Öneri: ADR-101'in geri dönüş maddesinin uygulaması; kaçan test kırığını CI tam takımı, pyright, `tsc -b` yakalıyor (ADR-101 Reddedilenler) |
| Kendi kodumuz (§6 madde 0) | `team-workflow` › Kayıt ve trailer, `docs/denetim/README.md` adlandırma | Yeni ileti satırı yalnızca `Tüketici:` (bilgi; betik denetlemez); başka yeni biçim yok |

### Etki haritası (§10) — değişen metinler ve tüketicileri

Arama: `git grep -n "<ifade>" -- docs/ANAYASA.md CLAUDE.md .claude docs/denetim/README.md .github docs/adr/README.md`.

| İfade | Tüketiciler (ölçüldü) | Güncelleme |
|---|---|---|
| "kapanış karar" / "ek 5 madde 1" | `docs/ANAYASA.md:700,739`; `.claude/skills/team-workflow/SKILL.md:99–105,166`; `.claude/agents/auditor.md:124–125`; `docs/denetim/README.md:22–23`; `docs/adr/README.md:4905–4958,5076` | A1; ADR metni değişmez, ADR-102 ile değiştiği işaretlenir (ek 1'deki "[ek 3 ile daraldı]" emsali) |
| "ŞARTLI UYGUN kod izni değildir" | `docs/ANAYASA.md:719`; `CLAUDE.md:31`; `.claude/skills/team-workflow/SKILL.md:83`; `.claude/agents/auditor.md:154`; `.claude/agents/frontend-engineer.md:27`; `.github/scripts/tl_approval.py:90`; `docs/adr/README.md:2262` | Değişmez, çünkü K2 önerisi kuralı korur; yalnızca ANAYASA §10 / §12 ve `auditor.md` › Karar'a "UYGUN, teslim notlu" eklenir |
| "Etki haritası" / "etki haritası" | `docs/ANAYASA.md:725–740`; `CLAUDE.md:23–24`; `.claude/agents/planner.md:59,90`; `.claude/agents/auditor.md:77,134`; `.claude/skills/review-format/SKILL.md:93,98`; `.claude/skills/team-workflow/SKILL.md:84,95,118`; backend-gates `:35–36`, frontend-gates `:37` | A1. backend-gates ve frontend-gates değişmez, çünkü yalnızca taşıma / ad değişikliği tüketicisini anıyorlar ve bunlar planda kalıyor |
| §9 tablosu "etki haritasındaki (§10) her tüketicinin testleri" | `docs/ANAYASA.md:663` | A1 (taslak 3g): uygulamada bulunan tüketicilerin testleri de |
| §12 "etki haritasının ölçümle ve eksiksiz yazılması" | `docs/ANAYASA.md:849` | A1 (taslak 4): ADR-102 madde 4 eşiğine göre |
| §13 "kapsam planla aynı", "etki haritasındaki (§10) her tüketici güncel" | `docs/ANAYASA.md:867–870` | A1 (taslak 4b): kayıtlı uygulama kararları, (B) kayıtları, `Tüketici:` satırları kapsama girer |
| Teslim kapısı madde 1 "Kapsam, UYGUN kararı verilen plan sürümüyle aynı mı?" | `.claude/agents/auditor.md` › Teslim kapısı madde 1 | A1 (taslak 8a2): aynı ek |
| ADR-101 gövdesi "Yönetici kapanış kararına girmez (ADR-098 ek 5 madde 1 a)" | `docs/adr/README.md:5076` | Gövde değişmez; madde 1 işareti bu cümleyi de anar (taslak 2) |
| Plan iskeleti | `.claude/agents/planner.md:51–68` (`text` çiti, şablon; çapa denetimi yok) | A1 |
| Denetmen Rapor biçimi | `.claude/agents/auditor.md` › Rapor; `docs/denetim/README.md:7` (içerik listesi) | A1; `KARAR:` satırı aynı kalır (`tl_approval.py` ilk iki satırı okur) |
| `.claude` dosyalarının yol, çapa ve çit denetimi | `backend/tests/test_agent_docs.py` (yol var mı, çit çapası tam bir kez, `.claude/skills/<ad>` atfı) | A1'de yeni çit eklenmez; yeni yol yalnızca `docs/planlar/SS.md` ve `docs/adr/README.md` |
| Hafıza notları (depo dışı) | `no-code-without-gate`, `plan-scope-vs-tl-exception`, `et-impact-map-rule`, `review-each-commit` | Yönetici, A1'den sonra |

### Tasarım

**Kurallar (ADR-102 taslağı, metin `SS-anayasa.md`):**

- **R1 — Plan biçimi.** Plan iki bölümdür:
  - **Sayfa 1 (TL için):** ne, neden, kapsam dışı, en çok 3 karar sorusu (önerili), kabul ölçütü, adım → sahip, risk.
  - **Teknik ek:** Bugün, hazır çözüm, etki haritası, tasarım, adımlar, doğrulama, izleme.
  - Durum satırı tek satırdır; sürüm geçmişi sonda durur.
  - TL'ye 3'ten çok karar sorusu çıkıyorsa plan bölünür.
- **R2 — Uygulamada çıkan değişikliğin üç yolu** (ANAYASA §10 › "Uygulamada plan dışına çıkmak gerekirse"):
  - (A) **Yönetici uygulama kararı** (kalıcı yetki, plan başına TL kaydı gerekmez). Kapsamı:
    - ADR-098 ek 5'in bugünkü üç türü;
    - planlanan değişikliğin uygulamada bulunan tüketicisi: içe aktarma, çağıran, test beklentisi (planlanan davranıştan
      türeyen, zayıflatmadan), belge cümlesi, eval betiği;
    - plan metniyle gerçekleşen arasındaki davranışsız fark (satır no, commit sırası).

    Kayıt kuralı:
    - Aynı sahibin kendi yolunda: kayıt dosyası yok, commit iletisinde `Tüketici: <yol> — <neden>`.
    - Başka sahipli ya da plan metni farkı: `yonetici-karar` kaydı, `Yönetici kararı:` satırı, o sahibin adımı (sahiplik
      değişmez).

    Veto alanı ve dış yüzey onayı commit başına kalır. İş sonunda hepsi TL'ye tek tabloyla raporlanır; (B) kayıtları
    aynı tabloda ayrı sütunda.
  - (B) **TL tek soru, plan sürümü yok:** amaç, iş listesi ve kabul ölçütü aynı kalırken yöneticiye kapalı ama küçük
    konular. Örnek: kullanıcıya görünen metin; kabul ölçütünü ve veto alanındaki eşiği / seti değiştirmeyen ölçüm
    ayrıntısı; teste ekleme. Kayıt
    `<tarih>-tl-karar-<plan>-<konu>.md`; teslim kapısı denetler.
  - (C) **Yeni plan sürümü + tasarım kapısı:** amaç ya da iş listesi, kabul ölçütü, kullanıcıya görünen davranış
    (yalnızca metni (B)), dış yüzey, veri ve saklanan ad, güvenlik / kiracı / yetki, veto alanında eşik / set / ölçüm
    tabanı, bağımlılık ve teknoloji, §6 seçimi, yama, sahiplik istisnası, kural kapsamı, planın sabitlediği ad ve yol.
  - Hiçbir yol şunlara izin vermez: test silme ya da atlama; test beklentisini zayıflatmak (assert kaldırma ya da
    gevşetme, skip / xfail, toleransı genişletme) ya da planlanan testi daraltmak (seviye, kapsam); kabul ölçütünü
    gevşetme; kapı atlatma; denetmen kararını yorumlama. Tür belirsizse (C) geçerlidir.
- **R3 — Teslim notlu UYGUN.** Denetmen, yalnızca R2 (A) / (B) türünde kalan bulgularda `KARAR: UYGUN` ve "TESLİM
  NOTLARI" listesi yazar (eksik test, belge ya da tablo satırı, gerekçe cümlesi). Ölçüt: notun karşılanması tek yol
  bırakır; planın davranış, kabul ölçütü, test seviyesi ya da etki haritasının zorunlu tür cümlesini değiştirmez;
  değiştiriyorsa ŞARTLI UYGUN. Sahip ajan notları uygulamada karşılar; teslim kapısı her notu tek tek doğrular. (C)
  türü bulgu ŞARTLI UYGUN ya da UYGUN DEĞİL olur ve kod izni değildir (bugünkü gibi). Geri dönüş: teslimde karşılanmamış
  ya da (C) çıkan not türü teslim notundan çıkar.
- **R4 — Etki haritası eşiği** (ADR-101 madde 1, kendi geri dönüş maddesiyle):
  - Taşıma, silme, ad ya da imza değişikliğinde bütün tüketiciler planda yazılır (bugünkü gibi).
  - Davranış değişikliğinde planda yalnızca şu tüketiciler yazılır: sözleşme (`contract`), dış yüzey, üretilen şema,
    saklanan veri, başka modül ya da süreç (`apps/`) ve başka sahipli tüketici.
  - Aynı değişikliğin çağıran / içe aktaran, test, eval ve belge tüketicileri uygulamada sahip ajanca `git grep` ile
    zorunlu olarak aranır; testleri adımın hedefli testine girer (§9 tablosu da buna göre). Bunlar R2 (A)
    kapsamındadır; reviewer ve teslim kapısı denetler. §13 ve teslim kapısı madde 1'deki "kapsam planla aynı" ölçütü
    kayıtlı uygulama kararlarını, (B) kayıtlarını ve `Tüketici:` satırlarını kapsar.
  - "Listede olmayan tüketici plan dışıdır" kuralı yalnızca planda yazılması zorunlu olan türler için kalır.
- **R5 — Tur ve soru sınırı:**
  - Hedef plan başına en çok 2 sürüm ve en çok 2 tasarım turudur.
  - Üçüncü tur gerekirse yönetici, denetim turundan önce TL'ye tek soru sorar: "böl / daralt / devam".
  - Uygulama boyunca TL'ye yalnızca R2 (B) / (C) soruları gider.
  - İş sonunda TL'ye tek özet verilir: yapılan, uygulama kararları tablosu, açık riskler, ölçüm.
- **R6 — Kapsam.** Yönetici ve planner, TL isteğini aşan öneriyi (genelleme, yeni kural, komşu iş) plana koymaz.
  Öneri TL'ye ayrı soru olarak, maliyetiyle (adım sayısı) gider; onaylanmazsa "Sonraya"ya yazılır.

**Yama değildir, çünkü:** kapı kaldırılmıyor, yeri ve sıklığı değişiyor. Tasarım kapısı ve teslim kapısı aynı soruları
sorar. Teslim kapısı ayrıca bütün uygulama kararlarını ve teslim notlarını tek tek denetler. CI denetimi aynen kalır.

**Kapı daralması (denetmenin bakacağı yer, `auditor.md` › Anayasa incelemesi madde 1):** R2 (A) ve R3, doğrulamanın
bir kısmını koddan önceden teslime taşır. Sınırlar:

- (C) listesi kapalıdır.
- Belirsiz durumda (C) geçerlidir.
- Teslim bulgusunda o tür karar TL'ye döner (geri dönüş).
- Hat sonu reviewer ve tek tam koşu kaçan tüketiciyi yakalamaya devam eder.

### Adımlar

1. **Adım 0 — plan onayı ve anayasa incelemesi.**
   - `SS.md` ve `SS-anayasa.md`, TL onay satırıyla tek commit'te yazılır (yönetici).
   - Auditor taslağı anayasa değişikliği incelemesiyle okur (§12; emsal: SON, anayasa incelemesi tasarım turuyla
     birlikte).
   - Kayıt `docs/denetim/<tarih>-ss-anayasa.md`. ŞARTLI ise şartlar taslak sürüm 2'ye işlenir. Bu, R5'e göre en çok
     ikinci turdur.
2. **A1 — yürürlük commit'i** (yönetici, ajan dışı dosyalar, TL onayıyla; metin taslaktan harfiyen).
   - Dosyalar:
     - `docs/ANAYASA.md`
     - `docs/adr/README.md`
     - `CLAUDE.md`
     - `.claude/skills/team-workflow/SKILL.md`
     - `.claude/agents/planner.md`
     - `.claude/agents/auditor.md`
     - `.claude/skills/review-format/SKILL.md`
     - `docs/denetim/README.md`
   - Test:
     - `cd backend && uv run --frozen pytest -q tests/test_agent_docs.py tests/test_tl_approval_check.py` (çıkış kodu
       0; yol, çapa ve skill atfı);
     - ardından tek başına `python3 .github/scripts/tl_approval.py origin/main HEAD`.
   - Belge: ADR-102 ve bu planın İzleme tablosu.
3. **Yürürlük:** A1'den sonra TL onayı alan plan sürümleri yeni kurala uyar. Kapanmış planlar (BG, YI, BB) tarihçedir.

### Anayasa / ADR etkisi

- Yeni ADR-102. ADR-098 ek 5 madde 1'i ve ADR-101 madde 1'i değiştirir; ikisinde de "[ADR-102 ile değişti]" işareti
  bulunur.
- ANAYASA §10 ve §12'de metin değişir. §11 rol tablosu değişmez.

### Doğrulama

- A1 commit'inde `test_agent_docs.py` ve `test_tl_approval_check.py` yeşil, `tl_approval.py` 0. Kod değişmediği için
  tam koşu ve teslim kapısı gerekmez; kapı anayasa incelemesidir (§12).
- **Ölçüm, sonraki üç plan:** plan sürümü, tasarım turu, TL karar sorusu ve ara soru sayısı, uygulama kararı sayısı,
  teslimde yetki dışı karar bulgusu. Yönetici bunları her planın iş sonu özetine yazar. Üçüncü planın sonunda TL
  değerlendirir (ADR-102 geri dönüş).

### İzleme

| TL isteği | Madde |
|---|---|
| "her iş 10 tane sürüme dönüşüyor" | R2 (A, B), R3, R5; kabul ölçütü ≤2 sürüm |
| "arada bende artık kayboluyorum" | R1 sayfa 1, R5 iş sonu tek özet, ≤3 karar sorusu |
| "Yanlış birşey yapıp yapmadığımızdan emin olamıyorum" | R6 (kapsam önce TL'ye); R2 (C) kapalı liste; teslimde uygulama kararı tablosu |
| "Döngüler çok uzun" | R3, R4, R5 |
| "kod kontrolünü kaybetmeyelim", "denetim olsun yine" | KALIR listesi; R3'te teslim kapısı notları tek tek doğrular; `tl_approval.py` değişmez |
| Görev: "en çok 3 TL sorusu, her birinde öneri" | K1–K3 |

### Şart → madde (sürüm 1 kaydı, `docs/denetim/2026-12-04-ss-anayasa.md`)

| Şart / öneri | Madde |
|---|---|
| Bulgu 1 — (C)'ye kullanıcıya görünen davranış, veto alanında eşik / set / ölçüm tabanı, planın sabitlediği ad ve yol; test beklentisini zayıflatma / planlanan testi daraltma yasağı; (B) ölçüm ayrıntısı daraltıldı | R2 (B), (C), yasaklar; taslak 1 (ADR madde 2), 3b, 6b |
| Bulgu 2 — uygulamada zorunlu arama: çağıran / içe aktaran, test, eval, belge | R4; taslak 1 (ADR madde 4), 3f, 6a, 6c |
| Bulgu 3 — §9 `:663`, §13 `:867–870`, auditor teslim madde 1 | Etki haritası (yeni satırlar), R4; taslak 3g, 4b, 8a2 |
| Bulgu 4 — teslim notu ölçütü ve geri dönüş | R3; taslak 1 (ADR madde 3, Geri dönüş), 3d, 8d |
| Öneriler — satır ortası bloklar, 7b kırılımı, "başka modül ya da süreç", `:849`, `:5076`, (B) ayrı sütun | Taslak § "Sürüm 1 → 2" |
