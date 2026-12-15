# HG tasarım kapısı ve anayasa incelemesi — 1. tur (2026-12-14)

PLAN SÜRÜMÜ: `5d876481e87bb88ffd7a0fa30de7edf9a38bbd60` — `docs/planlar/HG.md` (sürüm 4; harfiyen metinler aynı commit'te `docs/planlar/HG-ekler.md`)
KARAR: ŞARTLI UYGUN
ÖZET: Tek akış, iş başına tek kayıt ve hook'lar yapı olarak yerinde: §7, §8, kiracı izolasyonu, "bir satır dahil" kapısı, `TL onayı:` / `Denetim:` satırları, planın değişmesiyle kararın düşmesi ve test zayıflatma yasağı metinde duruyor. Ancak plan "hiçbir kural gevşemez" diyor; ölçtüğüm metin bunu doğrulamıyor. Gevşeyen yerler: plan içeriğinden sözleşme taslağı ve test planı düşüyor; tetik listesi bugünkü (C) listesinden dar; düzenli denetim seyreliyor; teslimde düzeltme diff'i incelenmiyor. Bunlardan başka `tl_approval.py` tanımı ekler arasında çelişiyor, etki haritası yok, geçiş kuralı yazılmamış ve E9'da yanlış satırlar var. Her bulgunun harfiyen düzeltmesi aşağıda.

BULGULAR (önem sırasıyla):

1. [ANAYASA §10 sıra adım 2, §12 Neye bakar (§2, §3, §9), §11 Yetki] HG-ekler.md E0 madde 2, E2 "§10 sıra bloğu" adım 2, E6 iskelet — Plan içeriğinden üç şey çıkıyor: "modül(ler), sözleşme taslağı (docs/03, docs/02, contract.py)" ve "test planı (§9)" (bugünkü ANAYASA:684–687). Riskli alan listesinde ai-quality veto alanı da yok ("güvenlik / kiracı / dış API / veri / yok"). Etkisi: tasarım kapısı sınırları (B1–B4) ve test seviyesini denetleyemez. public-api-engineer tasarımda bakacağı bir şema bulamaz. "Planlanan testi daraltma" yasağının karşılaştırma tabanı kalmaz. ai-quality'yi çağıracak işaret de yok. Kanıt: E2 adım 2 metni bunları saymıyor. E0 madde 4 "kalite veto alanında ai-quality" diyor ama E0 madde 2'deki liste kaliteyi içermiyor. Düzeltme (harfiyen):
   - E0 madde 2'nin ilk cümlesi → "2. **Plan tek sayfadır:** amaç, kabul ölçütleri, etki haritası (§10, eşik ADR-102 madde 4), riskli alanlar (güvenlik ve yetki, kiracı, veri, dış API, kalite veto alanı: şablon / arama / değerlendirme seti ve eşiği), modül (§2) ve modüller arası sözleşme, üretilen ya da dış şema değişikliğinin alan düzeyinde taslağı, adım → sahip ve test seviyesi (§9), en çok üç TL sorusu (önerili); varsa hazır çözüm notu (§6) ve yama şüphesi (§1.1)."
   - E2 adım 2 → "2. Plan (planner) → tek sayfa (ADR-105): amaç, kabul ölçütleri, etki haritası (§10), riskli alanlar (güvenlik ve yetki, kiracı, veri, dış API, kalite veto alanı), modül (§2) ve sözleşme / şema taslağı (contract, docs/03, docs/02; alan düzeyinde), adım → sahip ve test seviyesi (§9), en çok 3 karar sorusu; hazır çözüm notu (§6), yama şüphesi varsa "Yama değildir, çünkü …" (§1.1); altyapı ve dış bileşen işinde ön doğrulamanın çıktısı. Uygulama ayrıntısı yok. docs/planlar/ altında."
   - E6 iskelet, Sayfa 1 satırı → "riskli alanlar (güvenlik ve yetki / kiracı / veri / dış API / kalite veto alanı / yok)". Teknik ek satırına "hazır çözüm notu (§6) ·" sonrasına → "modül (§2) ve sözleşme / şema taslağı (alan düzeyi) ·".

2. [ANAYASA §10 › Uygulamada plan dışına çıkmak, ADR-102 madde 2 (C), §12 Çıktı] E0 madde 4–5, E2 :731–736 ve :739–746, E4 adım 4 ve "Keşif ve tetik", E5 :50 ve :159–172 — İki yerde gevşeme var.
   - **Tetik listesi bugünkü (C) listesinden dar.** Düşenler: "yetki", "veto alanında … ölçüm tabanı", "sahiplik ve istisnaları", "kural kapsamı", "§6 seçimi". Modüller arası sözleşme ve üretilen şema da hiç yok. Kanıt: team-workflow/SKILL.md:118–128 ve ANAYASA:711–713 bunları sayıyor. E0 madde 5 tetikleri yalnızca "eşik / set", "güvenlik, kiracı sınırı, veri, dış API" diyor.
   - **Tasarımda ölçüt farklı.** Tasarımda yalnızca "kabul ölçütü ya da kapsam" değişikliği `YENİDEN` açıyor. Güvenlik, kiracı ya da dış API tasarımına dokunan bir bulgu, TL görmeden `TESLİM NOTLARI` olarak koda giriyor. Uygulamada ise aynı dokunuş tetiktir; iki aşama arasında tutarsızlık var.
   Düzeltme (harfiyen):
   - E0 madde 5 tetik listesi, E2 :739–746 içindeki (1)–(3), E4 "Keşif ve tetik" içindeki üç tetik ve E7 CLAUDE.md cümlesi aynı metinle →
     "- kabul ölçütü değişir (kullanıcıya görünen davranış; veto alanında eşik, set ya da ölçüm tabanı dahil);
      - kapsam genişler (yeni iş, yeni bağımlılık ya da teknoloji, §6 hazır çözüm seçiminin değişmesi, yama; sahiplik ya da istisnası; mimari / kod standardı kuralının, taban ya da izin listesinin kapsamı);
      - güvenlik ya da yetki, kiracı sınırı, veri (göç, saklanan ad), modüller arası sözleşme, üretilen şema ya da dış API'ye planda olmayan bir dokunuş."
   - E0 madde 4 `YENİDEN` maddesi → "`YENİDEN`: bulgu madde 5'teki üç tetikten birine giriyorsa (tasarımda da aynı liste) ya da plan riskli alanı işaretlememiş ama içeriği §11 veto konusuna veya dış API'ye dokunuyorsa. Yeni plan sürümü, TL onayı, yine tek tur." E2 :731–736, E4 adım 4 ve E5 `YENİDEN` satırı aynı ölçüte bağlanır.
   - E5 :50 eki → " Tek tursun: madde 5 tetiklerine girmeyen her bulgu `TESLİM NOTLARI`'dır; plan metninin üslubu bulgu değildir." ("kaydın biçimi ve yeri" ibaresi çıkar. Kayıt biçimi CI denetimini etkiler, bulgu olabilir.)

3. [ANAYASA §12 › Ne zaman çağrılır; ADR-105 madde 9 (E0)] HG-ekler.md:487 (E9.2, ANAYASA :869) — Satır "her üç aşamada bir ya da TL istediğinde" zorunluluğunu "TL istediğinde ya da ADR-105 ölçümünde" ile değiştiriyor. Bu zorunlu bir denetimi kaldırır. ADR-105 madde 9 ve HG.md "Aynen kalıyor" sütunu ise "düzenli denetim"i değişmeyenler arasında sayıyor, dolayısıyla iki metin çelişiyor. Düzeltme: E9.2'deki `:869` satırı silinir, ANAYASA:869 aynen kalır. TL seyreltmeyi isterse bu ayrı bir karardır: ADR-105 madde 10'a "düzenli denetimin üç aşamada bir zorunluluğu" eklenir, madde 9'dan ve HG.md "kalıyor" sütunundan "düzenli denetim" çıkar, TL kararı kayda yazılır.

4. [ANAYASA §10 › Teslim kapısı, §13] E0 madde 6, E2 :727–729, E4 adım 7, E5 :91–93 — "Bulguyu veren rol yalnızca açık bulguları doğrular" deniyor. Düzeltme commit'lerinin bulgu dışındaki değişikliği hiçbir rolün incelemesinden geçmeden push'a gidebilir. Bugün yeniden teslim, yeni kayıtla yapılan tam bir kapıdır (ANAYASA:727–728). Ayrıca "gerekiyorsa security" ifadesinin ölçütü yazılı değil. Düzeltme (harfiyen):
   - Dört yerdeki cümle → "bulguyu veren rol açık bulguları ve düzeltme commit'lerinin diff'inin tamamını okur; düzeltme diff'i açık bulguların dışına çıkıyorsa kapanış verilmez (o değişiklik keşif ya da tetik olarak değerlendirilir); kapı komutları düzeltmeden sonra yeniden koşar ve sonuç aynı bölüme yazılır".
   - E0 madde 4 ve 6, E2 adım 4 ve 7, E4 adım 4 ve 7'de "gerekiyorsa `security`" → "değişiklik §11 veto konusuna dokunuyorsa `security`".

5. [ANAYASA §10 › Otomatik denetim, ADR-093 madde 2] E0 madde 7, E2 :784–786, E3, E4 :186–195; `.github/scripts/tl_approval.py:87–90` — Kararın hangi bölümden okunacağı ekler arasında çelişiyor ve bölüm ayrıştırma tanımsız.
   - **Çelişki.** E0 ve E2 "PLAN SÜRÜMÜ'nün ilk SHA'sı atıftaki SHA olan son tasarım bölümü" diyor. E3 ve E4 ise "son tasarım bölümü; SHA o bölümün" diyor (kayıttaki son tasarım bölümü).
   - **Düşürme bölümü tanımsız.** §12'deki "denetmenin kendi hatası" bölümünün başlığı yazılı değil. Başka başlıkla eklenirse eski `UYGUN` geçerli kalır.
   - **Ayrıştırma riski.** Bugün `DECISION` deseni dosyanın her yerinde aranıyor (tl_approval.py:89). Bölümlü dosyada bir teslim bölümündeki `KARAR: UYGUN` satırı tasarım kararı sanılabilir.
   - **Mevcut testin akıbeti yazılı değil.** `test_record_falls_when_record_changed_after_it_was_added` (test_tl_approval_check.py:173) beklentisinin ne olacağı planda yok.
   Düzeltme (harfiyen):
   - E0 madde 7'nin CI cümlesi → "CI (`tl_approval.py`) şunları denetler: kayıt yalnızca sona eklenmiştir (kaydın eklendiği commit'ten atıf yapan commit'e kadar her sürüm bir öncekini önek olarak içerir); karar kayıttaki son `Tasarım kapısı` bölümünden okunur ve o bölümün ilk iki satırı `PLAN SÜRÜMÜ` (ilk SHA = atıftaki SHA) ile `KARAR: UYGUN`'dur. Denetmenin kararı düşürmesi (§12) aynı `PLAN SÜRÜMÜ` ile yeni bir `Tasarım kapısı` bölümüdür. Bu kararın yürürlük commit'inin torunu olan commit'te eklenen kayıt bölümlüdür; bölümsüz dosya yalnızca öncekilerde tek tasarım bölümüdür." E2 :784–786, E3 ve E4 :186–195 bu tanıma eşitlenir.
   - E3 başlık listesine → "`## <n>. Anayasa incelemesi — <tarih>`; kararı düşürme `## <n>. Tasarım kapısı — <tarih>` başlığıyla yazılır."
   - Adım 1 test sütununa → "kırmızı: önceki bölüm değişti, son tasarım bölümü başka SHA, son tasarım bölümü UYGUN DEĞİL (düşürme), yalnızca teslim bölümünde `KARAR: UYGUN`, yürürlükten sonra bölümsüz yeni kayıt; yeşil: sona ekleme, bölümsüz eski kayıt; `test_record_falls_when_record_changed_after_it_was_added` beklentisi değişmez (önceki bölüm değişikliğinin kırmızı örneği); `--pending`: ileti `-F` dosyasından, dosya listesi `git commit -- <yollar>` yollarından (yoksa `git diff --cached --name-only`), ata HEAD".

6. [ANAYASA §10 › Etki haritası, ADR-101] docs/planlar/HG.md — Planda etki haritası bölümü yok. Ölçtüğüm tüketiciler:
   - `tl_approval.py`'nin davranışı değişiyor. Tüketicileri: `.github/workflows/ci.yml:30`, `backend/tests/test_agent_docs.py:57,615,625`, `.github/scripts/ci_parts.py:33`.
   - E9.2 §15'in kapanan maddelerini "tek satırlık listeye" indiriyor. Bu maddelere numarayla başvuran kod ve belge var: `git grep -nE "§ ?15[ .]?(madde )?[0-9]+"` yaklaşık 40 kod dosyası (ör. `backend/modules/harness/workflows/runs.py`, `backend/migrations/versions/0056_runs_durable.py`) ve `.claude/agents/{auditor,test-engineer,voice-engineer,public-api-engineer}.md`. Numara değişirse adım 4'ün "ölü atıf yok" ölçütü ya kırılır ya da yöneticinin `backend/` altına yazmasını gerektirir.
   - Eski süreç metninin E2–E7'de karşılanmayan iki tüketicisi var: `.claude/skills/team-workflow/SKILL.md:145` (Görev özeti "→ (A); … → dur") ve `.claude/agents/auditor.md:177–178` ("plan ve kayıt o SHA'dan beri değişmemiş").
   Düzeltme: HG.md'ye şu bölüm eklenir (harfiyen):
   "## Etki haritası
   - `tl_approval.py` davranışı: `git grep -n tl_approval -- . ':!docs/denetim' ':!docs/planlar' ':!docs/adr'` → `ci.yml:30` değişmez (arayüz `<taban> <uç>` aynı; `--pending` ekleme); `test_tl_approval_check.py` adım 1 (devops); `test_agent_docs.py:57,615,625` ve `ci_parts.py:33` değişmez (komut ve ad aynı); ANAYASA §10, team-workflow, auditor.md, `docs/denetim/README.md` adım 3 (E2–E5).
   - §15 / §17 madde numaraları: `git grep -nE "§ ?15[ .]?(madde )?[0-9]+"` → numara korunur; kapanan her madde numarasıyla tek satır kalır (`13. Kapandı (H20 adım 7b, ADR-059).`); kod ve belge atıfları değişmez.
   - Süreç metni (`Tüketici:`, `Yönetici kararı:`, ŞARTLI, ADR-102 madde 2): `git grep -nE "Tüketici:|Yönetici kararı|ŞARTLI|ADR-102 madde 2" -- docs/ANAYASA.md CLAUDE.md .claude` → E2, E4–E7, E9.3; ek olarak team-workflow:145 Görev özeti `Etki:` satırı → "…tüketicilerini zorunlu ara; listede olmayan → `Keşif:`; tetikse → dur" ve auditor.md:177–178 → "(`KARAR:` yalnızca UYGUN; SHA son tasarım bölümünün `PLAN SÜRÜMÜ` satırındaki ilk SHA; plan o SHA'dan beri değişmemiş, kayda yalnızca sona eklenmiş)" (adım 3).
   - Eski kayıtların silinmesi: `git grep -oE "docs/denetim/[A-Za-z0-9._-]+\.md" -- ':!docs/denetim' ':!docs/planlar' ':!docs/adr'` → E4–E6 atıfları kaldırdıktan sonra kalan dosyalar ve bütün `*-yama-izni-*` kayıtları kalır; ADR metinlerindeki atıflar tarihçedir, değişmez."

7. [ANAYASA §10 › Anayasa değişikliğinin yürürlüğü, "Aynı anda tek aşama kodu"; ADR-101 yürürlük emsali] HG.md "Adımlar" ve "Sonra tek kontrol…" — Plan dört şeyi açık bırakıyor:
   - ADR-105 adım 3 commit'iyle yürürlüğe giriyor, ama adım 4–6'nın, tek kontrolün ve anayasa incelemesinin hangi kuralla yürüyeceği yazılı değil (ŞARTLI mı, keşif mi; kayıt ayrı dosya mı, bölüm mü).
   - Adım 6 "GGI kapandıktan sonra" diyor. GGI ise ADR-105 kabul edilince kapanacak (TL kararı `claude/ggi` 905b4b3c, `docs/denetim/2026-12-14-tl-karar-GGI-bekle.md`). HG'nin teslimi de adım 6'dan sonra geliyor. Bağımlılık döngüseldir.
   - GGI'nin kod commit'leri teslimden UYGUN almadan HG kod commit'i atılıyor (adım 1–2, `.github/`). §10 bunu yazılı TL istisnası olmadan yasaklıyor. GGI'yi bekleten TL kararı yalnızca GGI dalında; HG dalında yok.
   Düzeltme (harfiyen):
   - E0'a madde 9'dan sonra eklenir → "**Yürürlük.** Bu karar yürürlük commit'inden sonra TL onayı alan plan sürümlerine uygulanır (ADR-101 emsali). İstisna: GGI, TL kararıyla (2026-12-14, "GGI'yi ADR-105 kabul edilene kadar beklet") bu kurallarla kapanır. HG'nin kendisi baştan sona önceki kurallarla tamamlanır."
   - HG.md'de adım tablosundan sonra → "**Geçiş.** HG eski kurallarla yürür: tasarım ve teslim kararları ayrı kayıt dosyası, ŞARTLI UYGUN kod izni değildir, uygulamada çıkan değişiklik ADR-102 madde 2'ye göre. Teslim kapısı ve anayasa incelemesi aynı turda. Adım 6 bu plandan çıkar: GGI kapandıktan sonra ADR-105'e göre ayrı tek sayfa planla yapılır. GGI'nin açık kodu varken HG kod commit'leri için TL'nin yazılı paralel aşama istisnası bu dala kayıt olarak girer (emsal `docs/denetim/2026-11-23-izin-dz4-dz5-paralel.md`)."

8. [ANAYASA §11, team-workflow › Sahiplik matrisi; ADR-103 madde 3] HG.md adım 3 ve 4; HG-ekler.md:115–121 (E1 ADR-103 ek 2) — Dört sorun var:
   - Adım 3 `.github/scripts/ci_parts.py`'yi yöneticiye veriyor; bu yolun sahibi devops.
   - `test_ci_parts.py:68–84` eşitlik testi ADR-103 **madde 3 listesini** okuyor. Ek 1 emsali madde 3 satırını da değiştirmişti (ADR README, ADR-103 bölümü, "`backend/tests/test_english_code.py` (…; ek 1)"). E1 ise yalnızca ek ekliyor; bu hâliyle test kırmızı olur.
   - Adım 2'nin `test_agent_hooks.py` testi `.claude/settings.json`'u okuyacak (E1), ama dosya adım 3'te yazılıyor.
   - E9.2'deki "denetleyen test yazılır" ifadesi, yöneticinin `backend/tests` altına test yazmasına yol açar.
   Düzeltme (harfiyen):
   - Adım 3'ün iş metni → "… `settings.json`; `ci_parts.py` `DOCS_TESTS` satırı aynı commit'te `TL istisnası:` satırıyla (sahip devops, danışıldı); ADR-103 madde 3 belge testleri listesinin sonuna `` `backend/tests/test_agent_hooks.py` (`.claude/settings.json`'u okur; ek 2) `` eklenir (E1)". Test sütununa `test_agent_hooks.py` eklenir.
   - Adım 2'nin test metni → "`test_agent_hooks.py`, her kural için kırmızı + yeşil örnek (geçici dizinde sahte `settings.json` ile); gerçek `.claude/settings.json` denetimi adım 3'te açılır".
   - E9.2 :352… satırının düzeltme sütunu → "yürürlük ifadesi yerine denetleyen testin yolu yazılır; yeni test yazılmaz; testi bulunmayan kuralda ifade kalır".

9. [ANAYASA §14, docs/adr/README.md:4–5 kuralı, §12 Kanıt yükümlülüğü] HG-ekler.md:456–468, 505, 518; E0 madde 11 — E9'dan örnekleme yaptım. Doğru çıkanlar: RFC 8693 kodda yok, dnspython kilitte 2.9.2, `LEGACY_GUARD_TOKEN_HEADER` `hisar_core/headers.py:15`'te, CLAUDE.md:17–19 ve platform-engineer.md:3'te guard yok, `frontend-design` kurulu değil, §17'deki satırlar kapanmış, korunacak kayıt sayısı 13 (ölçtüm). Yanlış ya da eksik çıkanlar:
   - (a) "041→059 ('kısmen' → 'tamamen')": ANAYASA:937 (§14) "kısmen" diyor. ADR-041'in "Hisar'a özgü olan her şey middleware" kararı §6.1 Ç1'de hâlâ geçerli. "Tamamen" demek o kararı düşürür.
   - (b) E9.3 "review-format:36-37 ↔ auditor.md çelişiyor": review-format:36–37 zaten "Denetmen kapı kararını kendi biçimiyle verir" diyor; satır eskimiş.
   - (c) E9.4 "ADR-094'ün 23 boş taban dosyası (devops)": 22'si `backend/tests/baselines` (test-engineer), 1'i `frontend/src/baselines` (frontend-engineer).
   - (d) "079→gecelik tarama (ek gerekir)": eklenecek ADR ekinin metni yok. Yeni bir karar harfiyen metinsiz giriyor.
   - (e) E0 madde 11 dizini "bağlayıcı" yapıyor. Kayda yazılmamış bir özetten türeyen dizin, ADR metninin üstüne çıkar.
   Düzeltme:
   - E9.1'deki 041 girdisi → "041→055/059 (kısmen; var)".
   - E9.3'teki review-format satırı silinir.
   - E9.4 satırı → "ADR-094'ün 23 boş taban dosyası: 22 `backend/tests/baselines` (test-engineer), 1 `frontend/src/baselines` (frontend-engineer)".
   - 079 → "değişti → gecelik tarama (işaret notu; ek bu planda yazılmaz)".
   - E0 madde 11'de "ve bağlayıcıdır" → "; çelişkide ADR metni ve işaret notunun gösterdiği yerine geçen ADR'nin metni geçerlidir". E9.2 §14 satırı da buna göre: "durum dizini ADR'lerin durumunu gösterir; bağlayıcı olan ADR metinleridir".
   - E9 başlığına → "Bu tablo, kayda yazılmamış düzenli denetim özetidir; her satır uygulanmadan önce HEAD'de `git grep` ile doğrulanır, doğrulanmayan satır uygulanmaz ve teslimde listelenir."

10. [Harfiyen metin tutarlılığı; ANAYASA §10 › Karar plan sürümüne bağlıdır] HG-ekler.md:1, :12, :280–282, :421, :413–419, :499; HG.md hook tablosu — Ekler kendi içinde tutarsız ya da eskimiş:
   - :1 "sürüm 2" ve E0 :12 "Plan … sürüm 3" → "sürüm 4".
   - E3 :280–282'deki köşeli parantezli "[K1 = (b) ise …]" yer tutucusu çözülmemiş. Bulgu 7'ye göre → "- ADR-105'ten önceki dosyalar (`<tarih>-<aşama>-<tasarim|teslim>[-n].md`, `-tl-karar-`, `-yonetici-karar-`) arşivdir: geçmiş commit'lerin atıfları için durur, yeni kural doğurmaz."
   - E8 başlığındaki "adım 2 raporundaki biçim düzeltmesiyle" → "adım 2'de resmi hook belgesiyle doğrulanır; yalnızca araç adı, alan adı ve olay biçimi düzeltilebilir (`Keşif:` / (A)), engellenen kural kümesi değişmez".
   - E7 CLAUDE.md metni "plan değişirse karar düşer" ibaresini düşürüyor; "…"Başla" kapı atlatmaz." ifadesinden önce "Plan değişirse karar düşer." eklenir.
   - E9.3 CLAUDE.md:68 "satır kalkar" → "yalnızca "`frontend-design` taban estetik;" ibaresi ve "İkinci bir stil skill'i kurulmaz." cümlesi kalkar; görsel doğrulama, `docs/design-dna.md` ve vercel atfı kalır".
   - HG.md hook tablosunun "Bash öncesi" hücresine E0 madde 8 ile eşitlemek için "`-F` dışı" eklenir.

11. [ADR-105 madde 8 (E0), §11 Bağımsızlık; birincil kaynak: code.claude.com/docs/en/hooks] HG-ekler.md:423–438 (E8) — Resmi hook belgesiyle doğruladıklarım:
   - PreToolUse'da exit 2 ya da `permissionDecision: "deny"` aracı engeller.
   - SubagentStop'ta `decision: "block"` alt ajanın durmasını engeller ve `stop_hook_active` vardır. SubagentStop eşleyicisi ajan türüne göre süzer.
   - `$CLAUDE_PROJECT_DIR` oturumun başladığı dizindir; Claude çalışma kopyasına geçse de sabit kalır, girdideki `cwd` ise Claude'u izler.
   - Okuma ve düzenleme araçlarında `file_path` mutlaktır.
   Bu bilgilere göre E8'deki sorunlar:
   - (a) SubagentStop eşleyicisiz. Yazma aracı olmayan auditor ve reviewer da "tl_approval kırmızı" gerekçesiyle durdurulup devam ettirilir.
   - (b) Belgede MultiEdit doğrulanamadı; NotebookEdit dosya ön denetiminde yok.
   - (c) Çalışma kopyasında git işlemleri `$CLAUDE_PROJECT_DIR`'de, yani ana kopyada koşar. Ayar da oturumun proje dizininden yüklenir, bu yüzden adım 5 denemesi ana oturumda hook'ları görmez.
   Düzeltme:
   - E8 SubagentStop → `{ "matcher": "agent-engineer|ai-quality|devops|frontend-engineer|integrations-engineer|planner|platform-engineer|public-api-engineer|rag-engineer|security|test-engineer|voice-engineer", "hooks": [ … aynı … ] }`.
   - pre-file eşleyicisi → `"Read|Grep|Glob|Edit|Write|NotebookEdit"`.
   - Adım 2 iş metnine → "git işlemleri komuttaki `git -C <yol>` / baştaki `cd <yol>` hedefinde, yoksa girdideki `cwd`'de koşar; `git grep` engellenmez; Grep / Glob'da `path` `infra` ise `glob` `.env` dışlamadıkça engellenir".
   - Adım 5'e → "deneme, çalışma kopyasında başlatılan yeni bir Claude Code oturumunda".

Şartların durumu (önceki kayıt varsa): önceki kayıt yok (ilk tasarım turu).
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): — (karar ŞARTLI UYGUN)
ÖNERİLER (karar etkilemez):
- Bugün (B) türü olan "kullanıcıya görünen metin", tetik listesine girmediği için keşif olur: TL artık onu teslimde görür, önceden değil. Bu, TL'nin daha az soru isteğine uygun bilinçli bir gevşemedir; ADR-105 madde 10 listesine açıkça yazılması önerilir.
- Sahipler arası zincirdeki ara incelemenin (ADR-098 ek 5 madde 2) kalkmasının riski Riskler bölümünde adıyla yazılsın: bağımlı adım, incelenmemiş girdi üstüne kurulur.
- Hook'a `git commit --amend` ve `git push` ile `--force-with-lease` / `+refspec` türevleri eklensin; `.env` kuralının tek yeri, her ajana önyüklenen `team-workflow` olsun.
- Üç kollu düzenli denetimin çıktıları elde varsa `docs/denetim/`'e aynen yazılsın (§10 › Kayıt); E9'un kanıtı ancak o zaman depoda durur.

Koşulan testler: test koşulmadı; plan denetiminde gerek yok. Ölçümler: `git show 5d876481:{HG.md,HG-ekler.md}`; ANAYASA, team-workflow, auditor.md, planner.md ve ADR README'de E1–E7 satır numaralarının `3e66e69b` ile eşleştiği (hepsi yerinde); `git grep` ile §15 atıfları, kayıt atıfları (13 dosya), boş taban dosyaları, `tl_approval` tüketicileri; `test_ci_parts.py:68–84` ayrıştırması; Claude Code hook belgesi (WebFetch).
Doğrulanamayan risk: Belgenin okunan bölümlerinde MultiEdit aracının var olup olmadığı doğrulanamadı. E9.1 tablosunun 104 satırının tamamı doğrulanmadı; örneklemde 5 satırdan 2'si hatalı çıktı (bulgu 9).

İlgili dosyalar: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-hg/docs/planlar/HG.md, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-hg/docs/planlar/HG-ekler.md, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-hg/.github/scripts/tl_approval.py, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-hg/backend/tests/test_ci_parts.py