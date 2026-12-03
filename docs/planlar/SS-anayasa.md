# SS — Anayasa taslağı (A1)

**Durum: taslak sürüm 2 (2026-12-04), planner.** Taslak sürüm 1 @ dd28f040 anayasa incelemesi ŞARTLI UYGUN
(`docs/denetim/2026-12-04-ss-anayasa.md`); dört bulgu ve bütün öneriler işlendi (§ "Sürüm 1 → 2"). Kaynak plan:
`docs/planlar/SS.md` sürüm 2. Metinler TL'nin K1–K3 kararlarıyla (önerilen seçenekler; TL 2026-12-04) yazıldı.
TL onayı (sürüm 2): 2026-12-04 — "Evet, gönder (Önerilen)".

- **Yürürlük:** A1, TL onaylı tek commit'le (ANAYASA §10 › Anayasa ve rol dosyası değişikliğinin yürürlüğü). Metin
  harfiyen uygulanır; yalnızca `<…>` yerleri (tarih, SHA, kayıt adı) doldurulur.
- **Biçim:** her madde için hedef dosya, eski metin (aynen, HEAD 561cfe74) ve yeni metin. ADR biçimi: karar, gerekçe,
  reddedilenler, geri dönüş koşulu (§10).
- **Satır ortasında biten eski bloklar** (3f ilk cümle, 3g, 8a, 8c ve işaretli öteki bloklar): eski metin satırın
  ortasında biterse satırın kalanı aynen korunur; yalnızca paragraf 120 sütuna yeniden kırılır.
- **Değişmeyenler** (ölçüldü):
  - `.github/scripts/tl_approval.py` ve testi;
  - `.claude/agents/frontend-engineer.md:27`, `CLAUDE.md:29–31`: "ŞARTLI UYGUN kod izni değildir" aynen kalır;
  - backend-gates ve frontend-gates: yalnızca taşıma / ad değişikliği tüketicisini anıyorlar, bu tür planda kalıyor;
  - `.claude/agents/reviewer.md`: madde 5 `review-format`'a atıf veriyor.

---

## 1. ADR-102 (`docs/adr/README.md`, ADR-101'in ardına ekle)

