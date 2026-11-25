PLAN SÜRÜMÜ: `46ac130187681aa781d1aeb05356f975458acf74` — `docs/planlar/SON-anayasa.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: ADR-098 ek 5'in yönetici kapanış istisnası, sınırlarının çoğuyla (plana bağlı, yazılı, kayıtlı, geri alınabilir; kapı, denetmen, dış yüzey, veri ve bağımlılık dışarıda) kapı atlatmaya kapalı. Kalan açıklıklar:
- "davranış değişmez" yargısını yönetici kendi veriyor;
- "planın bıraktığı uygulama ayrıntısı / eşdeğer uygulama biçimi" ifadesi açık uçlu;
- §6 hazır çözüm seçimi, kabul ölçütü / test planı ve sahiplik istisna dışında sayılmamış;
- kararın commit'ten izlenebilirliği yok.
Bunlardan başka:
- `TL istisnası:` satırı §11 madde 1 ve `auditor.md` ile çelişiyor;
- ADR-094 ek 10, §4.2'deki "taban girdisini izin listesine taşımak §1.1 madde 5'tir" cümlesini karşılamıyor;
- ADR-099'un `.claude` başvuruları, ADR-095 notu ve anayasa gövdesindeki yeri eksik.

BULGULAR (önem sırasıyla):

1. [ANAYASA §11 madde 1 (`docs/ANAYASA.md:763–764`), §1–§17 iç tutarlılık] `SON-anayasa.md` § 1 madde 4, § 10d — `TL istisnası:` ikinci bir sahiplik istisnası yaratıyor.
   - §11: "İstisna yalnızca kaynağa bağlı dosyaların kapalı listesidir (ADR-098 ek 1, ek 3 …)".
   - `.claude/agents/auditor.md:111–112`: "istisna yalnızca … kapalı listesi ve … `Bağlı dosya:` satırı varsa".
   - İkisi de güncellenmiyor. Ayrıca §11 atfında ek 4 ve ek 5 yok.
   - Düzeltme: A1'e iki değişiklik eklenmeli: §11 madde 1'e "ve ADR-098 ek 5 madde 4'teki tek seferlik `TL istisnası:`" ile ek 4–5 atfı; `auditor.md` teslim kapısı madde 10'a `TL istisnası:` satırı ve kayıt koşulu.

2. [ANAYASA §4.2 › Kod standardı (`docs/ANAYASA.md:307–310`), §1.1 madde 5] `SON-anayasa.md` § 6 (ADR-094 ek 10 madde 3) — çelişki karşılanmamış.
   - Taslak, bugün tabanda (`eslint-suppressions.json`) duran en çok 8 girdiyi tavanlı izin listesine alıyor. §4.2 ise açıkça şunu diyor: "taban girdisini izin listesine taşımak §1.1 madde 5 (kuralı görünmez kılmak) sayılır".
   - Emsal (`docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md`) kaynak tanımda olmayan izin girdilerini yama izniyle aldı. Kaynak tanımda olanlar ise kalıcı izin olarak ADR ekiyle girdi (ADR-094 ek 3, S5 playground).
   - Ek 10'un "dış sınır, §4.2.10 `Any` istisnasının karşılığı" gerekçesi geçerli olabilir. Ama metin §4.2 cümlesiyle ilişkisini kurmuyor.
   - Düzeltme, TL'nin seçeceği iki yoldan biri:
     - (a) Ek 10'a "Yama değildir, çünkü …" maddesi eklenir: girdiler kural tanımının dış sınır istisnasıdır, ek 9'un tanımı eksikti. §4.2 cümlesine "kural tanımının ADR ekiyle sonradan yazılan dış sınır istisnası hariç" ayrımı açıkça eklenir.
     - (b) Bu girdiler yama izni kaydıyla (kaldırma koşulu ve tarihiyle, §15 maddesiyle) alınır.

3. [ANAYASA §4, denetmen tasarım kapısı madde 10] SON tasarım kaydı bulgu 2 — T1'in kural kapsamı değişikliği için taslakta ADR eki ve §4 :245–246 metin değişikliği yok. Düzeltme: o bulgudaki (a) yolu seçilirse metin bu taslağa eklenmeli.

4. [ANAYASA §17 giriş cümlesi, §10 ADR biçimi, `.claude` tutarlılığı] `SON-anayasa.md` § 3 (ADR-099), § 4, § 13 — ADR-099'un çevresi eksik.
   - (a) docs/03 bölüm adı `### Hata kodu değişiklikleri` → `### Dış sözleşme değişiklikleri` oluyor. Eski adı anan yerler güncellenmiyor:
     - `.claude/agents/planner.md:106`;
     - `.claude/agents/public-api-engineer.md:3, :32, :111, :123`;
     - `.claude/skills/review-format/SKILL.md:87`.
   - (b) ADR-095 madde 5 ve "Sonuçlar"daki "geçici uygulama" için "[ADR-099 ile değişti]" notu yok (ek 3'ün "[… ile daraldı]" emsali).
   - (c) §17 girişi "Karar verilen madde ilgili bölüme taşınır" diyor. Taslak kuralı anayasa gövdesine koymuyor, A1'de satırı "Karar verildi" diye tabloda bırakıyor. Kural gövdeye yazılmalı (ör. §11 `public-api-engineer` satırı ya da §13 › Uç nokta). Satır A1'de doğrudan "Kapandı (SON A1): §x, ADR-099" olmalı; A2 § 11 buna göre sadeleşir.
   - (d) Madde 5, değişmez kaydı yeniden yazmaya genel izin veriyor. `audit_log` (iş kanıtı) açıkça dışarıda tutulmalı. "Bağlı özetler" yalnızca değerlendirme parmak iziyle sınırlı kalmamalı; sürümün kendi `fingerprint`'i ve bekleyen dört göz isteği özetleri de sayılmalı (SON tasarım kaydı bulgu 1). Değişmez kaydın yeniden yazılması da her planda TL kararı istemeli.
   - Düzeltme: (a)–(d) A1 metnine eklenmeli; `voice-engineer.md:126` A2'ye eklenmeli.

5. [ANAYASA §10 "yetki devri yoktur" istisnası; ADR-098 ek 5 madde 1 (taslak); kapı atlatma] `SON-anayasa.md` § 1 madde 1, § 2, § 10b.
   - Değerlendirme: istisna ilke olarak dar. Plana bağlı, TL'nin yazılı sözüyle verilir, plan dışını, kapıyı ve denetmen kararını yetkilendirmez, kayıt ve geri alma tanımlı. Dört açıklık var:
     - (i) "planın bıraktığı uygulama ayrıntısı" ve "eşdeğer uygulama biçimi" açık uçlu. Hazır çözüm notundan (§6) sapma, kendi kodu yazma kararı (§1.1 madde 1) ya da kabul ölçütünü ve test planını (§9) daraltma bu kalıba sokulabilir.
     - (ii) Sahiplik (dosyayı başka ajana vermek, `Bağlı dosya:` / `TL istisnası:`) dışarıda sayılmamış.
     - (iii) Anayasa ya da `.claude` metnine bağlı adlar dışarıda değil (SON'da `lib/roles.ts`).
     - (iv) Kararın uygulandığı commit kayda atıf vermiyor. Teslim kapısı kararları ancak yöneticinin beyanıyla bulur. Kayıt adı da `docs/denetim/README.md` adlandırma listesinde yok.
   - Düzeltme:
     - (c) bendine şunlar eklenmeli: "§6 hazır çözüm seçimi, kabul ölçütü ve test planı, sahiplik ve sahiplik istisnaları, anayasa ya da `.claude` metninde geçen ad ve yol".
     - (d) bendine şu eklenmeli: kararı uygulayan commit iletisinde `Yönetici kararı: docs/denetim/<kayıt>.md` satırı.
     - `docs/denetim/README.md`'ye `-yonetici-karar-` (ve `TL istisnası:` kaydı) adlandırması eklenmeli.

6. [ADR-098 ek 5 madde 2 (taslak); ANAYASA §10 adım 7] § 1 madde 2, § 10a — "hat" tanımı sahipler arası bağımlılığı görmüyor.
   - Başka sahibin adımı bir hattın ara commit'inin üzerine kuruluyorsa, toplu inceleme bulguyu iş ilerledikten sonra yakalar.
   - Geri dönüş koşulu ("veto alanı bulgusunun geç görüldüğü") tetiklenemez, çünkü veto zaten commit başına kalıyor.
   - Düzeltme: "Başka sahibin adımının girdisi olan commit'te hat o noktada kapanır; reviewer bağımlı adım başlamadan inceler." Geri dönüş koşulu da şu olmalı: "reviewer bulgusunun başka sahibin commit'ine taşındığı bir teslim".

7. [ADR-098 ek 5 madde 3 (taslak); §11 security; ANAYASA §7.2] § 1 madde 3, § 10c — `db-roles.toml` kalemi süreç rolünü sessizce genişletebilir.
   - Bir import grafiği değişikliği bir sürece yeni modül rolü (başka modülün tablolarına DB yetkisi) verebilir. Kalem bunu yalnızca devops'a danışılarak kaynak commit'ine sokuyor.
   - BK'de daraltmalar bile security ONAY ile yapıldı.
   - Düzeltme: kaleme koşul eklenmeli: rol ekleyen (genişleten) satırda `security` danışılır ve iletide yazılır; kalem yalnızca `python -m scripts.db_roles toml` çıktısını kapsar.

8. [ANAYASA §10 › Kapsam (`docs/ANAYASA.md:725–727`)] § 1 madde 5, § 10d — K19 kalıcı oluyor. Ama §10 › Kapsam ".claude/ altındaki her şey … anayasa değişikliği gibi işlem görür" cümlesini koşulsuz bırakıyor. Düzeltme: §10 › Kapsam'a "yol güncellemesi ADR-098 ek 5 madde 5'e göre kod commit'inde" atfı eklenmeli.

Şartların durumu: bu taslak için önceki kayıt yok. Bulgu 1–8 taslağa işlenip TL'ye gösterilecek ve yeniden incelenecek. A1, bu inceleme UYGUN olmadan commit'lenmemeli. SON planı da A1 yürürlüğe girmeden yönetici kapanış kararı, hat sonu reviewer, `TL istisnası:` ve db-roles kalemini kullanmıyor (plan İlke).

Doğrulanan noktalar (bulgu değil):
- §10 :669, frontend-gates :148–149 / :156–158, review-format :77 ve public-api-engineer :161–168 eski metinleri birebir tutuyor.
- § 10e / § 10f'nin `frontend/src/lib/roles.ts` cümlelerinin F0 commit'ine girmesi gerekli: `test_paths_exist` `frontend/` önekli yolu denetliyor. BK K17 emsaline uygun.
- ADR-099 madde 3 ve §15 madde 35, §1.1'in geçiş kodu koşulunu sağlıyor: §15'te aşama, kaldırma koşulu, yeni kullanım yasağı var, tek eşleme `voice/domain`'de, kod §15 kaydından sonra yazılıyor. DZ6 eşanlamlısı bu koşullarla yama değil.
- Ek 10 madde 2'deki `components/ui` dışlaması depodaki emsalle tutarlı (`architecture.test.ts:139–146`, `test/rules/layers.ts:84`).
- Ek 11'in DTZ sayıları ölçümle aynı (37).
- §8 etkisi yok: yeni bağımlılık ya da teknoloji yok; ruff DTZ, Pillow `ImageOps.fit` ve RHF `compute` kurulu.

ÖNERİLER (karar etkilemez):
- ADR-099'un "dış" tanımına gömülü sohbet (`/embed/v1`, `views/embed.py`) açıkça yazılabilir. §11'de `public-api-engineer`'ın kapsamında bu uç var.
- `docs/denetim/README.md` bugün `tl-karar-*` adlandırmasını da saymıyor; A1'deki README eki ikisini birlikte kapatabilir.

Koşulan testler / ölçümler:
- `git grep` ile `.claude` başvuruları tarandı ("Hata kodu değişiklikleri", `varsayilan`, `db_roles`, `eslint-suppressions`, `SHARED_SQL`, `build_webhook_deliverer`).
- `docs/ANAYASA.md` §1.1, §4.2, §10, §11, §15, §17 okundu; ADR-094 ek 9, ADR-095 ve ADR-098 ek 1–4 okundu.
- `docs/denetim/2026-11-25-bk-teslim{,-2}.md`, `docs/planlar/BK-anayasa-A1-ek1.md` § 0, `docs/denetim/README.md` ve `.github/scripts/tl_approval.py` okundu.
- Kod değişmediği için takım koşulmadı.

Doğrulanamayan risk: yönetici kapanış kararlarının ilk uygulamada "davranış değişmez" sınırında kalıp kalmadığı ancak teslim kapısında, kayıt ve ileti atfıyla ölçülebilir (bulgu 5 iv).