```markdown
## ADR-102 — Süreç sadeleştirme: tek sayfa plan, uygulama kararı, teslim notlu UYGUN, etki haritası eşiği (SS, <tarih>)

**Durum:** kabul (TL <tarih>: "<söz>"). Plan `docs/planlar/SS.md` sürüm <n> @ `<sha>`; taslak
`docs/planlar/SS-anayasa.md`; anayasa incelemesi `docs/denetim/<kayıt>.md`. TL isteği (2026-12-03): "Döngüler çok
uzun, yapı büyüdüğü için kod kontrolünü kaybetmeyelim ama, denetim olsun yine ama."

**Bağlam.** BG'de 10 plan sürümü ve 10 tasarım turu oldu. 33 commit'in 27'si yalnızca plan ya da kayıttı. Sürümlerin
üçü TL kararıydı. Kalanların çoğu uygulamada çıkan test ya da belge tüketicisiydi ya da yöneticinin genişlettiği
kapsamdı. TL'ye 10 plan onayı ve en az 14 karar sorusu gitti. Sürümü açtıran mekanizma şudur: plana yazılan her satır
planı değiştirir, kararı düşürür (§10). Yönetici kapanış yetkisi (ADR-098 ek 5) plan başınaydı; test planını ve
listede olmayan tüketiciyi dışarıda bırakıyordu. ADR-101 geri dönüş maddesi, ilk üç planda harita yükünün
değerlendirilmesini istiyordu; BG bu değerlendirmedir.

**Karar.**
1. **Plan biçimi.** Plan iki bölümdür.
   - Sayfa 1 TL içindir: ne, neden, kapsam dışı, en çok 3 karar sorusu (önerili), kabul ölçütü, adım → sahip, risk.
   - Teknik ek denetmen içindir.
   - Üçten çok karar sorusu planın bölünmesi demektir.
2. **Uygulamada çıkan değişiklik (§10).** Uygulayan ajan durur, yönetici türü belirler:
   - (A) **Yönetici uygulama kararı.** Kalıcı yetkidir; ADR-098 ek 5 madde 1'in plan başına TL kaydı şartı kalkar.
     Kapsamı:
     - ek 5'in üç türü (iç ad, hat içi sıra, planın listelediği eşdeğer seçenek);
     - planlanan değişikliğin uygulamada bulunan içe aktarma, çağıran, test beklentisi (planlanan davranıştan türeyen),
       belge cümlesi ya da eval betiği tüketicisi;
     - plan metniyle gerçekleşen arasındaki davranışsız fark.

     Kayıt kuralı:
     - Aynı sahibin kendi yolundaki tüketici, commit iletisinde `Tüketici: <yol> — <neden>` satırıyla girer.
     - Başka sahipli tüketici ya da plan metni farkı `docs/denetim/<tarih>-yonetici-karar-<plan>-<konu>.md` kaydıyla
       ve `Yönetici kararı:` satırıyla girer. Bu iş o sahibin adımıdır; sahiplik değişmez.
     - Veto alanı (`security`, `ai-quality`) ve dış yüzey onayı (`public-api-engineer`) commit başına kalır.
     - Bütün kararlar iş sonunda TL'ye tek tabloyla raporlanır; (B) kayıtları aynı tabloda ayrı sütundadır. TL bir
       kararı yeni commit'le geri alabilir.
   - (B) **TL tek soru, plan sürümü yok.** Amaç, iş listesi ve kabul ölçütü aynı kalırken (A)'ya girmeyen konular:
     kullanıcıya görünen metin; kabul ölçütünü ve veto alanındaki eşiği / seti değiştirmeyen ölçüm ayrıntısı; teste
     ekleme. TL'nin sözü
     `<tarih>-tl-karar-<plan>-<konu>.md` kaydına yazılır. Plan değişmez, tasarım kapısı tekrarlanmaz; teslim kapısı
     kaydı denetler.
   - (C) **Yeni plan sürümü, TL onayı ve tasarım kapısı.** Bu türe girenler:
     - amaç ya da iş listesi, kabul ölçütü;
     - kullanıcıya görünen davranış (yalnızca metni (B));
     - dış yüzey (HTTP uç, şema, hata kodu, dış değer);
     - veri, göç ve saklanan ad;
     - güvenlik, kiracı sınırı ve yetki;
     - veto alanında (`security`, `ai-quality`) eşik, set ya da ölçüm tabanı;
     - bağımlılık ve teknoloji (§6, §8), §6 hazır çözüm seçimi ve "kendi kodumuz" kararı;
     - yama izni;
     - sahiplik ve sahiplik istisnaları;
     - kural kapsamı;
     - anayasa ya da `.claude` metninde geçen ad ve yol; planın sabitlediği ad ve yol.
   - Hiçbir tür şunlara izin vermez: test silme ya da atlatma; test beklentisini zayıflatmak (assert kaldırma ya da
     gevşetme, skip / xfail, toleransı genişletme) ya da planlanan testi daraltmak (seviye, kapsam); kabul ölçütünü
     gevşetme; kapı atlatma; denetmen kararını yorumlama. Tür belirsizse (C) geçerlidir.
3. **Teslim notlu UYGUN (§10, §12).**
   - Denetmen, yalnızca madde 2 (A) / (B) türünde kalan bulgularda `KARAR: UYGUN` ve `TESLİM NOTLARI` listesi yazar.
     Ölçüt: notun karşılanması tek yol bırakır; planın davranış, kabul ölçütü, test seviyesi ya da etki haritasının
     zorunlu tür cümlesini değiştirmez. Değiştiriyorsa bulgu (C) türüdür ve karar ŞARTLI UYGUN olur. Örnek notlar:
     eksik test, belge ya da tablo satırı, gerekçe cümlesi.
   - Notları sahip ajan uygulamada karşılar; teslim kapısı her notu tek tek doğrular.
   - (C) türü bulgu ŞARTLI UYGUN ya da UYGUN DEĞİL olur; ŞARTLI UYGUN kod izni değildir (değişmedi).
4. **Etki haritası eşiği (ADR-101 madde 1'i değiştirir).**
   - Taşınan, silinen, adı ya da imzası değişen adın bütün tüketicileri planda yazılır (bugünkü gibi).
   - Davranışı değişen adda planda yalnızca şu tüketiciler yazılır: sözleşme (`contract`), dış yüzey, üretilen şema,
     saklanan veri, başka modül ya da süreç (`apps/`) ve başka sahipli tüketici.
   - Aynı değişikliğin çağıran / içe aktaran, test, eval ve belge tüketicileri uygulamada sahip ajanca `git grep` ile
     zorunlu olarak aranır; testleri adımın hedefli testine girer. Bunlar madde 2 (A)'dır.
   - "Listede olmayan tüketici plan dışıdır" kuralı yalnızca planda yazılması zorunlu olan türler için geçerlidir.
5. **Tur, soru ve kapsam.**
   - Hedef plan başına en çok 2 sürüm ve en çok 2 tasarım turudur.
   - Üçüncü tur gerekirse yönetici, turdan önce TL'ye tek soru sorar: böl, daralt ya da devam.
   - Uygulama boyunca TL'ye yalnızca madde 2 (B) / (C) soruları gider. İş sonunda tek özet verilir: yapılan, uygulama
     kararları, açık riskler, ölçüm.
   - Yönetici ve planner, TL isteğini aşan öneriyi plana koymaz; öneri önce TL'ye ayrı soru olarak, maliyetiyle gider.

**Gerekçe.** Kapılar BG'de ve YI'da gerçek hataları yakaladı (BG Ş3, Ş4, Ş9; YI tasarım bulgu 1; BG teslim bulgu 1–2).
Bu yüzden kapı sayısı değişmez; sürüm açtıran küçük konular kayıt yoluna geçer. Kayıt ve ileti satırı sayesinde
teslim kapısı bu kararları kendisi bulur. Etki haritasında kaçan test kırığını CI tam takımı, pyright ve `tsc -b`
yakalar (ADR-101 › Reddedilenler); kıran tür ise planda kalır. TL'nin önündeki soru sayısı azalır, kalan sorular
gerçek karardır.

**Reddedilenler.**
- ŞARTLI UYGUN'u kod izni yapmak: `tl_approval.py` ve anayasa değişir, büyük şart da kodu başlatır.
- Etki haritasını tümüyle kaldırmak: sözleşme ve kalıcı ad kırığı geç görülür (SA dersi).
- Tasarım kapısını küçük işlerde atlamak: §10 "bir satır dahil" ilkesini boşaltır.
- Tur sayısına sert tavan: denetmenin bulgusunu bastırır. Bunun yerine üçüncü turda TL sorusu.
- Bugünkü kural: TL'nin "kayboluyorum" tespitini karşılamaz.

**Geri dönüş.**
- Teslim kapısı, bir uygulama kararının (C) türünde olduğunu bulursa o karar türü (A) listesinden çıkar ve TL'ye
  döner (ek ile).
- Teslim kapısında bir `TESLİM NOTLARI` kalemi karşılanmamış ya da (C) türünde çıkarsa o not türü teslim notundan
  çıkar, ŞARTLI UYGUN'a döner (ek ile).
- Sonraki üç planda hat sonu, teslim ya da CI'da madde 4 yüzünden plan dışında kalan bir sözleşme ya da kalıcı ad
  kırığı çıkarsa madde 4 geri alınır.
- Üç planın sonunda TL ölçümleri değerlendirir: sürüm, tur, soru ve uygulama kararı sayısı.
```

## 2. ADR-098 ek 5 ve ADR-101 işaretleri (`docs/adr/README.md`)

Eski metin, ADR-098 ek 5 madde 1'in ilk satırı:

```text
1. **Yönetici kapanış kararı (§10'a sınırlı istisna).** TL bir plan için yetkiyi kendi sözüyle bir `docs/denetim/`
```

Yeni metin (satırın başına işaret eklenir, gövde değişmez):

```text
1. [**ADR-102 ile değişti:** yetki kalıcıdır, plan başına TL kaydı gerekmez; kapsam ve sınırlar ADR-102 madde 2'de.]
   **Yönetici kapanış kararı (§10'a sınırlı istisna).** TL bir plan için yetkiyi kendi sözüyle bir `docs/denetim/`
```

Eski metin, ADR-101 Karar madde 1'in ilk satırı:

```text
1. **Etki haritası (§10).** Var olan bir adın yerini, adını, imzasını ya da davranışını değiştiren ya da onu silen plan,
```

Yeni metin:

```text
1. [**ADR-102 madde 4 ile daraldı:** davranış değişikliğinde planda yalnızca sözleşme, dış yüzey, üretilen şema,
   saklanan veri, başka modül ya da süreç ve başka sahipli tüketiciler; çağıran / içe aktaran, test, eval ve belge
   tüketicileri uygulamada zorunlu aranır. Bu maddedeki "Yönetici kapanış kararına girmez (ADR-098 ek 5 madde 1 a)"
   cümlesi yalnızca planda yazılması zorunlu türler için geçerlidir; öteki tüketiciler ADR-102 madde 2 (A)'dır.]
   **Etki haritası (§10).** Var olan bir adın yerini, adını, imzasını ya da davranışını değiştiren ya da onu silen plan,
```

## 3. `docs/ANAYASA.md` §10

### 3a. Sıra bloğu, adım 2

Eski:

```text
2. Plan         (planner)   → modül(ler), sözleşme taslağı (docs/03, docs/02, contract.py), etki haritası (§10),
                              hazır çözüm notu (§6), yama şüphesi varsa "Yama değildir, çünkü …" (§1.1), test planı
                              (§9). docs/ altında.
```

Yeni:

```text
2. Plan         (planner)   → sayfa 1 TL için (ne, neden, en çok 3 karar sorusu, kabul ölçütü, adım → sahip, risk);
                              teknik ek: modül(ler), sözleşme taslağı (docs/03, docs/02, contract.py), etki haritası
                              (§10), hazır çözüm notu (§6), yama şüphesi varsa "Yama değildir, çünkü …" (§1.1), test
                              planı (§9). docs/ altında (ADR-102).
```

### 3b. "TL'ye ulaşılamıyorsa" maddesi

Eski:

```text
- **TL'ye ulaşılamıyorsa iş durur;** yetki devri yoktur. Tek istisna: TL'nin bir plan için kendi sözüyle
  `docs/denetim/` kaydına yazdırdığı yetkiyle, o planın kapsamındaki davranışı değiştirmeyen kapanış kararları
  yöneticidedir; sınırları, kayıt, `Yönetici kararı:` ileti satırı ve geri alma ADR-098 ek 5 madde 1'de. Plan dışına
  çıkma, kapı, denetmen kararı, dış yüzey, veri, bağımlılık, hazır çözüm seçimi, kabul ölçütü ve test planı, sahiplik ve
  anayasa bu istisnaya girmez.
```

Yeni:

```text
- **TL'ye ulaşılamıyorsa iş durur;** yetki devri yoktur. Tek istisna yöneticinin uygulama kararıdır (ADR-102 madde 2
  (A), kalıcı). Kapsamı:
  - planın adını vermediği iç ad, hat içi sıra ve planın listelediği eşdeğer seçenek;
  - planlanan değişikliğin uygulamada bulunan içe aktarma, çağıran, test beklentisi, belge ya da eval tüketicisi;
  - plan metniyle gerçekleşen arasındaki davranışsız fark.

  Kayıt, `Tüketici:` ve `Yönetici kararı:` satırları ADR-102 madde 2'dedir; kararlar iş sonunda TL'ye tek tabloyla
  raporlanır. Şunlar bu istisnaya girmez: kapı, denetmen kararı, kullanıcıya görünen davranış, kabul ölçütü, veto
  alanında eşik / set / ölçüm tabanı, planın sabitlediği ad ve yol, test beklentisini zayıflatmak ya da planlanan
  testi daraltmak ve ADR-102 madde 2 (C) listesi.
```

### 3c. "Karar plan sürümüne bağlıdır" maddesinin son cümlesi

Eski:

```text
  `git diff <SHA> -- <plan>` boş olmalıdır; değilse karar düşmüştür. Plan değişirse: TL'ye gösterilir → yeni onay
  commit'i → denetmen yeniden denetler.
```

Yeni:

```text
  `git diff <SHA> -- <plan>` boş olmalıdır; değilse karar düşmüştür. Plan değişirse: TL'ye gösterilir → yeni onay
  commit'i → denetmen yeniden denetler. Plan yalnızca ADR-102 madde 2 (C) türünde değişir; (A) ve (B) türü kayıtla
  girer, plan metni değişmez. Hedef plan başına en çok iki sürüm ve iki tasarım turudur. Üçüncü tur gerekirse yönetici
  TL'ye önce "böl / daralt / devam" sorar.
```

### 3d. "ŞARTLI UYGUN" maddesi

Eski:

```text
- **ŞARTLI UYGUN kod izni değildir.** Şartlar plana işlenir, değişen plan TL'ye gösterilir, denetmen şartların
  karşılandığını doğrulayıp UYGUN verir; ancak ondan sonra kod yazılır.
```

Yeni:

```text
- **ŞARTLI UYGUN kod izni değildir.** Şartlar plana işlenir, değişen plan TL'ye gösterilir, denetmen şartların
  karşılandığını doğrulayıp UYGUN verir; ancak ondan sonra kod yazılır. Yalnızca ADR-102 madde 2 (A) / (B) türünde
  kalan bulgular için karar `UYGUN` olur ve kayıtta `TESLİM NOTLARI` yazılır (eksik test, belge ya da tablo satırı,
  gerekçe). Ölçüt: notun karşılanması tek yol bırakır; planın davranış, kabul ölçütü, test seviyesi ya da etki
  haritasının zorunlu tür cümlesini değiştirmez; değiştiriyorsa ŞARTLI UYGUN. Notları sahip ajan uygulamada karşılar,
  teslim kapısı her notu tek tek doğrular (ADR-102 madde 3).
```

### 3e. "Uygulamada plan dışına çıkmak" maddesi

Eski:

```text
- **Uygulamada plan dışına çıkmak gerekirse durulur** (yeni bulgu, yeni bağımlılık, plana sığmayan değişiklik) ve 2.
  adıma dönülür. "Küçük olduğu için" kapı atlanmaz.
```

Yeni:

```text
- **Uygulamada plan dışına çıkmak gerekirse durulur** (yeni bulgu, yeni bağımlılık, plana sığmayan değişiklik) ve
  yönetici türü belirler (ADR-102 madde 2):
  - (A) uygulama kararı;
  - (B) TL'ye tek soru, plan sürümü yok;
  - (C) 2. adıma dönülür.

  Tür belirsizse (C) geçerlidir. "Küçük olduğu için" kapı atlanmaz. Yönetici ve planner, TL isteğini aşan öneriyi
  plana koymaz; öneri önce TL'ye ayrı soru olarak, maliyetiyle gider.
```

### 3f. "Etki haritası" maddesi

Eski (ilk cümle; satır ortasında biter, satırın kalanı " arama komutu …" korunur):

```text
- **Etki haritası.** Plan var olan bir adın (fonksiyon, sınıf, sabit, modül, dosya, uç, olay, kısıt anahtarı, tablo /
  sütun) yerini, adını, imzasını ya da davranışını değiştiriyor ya da onu siliyorsa her ad için bütün tüketicileri
  ölçümle yazar:
```

Yeni:

```text
- **Etki haritası.** Plan var olan bir adın (fonksiyon, sınıf, sabit, modül, dosya, uç, olay, kısıt anahtarı, tablo /
  sütun) yerini, adını ya da imzasını değiştiriyor ya da onu siliyorsa her ad için bütün tüketicileri; davranışını
  değiştiriyorsa yalnızca sözleşme (`contract`), dış yüzey, üretilen şema, saklanan veri, başka modül ya da süreç
  (`apps/`) ve başka sahipli tüketicileri (ADR-102 madde 4) ölçümle yazar:
```

Eski (son cümleler):

```text
  geçerlidir. Uygulayan ajan yazmadan önce haritayı güncel HEAD'de yeniden ölçer; listede olmayan tüketici plan
  dışıdır (yukarıdaki madde) ve yönetici kapanış kararına girmez (ADR-098 ek 5 madde 1 a). Yalnızca ekleme yapan plan
  "Etki haritası: yok (yalnızca ekleme)" yazar (ADR-101).
```

Yeni:

```text
  geçerlidir. Uygulayan ajan yazmadan önce haritayı güncel HEAD'de yeniden ölçer. Davranış değişikliğinin çağıran /
  içe aktaran, test, eval ve belge tüketicilerini de `git grep` ile zorunlu olarak arar; testleri adımın hedefli
  testine girer, bunlar ADR-102 madde 2 (A)'dır. Planda yazılması zorunlu türden olup listede olmayan tüketici plan dışıdır (yukarıdaki madde). Yalnızca
  ekleme yapan plan "Etki haritası: yok (yalnızca ekleme)" yazar (ADR-101).
```

### 3g. §9 tablosu (`docs/ANAYASA.md:663`, satır ortası blok)

Eski:

```text
| Bir ad taşındı, yeniden adlandırıldı, silindi ya da imzası / davranışı değişti (sözleşme dışında da) | ilk satır + etki haritasındaki (§10) her tüketicinin testleri (tüketici test dosyasıysa kendisi);
```

Yeni:

```text
| Bir ad taşındı, yeniden adlandırıldı, silindi ya da imzası / davranışı değişti (sözleşme dışında da) | ilk satır + etki haritasındaki (§10) ve uygulamada bulunan (ADR-102 madde 2 A: uygulama kararı, `Tüketici:` satırı) her tüketicinin testleri (tüketici test dosyasıysa kendisi);
```

## 4. `docs/ANAYASA.md` §12 › Çıktı ve Neye bakar

Eski:

```text
**Çıktı:** `UYGUN` / `ŞARTLI UYGUN` (düzeltme listesi) / `UYGUN DEĞİL` (gerekçe), her bulgu `dosya:satır`, kanıt ve
```

Yeni:

```text
**Çıktı:** `UYGUN` (varsa `TESLİM NOTLARI`, ADR-102 madde 3) / `ŞARTLI UYGUN` (düzeltme listesi) / `UYGUN DEĞİL`
(gerekçe), her bulgu `dosya:satır`, kanıt ve
```

Eski (`docs/ANAYASA.md:849`, Neye bakar; satır ortası blok):

```text
test seviyeleri, §10 etki haritasının ölçümle ve eksiksiz yazılması (kendisi yeniden ölçer), §16 büyüme yolu,
```

Yeni:

```text
test seviyeleri, §10 etki haritasının ölçümle ve ADR-102 madde 4 eşiğine göre eksiksiz yazılması (kendisi yeniden
ölçer), §16 büyüme yolu,
```

## 4b. `docs/ANAYASA.md` §13 › Her değişiklik (`:867–870`)

Eski:

```text
**Her değişiklik:** TL onaylı plan commit'i ve denetmen UYGUN kaydı var, uygulama commit'i kayda atıf veriyor ve
kapsam planla aynı (§10);
```

Yeni:

```text
**Her değişiklik:** TL onaylı plan commit'i ve denetmen UYGUN kaydı var, uygulama commit'i kayda atıf veriyor ve
kapsam planla, kayıtlı uygulama kararları, (B) TL kararı kayıtları ve `Tüketici:` satırlarıyla aynı (§10, ADR-102);
```

Eski:

```text
yeni kalıp §5'teki ihtiyaç noktasında; etki haritasındaki (§10) her tüketici güncel ya da değişmediği gerekçeli;
```

Yeni:

```text
yeni kalıp §5'teki ihtiyaç noktasında; etki haritasındaki (§10) ve uygulamada bulunan (ADR-102 madde 2 A) her tüketici
güncel ya da değişmediği gerekçeli; `TESLİM NOTLARI` karşılanmış;
```

## 5. `CLAUDE.md:23–24`

Eski:

```text
  yoksa yeni kendi kodumuz. Az kod sınırı, sözleşmeyi, testi ve değişmezleri azaltmaz (§1). Değişen adın bütün
  tüketicileri planda (etki haritası, §10); taşıma davranışsız (§4.2.12). Ajan katmanı LangGraph + LangChain v1
```

Yeni:

```text
  yoksa yeni kendi kodumuz. Az kod sınırı, sözleşmeyi, testi ve değişmezleri azaltmaz (§1). Taşınan / silinen / adı
  değişen adın tüketicileri ve davranış değişikliğinin sözleşme tüketicileri planda (etki haritası, §10, ADR-102);
  taşıma davranışsız (§4.2.12). Ajan katmanı LangGraph + LangChain v1
```

`CLAUDE.md:29–31` (Kapısız kod yok) değişmez.

## 6. `.claude/skills/team-workflow/SKILL.md`

### 6a. Akış 2, 4 ve 5 (satır 79–85)

Eski:

```text
2. **Plan** — `planner` `docs/planlar/` altında yazar (modül, sözleşme, hazır çözüm notu §6, yama şüphesi §1.1,
   test planı §9, iş bölümü). **Dur:** TL'ye sunulur.
```

Yeni:

```text
2. **Plan** — `planner` `docs/planlar/` altında yazar: sayfa 1 TL için (en çok 3 karar sorusu), teknik ek (modül,
   sözleşme, hazır çözüm notu §6, yama şüphesi §1.1, test planı §9, iş bölümü). **Dur:** TL'ye sunulur.
```

Eski:

```text
4. **Tasarım kapısı** — `auditor` o commit'teki planı kendisi okur. Kaydı yönetici aynen yazar. **Dur:** UYGUN değilse
   kod yok; ŞARTLI UYGUN kod izni değildir.
5. **Uygulama** — sahip ajan yalnızca UYGUN planın kapsamını yazar; yazmadan önce planın etki haritasını güncel HEAD'de
   yeniden ölçer (§10); adım başı commit, `Denetim:` satırıyla; push yok.
```

Yeni:

```text
4. **Tasarım kapısı** — `auditor` o commit'teki planı kendisi okur. Kaydı yönetici aynen yazar. **Dur:** UYGUN değilse
   kod yok; ŞARTLI UYGUN kod izni değildir. UYGUN kayıttaki `TESLİM NOTLARI` görev özetine girer, uygulamada
   karşılanır. Üçüncü tur gerekirse önce TL'ye "böl / daralt / devam" (ADR-102 madde 5).
5. **Uygulama** — sahip ajan yalnızca UYGUN planın kapsamını yazar. Yazmadan önce planın etki haritasını güncel HEAD'de
   yeniden ölçer ve davranış değişikliğinin çağıran / içe aktaran, test, eval ve belge tüketicilerini `git grep` ile
   zorunlu olarak arar (§10). Adım başı commit, `Denetim:` satırıyla; push yok.
```

### 6b. "Dur ve rapor et" ve "Kapanış kararı" (satır 95–105)

Eski:

```text
`test-engineer` gerektiğinde çağrılır. **Dur ve rapor et:** plan dışı değişiklik (etki haritasında olmayan tüketici
dahil, §10), yeni bağımlılık ya da teknoloji (§6, §8), hazır çözüm bulunamaması (yama değil, TL'ye seçenek; §1.1),
denetmen UYGUN DEĞİL. "Başla", "devam et" kapı atlatmaz.

**Kapanış kararı (ADR-098 ek 5 madde 1):** TL bir plan için yetkiyi kendi sözüyle `docs/denetim/<tarih>-tl-karar-<plan>-<konu>.md`
kaydına yazdırdıysa yönetici o planın kapsamındaki davranışı değiştirmeyen kapanış kararlarını verir (planın adını
vermediği iç ad, planın sırasını belirlemediği hat içi sıra, planın listelediği eşdeğer seçenek); her kararı
`docs/denetim/<tarih>-yonetici-karar-<plan>-<konu>.md`'ye yazar, TL'ye raporlar; kararı uygulayan commit iletisinde
`Yönetici kararı: docs/denetim/<kayıt>.md`. Plan dışı değişiklik, kapı, denetmen kararı, dış yüzey, veri, bağımlılık,
§6 hazır çözüm seçimi, kabul ölçütü ve test planı, sahiplik ve istisnaları, veto alanı, anayasa / `.claude` metninde ve
planda sabit ad ve yol bu yetkiye girmez; "Dur ve rapor et" listesi aynen geçerlidir.
```

Yeni:

```text
`test-engineer` gerektiğinde çağrılır. **Dur ve rapor et:** plan dışı değişiklik (planda yazılması zorunlu türden olup
etki haritasında olmayan tüketici dahil, §10), yeni bağımlılık ya da teknoloji (§6, §8), hazır çözüm bulunamaması (yama
değil, TL'ye seçenek; §1.1), denetmen UYGUN DEĞİL. "Başla", "devam et" kapı atlatmaz. TL isteğini aşan öneri (genelleme,
yeni kural, komşu iş) plana konmaz; önce TL'ye ayrı soru olarak, maliyetiyle gider (ADR-102 madde 5).

**Uygulamada çıkan değişiklik (ADR-102 madde 2):** ajan durur, yönetici türü belirler.
- **(A) Uygulama kararı** (yönetici, kalıcı). Kapsamı:
  - planın adını vermediği iç ad, hat içi sıra, planın listelediği eşdeğer seçenek;
  - planlanan değişikliğin uygulamada bulunan içe aktarma, çağıran, test beklentisi (planlanan davranıştan türeyen),
    belge cümlesi ya da eval betiği tüketicisi;
  - plan metniyle gerçekleşen arasındaki davranışsız fark.

  Kayıt kuralı:
  - Aynı sahibin kendi yolundaysa commit iletisinde `Tüketici: <yol> — <neden>` yazılır.
  - Başka sahipliyse ya da plan metni farkıysa karar `docs/denetim/<tarih>-yonetici-karar-<plan>-<konu>.md`'ye
    yazılır, iletide `Yönetici kararı: docs/denetim/<kayıt>.md` bulunur ve iş o sahibin adımıdır.
  - Veto ve dış yüzey onayı commit başına kalır.
  - Kararlar iş sonunda TL'ye tek tabloyla raporlanır; (B) kayıtları aynı tabloda ayrı sütunda.
- **(B) TL'ye tek soru, plan sürümü yok.** Örnek konular: kullanıcıya görünen metin; kabul ölçütünü ve veto alanındaki
  eşiği / seti değiştirmeyen ölçüm ayrıntısı; teste ekleme. Kayıt `<tarih>-tl-karar-<plan>-<konu>.md`.
- **(C) Yeni plan sürümü + tasarım kapısı.** Bu türe girenler:
  - amaç ya da iş listesi, kabul ölçütü;
  - kullanıcıya görünen davranış (yalnızca metni (B));
  - dış yüzey, veri ve saklanan ad;
  - güvenlik, kiracı ve yetki;
  - veto alanında (`security`, `ai-quality`) eşik, set ya da ölçüm tabanı;
  - bağımlılık, §6 seçimi, yama;
  - sahiplik ve istisnaları, kural kapsamı;
  - anayasa / `.claude` metnindeki ad ve yol; planın sabitlediği ad ve yol.

Test silme ya da atlatma, test beklentisini zayıflatmak (assert kaldırma ya da gevşetme, skip / xfail, toleransı
genişletme) ya da planlanan testi daraltmak (seviye, kapsam), kabul ölçütünü gevşetme, kapı atlatma ve denetmen
kararını yorumlama hiçbir türe girmez. Tür belirsizse (C) geçerlidir. İş sonunda TL'ye tek özet verilir: yapılan,
uygulama kararları ve (B) kayıtları tablosu, açık riskler, ölçüm.
```

### 6c. Görev özeti, `Etki:` satırı (satır 118)

Eski:

```text
Etki:       <plandaki etki haritası satırları; yazmadan önce HEAD'de yeniden ölç, listede olmayan tüketici → dur>
```

Yeni:

```text
Etki:       <plandaki etki haritası satırları; HEAD'de yeniden ölç; davranışın çağıran / içe aktaran, test, eval ve belge tüketicilerini zorunlu ara → (A); zorunlu türde listede olmayan → dur>
Notlar:     <tasarım kaydının TESLİM NOTLARI; yoksa "yok">
```

### 6d. Kayıt ve trailer, `Yönetici kararı` maddesi (satır 166)

Eski:

```text
- **Yönetici kararı (ADR-098 ek 5 madde 1 d):** kapanış kararını uygulayan commit'te `Yönetici kararı: docs/denetim/<kayıt>.md`.
```

Yeni:

```text
- **Yönetici kararı (ADR-102 madde 2 A):** başka sahipli tüketiciyi ya da plan metni farkını uygulayan commit'te
  `Yönetici kararı: docs/denetim/<kayıt>.md`; aynı sahibin kendi yolundaki uygulama tüketicisinde
  `Tüketici: <yol> — <neden>` (betik denetlemez; reviewer ve teslim kapısı denetler).
```

## 7. `.claude/agents/planner.md`

### 7a. Plan iskeleti (satır 53–68, `text` şablon çiti)

Eski: `.claude/agents/planner.md:54–67` (çitin içi, aynen HEAD 561cfe74'teki gibi; `text` çiti `test_agent_docs.py`
çapa denetimi dışında). Çitin tamamı aşağıdakiyle değiştirilir.

Yeni (çitin içi):

```text
# <KOD> — <tek satır amaç>
**Durum: sürüm n (tarih), <TL onayı / denetmen kararı tek satır>.** Sürüm geçmişi sonda.
## Sayfa 1 — TL için         TL isteği (aynen) · ne · neden (ölçümle) · kapsam dışı · kararlar (en çok 3, her biri
                             öneri + alternatif) · kabul ölçütü · adım → sahip tablosu · risk; teknik terim yok
## Teknik ek
### Bugün (ölçüldü)         dosya / sembol / sayı
### Hazır çözüm notu (§6)    ihtiyaç | bakılan seçenekler | karar ve gerekçe
### Etki haritası (§10)      taşınan / silinen / adı ya da imzası değişen ad → bütün tüketiciler; davranışı değişen ad →
                             yalnızca sözleşme, dış yüzey, üretilen şema, saklanan veri, başka modül ya da süreç,
                             başka sahipli tüketiciler (ADR-102 madde 4); arama komutu, güncelleyen sahip ve adım ya
                             da "değişmez, çünkü …";
                             yalnızca eklemede "yok (yalnızca ekleme)"
### Tasarım                  modül (§2), sözleşme taslağı (contract, docs/03, docs/02), veri akışı, olay, desen
                             (§5), dosya listesi; yama şüphesi varsa "Yama değildir, çünkü …" (§1.1)
### Adımlar (adım başı commit) her adım: sahibi (team-workflow matrisi), dosyalar, Test (§9 seviyesi), Belge
### Anayasa / ADR etkisi       varsa; yoksa "yok"
### Doğrulama                  kapı komutları (gates skill'i), görsel doğrulama, teslim kapısı
### İzleme                     TL isteği → plan maddesi; denetmen şartı → plan maddesi
### Sürüm geçmişi              yalnızca ADR-102 madde 2 (C) türü değişiklik yeni sürüm açar
```

### 7b. İş bölümü, "Etki haritası iş bölümünü belirler" maddesinin ilk cümlesi (satır 90–92)

Eski:

```text
- **Etki haritası iş bölümünü belirler (§10):** her tüketici bir adıma ve sahibine bağlanır; başka sahipli tüketici ayrı
  adım (kapalı listedeki bağlı dosya, `.claude` yolu ve TL istisnası hariç); yalnızca tanımlandığı dosyada kullanılan ad
```

Yeni:

```text
- **Etki haritası iş bölümünü belirler (§10, eşik ADR-102 madde 4):** haritadaki her tüketici bir adıma ve sahibine
  bağlanır; davranış değişikliğinin aynı modüldeki çağıran / içe aktaran, test, eval ve belge tüketicisi planda değil,
  uygulamada zorunlu aranır (ADR-102 madde 2 A); başka sahipli tüketici ayrı adım (kapalı listedeki bağlı dosya,
  `.claude` yolu ve TL istisnası hariç); yalnızca tanımlandığı dosyada kullanılan ad
```

### 7c. "TL soruları öneriyle" bölümünün ilk cümlesi

Eski:

```text
Soru kapalı uçlu, öneri ve alternatif gerekçesiyle; karar verilince Durum satırına ve "TL kararları" tablosuna işlenir.
```

Yeni:

```text
Plan başına en çok 3 karar sorusu, sayfa 1'de; fazlası planın bölünmesi demektir. TL isteğini aşan öneri plana girmez,
ayrı soru olur (ADR-102 madde 5). Soru kapalı uçlu, öneri ve alternatif gerekçesiyle; karar verilince Durum satırına
ve "TL kararları" tablosuna işlenir.
```

### 7d. Rapor

Eski:

```text
`team-workflow` › Rapor biçimi; ayrıca: plan yolu ve sürümü, TL'ye sorular (öneriyle), hazır çözüm notunun özeti,
yama şüphesi (varsa), adım → sahip listesi, anayasa / ADR etkisi. Plan sunulduktan sonra dur ve TL cevabını bekle.
```

Yeni:

```text
`team-workflow` › Rapor biçimi; ayrıca: plan yolu ve sürümü, TL'ye sorular (en çok 3, öneriyle), hazır çözüm notunun
özeti, yama şüphesi (varsa), adım → sahip listesi, anayasa / ADR etkisi. Plan sunulduktan sonra dur ve TL cevabını
bekle.
```

## 8. `.claude/agents/auditor.md`

### 8a. Tasarım kapısı madde 12, ilk cümle

Eski (satır ortasında biter; satırın kalanı " Listeyi kendin yeniden ölç …" korunur):

```text
12. **Etki haritası (§10) ve taşıma (§4.2.12):** var olan bir adı değiştiren, taşıyan ya da silen planda her ad için
    arama komutu ve tüketici listesi var mı?
```

Yeni:

```text
12. **Etki haritası (§10, eşik ADR-102 madde 4) ve taşıma (§4.2.12):** taşınan, silinen, adı ya da imzası değişen her
    ad için bütün tüketiciler; davranışı değişen ad için sözleşme, dış yüzey, üretilen şema, saklanan veri, başka
    modül ya da süreç ve başka sahipli tüketiciler planda mı? Davranış değişikliğinin aynı modüldeki eksik çağıran /
    içe aktaran, test, eval ya da belge tüketicisi tasarım bulgusu değil, en çok `TESLİM NOTLARI` kalemidir.
```

### 8a2. Teslim kapısı madde 1

Eski:

```text
1. Planlanan yapıldı mı, fazlası / eksiği var mı? Kapsam, UYGUN kararı verilen plan sürümüyle aynı mı?
```

Yeni:

```text
1. Planlanan yapıldı mı, fazlası / eksiği var mı? Kapsam, UYGUN kararı verilen plan sürümüyle, kayıtlı uygulama
   kararlarıyla, (B) TL kararı kayıtlarıyla ve `Tüketici:` satırlarıyla aynı mı (ADR-102 madde 2)?
```

### 8b. Teslim kapısı madde 10'un "yönetici kapanış kararı" cümlesi

Eski:

```text
    `db-roles.toml` satırında `Güvenlik danışması:` var mı; yönetici kapanış kararı uygulanan commit'te
    `Yönetici kararı:` satırı ve kayıt var, karar ek 5 madde 1 (c) listesinin dışında mı; göç başı tek mi?
```

Yeni:

```text
    `db-roles.toml` satırında `Güvenlik danışması:` var mı; uygulama kararı (ADR-102 madde 2 A) uygulanan commit'te
    `Yönetici kararı:` satırı ve kayıt ya da `Tüketici:` satırı var, karar madde 2 (C) listesinin dışında mı; (B)
    konularında TL kararı kaydı var mı; tasarım kaydındaki her `TESLİM NOTLARI` kalemi karşılanmış mı; göç başı tek
    mi?
```

### 8c. Teslim kapısı madde 12, ikinci cümle

Eski (satır ortasında başlar ve biter; satırın kalanı korunur):

```text
    değişmiş)? Commit'lerin dokunduğu tüketiciler etki haritasında mı, haritadaki her tüketici güncellenmiş ya da
    gerekçeyle değişmemiş mi?
```

Yeni:

```text
    değişmiş)? Commit'lerin dokunduğu tüketiciler etki haritasında ya da uygulama kararı / `Tüketici:` satırında mı,
    haritadaki her tüketici güncellenmiş ya da gerekçeyle değişmemiş mi?
```

### 8d. Karar

Eski:

```text
- **UYGUN** — ihlal yok.
```

Yeni:

```text
- **UYGUN** — ihlal yok; ya da yalnızca ADR-102 madde 2 (A) / (B) türünde bulgu var ve bunlar `TESLİM NOTLARI`
  olarak yazılır (teslimde tek tek doğrularsın). Ölçüt: notun karşılanması tek yol bırakır; planın davranış, kabul
  ölçütü, test seviyesi ya da etki haritasının zorunlu tür cümlesini değiştirmez; değiştiriyorsa ŞARTLI UYGUN. (C) türü
  bulgu ŞARTLI UYGUN ya da UYGUN DEĞİL'dir; tür belirsizse (C).
```

### 8e. Rapor çiti (`text` şablon)

Eski:

```text
ÖNERİLER (karar etkilemez): ...
```

Yeni:

```text
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): <yok | n. dosya:satır — eksik, karşılayan adım>
ÖNERİLER (karar etkilemez): ...
```

## 9. `.claude/skills/review-format/SKILL.md:98`

Eski:

```text
- [ ] Dokunulan her tüketici planın etki haritasında; haritada olup dokunulmayan tüketici gerekçeli.
```

Yeni:

```text
- [ ] Dokunulan her tüketici planın etki haritasında ya da commit iletisinde `Tüketici:` / `Yönetici kararı:` satırında
      (ADR-102 madde 2 A); haritada olup dokunulmayan tüketici gerekçeli; davranış değişikliğinin `git grep` ile
      bulunan çağıran / içe aktaran, test, eval ve belge tüketicisi atlanmamış; test beklentisi zayıflatılmamış.
```

## 10. `docs/denetim/README.md`

Eski:

```text
- İçerik: denetmen çıktısı **değiştirilmeden** (PLAN SÜRÜMÜ = TL onaylı plan commit'inin SHA'sı, KARAR, ÖZET,
  BULGULAR, ÖNERİLER). Kaydı yönetici (ana oturum)
```

Yeni:

```text
- İçerik: denetmen çıktısı **değiştirilmeden** (PLAN SÜRÜMÜ = TL onaylı plan commit'inin SHA'sı, KARAR, ÖZET,
  BULGULAR, UYGUN'da varsa TESLİM NOTLARI, ÖNERİLER). Kaydı yönetici (ana oturum)
```

Eski:

```text
- TL kararı (tek seferlik istisna, yetki, vazgeçme): `<tarih>-tl-karar-<plan>-<konu>.md` (TL'nin sözü aynen, kapsam,
  süre). `TL istisnası:` ve yönetici yetkisi bu kayda atıf verir (ADR-098 ek 5 madde 1, 4).
- Yönetici kapanış kararı: `<tarih>-yonetici-karar-<plan>-<konu>.md` (konu, seçenekler, karar, gerekçe, ek 5 madde 1 (c)
  dışında olduğunun gerekçesi); uygulayan commit `Yönetici kararı:` satırıyla atıf verir.
```

Yeni:

```text
- TL kararı (tek seferlik istisna, vazgeçme, ADR-102 madde 2 (B) tek soru): `<tarih>-tl-karar-<plan>-<konu>.md` (TL'nin
  sözü aynen, kapsam). `TL istisnası:` bu kayda atıf verir (ADR-098 ek 5 madde 4).
- Yönetici uygulama kararı (ADR-102 madde 2 A; başka sahipli tüketici ya da plan metni farkı):
  `<tarih>-yonetici-karar-<plan>-<konu>.md` (konu, seçenekler, karar, gerekçe, madde 2 (C) dışında olduğunun
  gerekçesi); uygulayan commit `Yönetici kararı:` satırıyla atıf verir. Aynı sahibin kendi yolundaki tüketici kayıtsız,
  iletide `Tüketici:` satırıyla.
```

---

## Sürüm 1 → 2 (`docs/denetim/2026-12-04-ss-anayasa.md`)

| Bulgu / öneri | Madde |
|---|---|
| 1 — (C) listesine düşen dört kalem, test beklentisini zayıflatma yasağı, (B) ölçüm ayrıntısı daraltması | 1 (ADR madde 2), 3b, 6b |
| 2 — uygulamada zorunlu arama: çağıran / içe aktaran, test, eval, belge | 1 (ADR madde 4), 3f, 6a, 6c; ayrıca 7b, 8a, 9 |
| 3 — §9 `:663`, §13 `:867–870`, auditor teslim madde 1 | 3g, 4b, 8a2; `SS.md` › Etki haritası |
| 4 — teslim notu ölçütü ve madde 3 geri dönüşü | 1 (ADR madde 3, Geri dönüş), 3d, 8d |
| Öneri — satır ortası eski bloklar | Biçim notu; 3f, 3g, 4, 8a, 8c başlıkları |
| Öneri — 7b satır kırılımı | 7b |
| Öneri — "başka modül ya da süreç" | 1 (ADR madde 4), 3f, 7a, 8a; ADR-101 işareti |
| Öneri — `ANAYASA.md:849` | 4 |
| Öneri — `docs/adr/README.md:5076` | 2 (ADR-101 işareti) |
| Öneri — (B) kayıtları iş sonu tablosunda ayrı sütun | 1 (ADR madde 2 A), 6b |

## İnceleme notu (denetmen için)

- **Kapı daralması (auditor › Anayasa incelemesi madde 1):** madde 2 (A) ve madde 3, doğrulamanın bir kısmını koddan
  önceden teslim kapısına taşır. Sınırlar ADR-102'de yazılıdır:
  - (C) kapalı listesi;
  - "belirsizse (C)" kuralı;
  - hiçbir türün izin vermediği işler;
  - teslimde tek tek doğrulama;
  - geri dönüş.
- **Çelişki taraması:** "ŞARTLI UYGUN kod izni değildir" geçen yedi yer değişmiyor (`SS.md` › Etki haritası).
  "kapanış kararı" geçen her yer bu taslakta. ADR-098 ek 5 madde 1 ve ADR-101 madde 1 gövdeleri tarihçe olarak kalır,
  başlarına işaret konur.
- **Kapsam cümleleri:** §9 tablosu (3g), §12 Neye bakar (4), §13 (4b) ve `auditor.md` teslim madde 1 (8a2) kayıtlı
  uygulama kararlarını, (B) kayıtlarını ve `Tüketici:` satırlarını kapsama alır.
- **`test_agent_docs.py`:** yeni ters tırnaklı yol yok (yalnızca `<…>` yer tutuculu adlar); yeni alıntı çiti yok
  (`text` şablon çitleri denetim dışı).
