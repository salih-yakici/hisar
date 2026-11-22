# Anayasa incelemesi — DZ2 adım 4b (63641799)

Tarih: 2026-11-23

PLAN SÜRÜMÜ: `docs/planlar/DZ2.md` @ eb95ddf1edb20dac8f5834d4b0c63055e12dea16 (tasarım kapısı UYGUN: `docs/denetim/2026-11-23-dz2-v5-tasarim.md`). İlgili bölümler B3'ün başı ("Adım 5'ten önce anayasa commit'i (adım 4b)") ve C3 (§1.1 izin yolu).

İncelenen commit: `63641799f98bcb814e382bf800629a624d706b81`. Değişen dosyalar `docs/ANAYASA.md`, `docs/adr/README.md` (ADR-094 ek 2) ve `docs/denetim/2026-11-23-dz2-izin.md`. İletideki onay satırı: `TL onayı: 2026-11-23 — "Hatalı dosyalar tabanda" · "DZ4 adım 10'a ekle" · "Daralt" · "İzin listesine al"`. `git diff eb95ddf1 63641799 -- docs/planlar/DZ2.md` boş. Metni `git show 63641799` ile kendim okudum.

KARAR: **ŞARTLI UYGUN**

ÖZET: pyright tabanı metni (§15 girişi, §15.32, ADR-094 ek 2) plan B3 ve TL kararıyla eşleşiyor. §1.1'in istediği her parça yerinde: ADR, izin kaydı, §15 maddesi, kaldırma koşulu ve tarihi, kodda `YAMA(TL izni: …)` işareti. Yine de beş sorun var:
- S5 playground için yazılan gerekçe, kendi kaldırma koşuluyla çelişiyor.
- Kaldırma koşulları DZ5'te planlanmamış işe dayanıyor.
- §4.2 tablosundaki S11 metni, daraltılmış kuralla çelişiyor.
- §15.32'deki "boşaltan plan yok" cümlesi, TL'nin "DZ4 adım 10'a ekle" kararından sonra eskimiş.
- İzin kaydının adı `docs/denetim/README.md` biçimine uymuyor.

Beşi de belge düzeltmesi. TL onaylı düzeltme commit'inden sonra yeniden çağrılırım. Adım 5 ve 7b bu incelemenin UYGUN kaydı olmadan başlamaz (plan B3).

## BULGULAR (önem sırasıyla)

1. **[ANAYASA §1.1 (TL izinli yama: kaldırma koşulu), §6]** `docs/ANAYASA.md` §15.34, ADR-094 ek 2 (§1.1 kalemleri tablosu, S5 satırı) ve `docs/denetim/2026-11-23-dz2-izin.md` — S5 playground girdisi kendi içinde çelişkili.
   - **(a) Gerekçe ile kaldırma koşulu birbirini dışlıyor.**
     - Gerekçe: "`SidePanel` denetimli (`open` / `onOpenChange`) form paneli iskeletidir, bu kullanımı karşılamıyor".
     - Kaldırma koşulu: "DZ5 adım 3 `side-panel`'e taşır".
     - Gerekçe doğruysa koşul hiç gerçekleşmez. Koşulun gerçekleşmesi için önce `SidePanel`'in tetikleyicili bir kip kazanması gerekir; bu da hiçbir planda yok.
   - **(b) "Kaynak tanımda olmayan dört girdi" ifadesi S5 için yanlış.**
     - Kaynak tanım: `docs/denetim/2026-11-22-duzenli-kod-standardi-onyuz.md` S5 satırı, "`@/components/ui/sheet` yalnızca `side-panel` **ve izinli playground**".
     - Bu girdi kaynakta değil, onaylı DZ2 sürüm 3 C2 tanımında yok. §1.1 yoluna konmasının gerekçesi de buydu (`docs/denetim/2026-11-23-dz2-v4-tasarim.md` bulgu 2, S5 maddesi).
   - **Düzeltme:**
     - (b) için §15.34'te ve ADR'de ifade şöyle değişsin: "onaylı tanımda (DZ2 sürüm 3 C2) olmayan dört girdi; S5 playground kaynakta izinli, onaylı tanımda değil".
     - (a) için TL iki seçenekten birini seçsin:
       - Kaldırma koşulu "DZ5 adım 3 `SidePanel`'e tetikleyicili kip ekler ve playground ona geçer" olur.
       - Ya da girdi kalıcı izin listesi girdisi olarak kalır, kaynağın "izinli playground" tanımına dayanır. Bu durumda §15.34'ten ve izin kaydından çıkar; ADR-094 ek 2'nin "Kaynağa dönüş" kalemine taşınır. S5 tavanı (1 → 3) ADR ekinde kalır (§4.2 › İzin listesi).

2. **[ANAYASA §1.1 ("kaldırma koşulu ve tarihi"), inceleme maddesi 2]** §15.34 ve izin kaydının "Kaldırma" bölümü — dayanılan iş DZ5'te yok.
   - **Sorun:** Koşul "DZ5 adım 3 / 11 bu dosyaları `side-panel`'e ve kaynak ad kalıbına taşıyınca" diyor. `docs/planlar/DZ5.md`'de böyle bir iş yok.
   - **Kanıt:** `grep -i "playground|side-panel|SidePanel|charts|sections"` DZ5'te yalnızca satır 266 (koşu anahtarları), 322 (recharts teması) ve 367 (`playground.tsx` effect) satırlarını buluyor. `voice-charts.tsx` ya da landing bölüm dosyalarının yeniden adlandırılması, playground'un panel geçişi plana yazılmamış.
   - **Sonuç:** Koşul, sahibi olmayan bir işe bağlı. Tarih güvencesi (2027-01-31'de TL karar verir) olsa da metin, planda olmayan bir işi "DZ5 adım 3 / 11" diye kesinmiş gibi gösteriyor.
   - **Düzeltme:** Metin şöyle yazılsın: "DZ5 adım 3 / 11'e eklenecek iş (DZ5 planı bu sürümde değişmez; DZ2 teslim raporunda TL'ye)". Ya da DZ5'in bir sonraki sürümüne bu iş eklensin (TL onayı + tasarım kapısı) ve §15.34 o sürüme atıf versin. Proje bunu DZ2 B3'teki "DZ3 uygulamasına not" kalıbıyla zaten yapıyor.

3. **[ANAYASA §4.2 › Kod standardı; inceleme maddesi 2 — iç tutarlılık]** `docs/ANAYASA.md` satır ~314, §4.2 tablosu ön yüz S1–S17 satırı — S11 metni daraltılmış kuralla çelişiyor.
   - **Sorun:** Tablo hâlâ şöyle diyor: "kısıt mesajında sayı gömülmez (`t("…")` ve zod mesajlarında rakam yok …; `schemas.ts`'te `.max(<sayı>)` / `.min(<sayı>)` değişmezi taban listeli — S11 otomatik kısmı)".
   - **Ek 2'nin tanımı:** ADR-094 ek 2 ve plan C3, S11'i şuna daraltıyor: yalnızca "en fazla / en çok / en az <sayı>" ve `.max(<sayı>)`. Ek, "`.min(0)` / `.min(1)` ve kısıtla ilgisiz rakamlı metin §7.10 konusu değildir" diyor.
   - **Sonuç:** Bağlayıcı metin anayasa. 7b'de daraltılan test, bu hâliyle anayasanın yazdığı kuraldan dar kalır. Teslim kapısında bu, kuralın daraltılması olarak görünür (§1.1 madde 5).
   - **Düzeltme:** Tablodaki S11 ifadesi ek 2'deki tanıma çekilsin: "`t("…")` / zod mesajında 'en fazla / en çok / en az <sayı>' yasak, yer tutucu `{{max}}`; `schemas.ts`'te `.max(<sayı>)` taban listeli".
   - **Not:** S6 için tablodaki "biçim … tek yardımcıda" ifadesi daraltmayla çelişmiyor.

4. **[ANAYASA §15; inceleme maddesi 6 — eskimiş hüküm]** `docs/ANAYASA.md` satır 887–890, §15.32 "Boşaltan planı olmayan tabanlar … Boşaltan plan yok — DZ2 teslim raporunda TL'ye" — TL kararından sonra eskimiş.
   - **Kanıt:**
     - TL bu tabanları DZ4 adım 10'a verdi ("DZ4 adım 10'a ekle"; bu commit'in onay satırında da var).
     - DZ4 sürüm 12 (`b0b65134`, UYGUN: `docs/denetim/2026-11-23-dz4-v12-tasarim.md`) satır 571–585'te işi yazıyor: N818 10, BLE001 (backend 6, tests 3, infra 1), `infra/` 43'ün dökümü.
     - Commit bu maddeye dokunduğu hâlde cümleyi güncellememiş.
   - **Düzeltme:** Alt madde "→ DZ4 adım 10 (`docs/planlar/DZ4.md`, 'Sahipsiz ruff tabanları', TL 2026-11-23)" olsun. DZ4'te gerçekten sahibi olmayan bir kalem kalırsa (ör. `evals/` 18, DZ4'te ayrıca yazılı değilse) yalnızca o kalem "boşaltan plan yok" olarak kalsın.

5. **[ANAYASA §10 "Kayıt … adlandırma `docs/denetim/README.md`"]** `docs/denetim/2026-11-23-dz2-izin.md` — adı README biçimine uymuyor.
   - **Kanıt:** README satır 20: "TL yama izni (§1.1) ADR + burada kayıt olur: `<tarih>-yama-izni-<konu>.md`".
   - **Neden şimdi:** Bu yol 7b'de koda `YAMA(TL izni: …)` işareti olarak yazılacak. Ad, işaretler konmadan düzeltilirse maliyeti sıfıra yakın.
   - **Düzeltme:** Dosya `2026-11-23-yama-izni-dz2-izin-listesi.md` olarak adlandırılsın; §15.34, ADR-094 ek 2 ve kaydın kendi içindeki atıflar güncellensin. Kayıt bir denetmen kararı değil, bu yüzden README satır 10'daki "yeniden adlandırılmaz" kuralı ona uygulanmaz. TL farklı bir yol seçerse README'nin biçimi ADR'yle değişmeli.

## Uygulayıcının bildirdiği belirsizlikler

1. **S5 yolu:** Plan C3'teki `features/assistants/components/playground/…` yolu depoda yok. Gerçek dosyalar `frontend/src/components/shared/playground/{layout,run-details}.tsx` (`ls` ile doğruladım). Anayasa doğru yolu yazmış, uygun. Plan metnindeki hata bir sonraki plan sürümünde ya da teslim raporunda sapma olarak yazılmalı. **§12:** v5 tasarım kapısında bu yolu doğrulamadım.
2. **Kaynakta "izinli playground":** Doğru, bulgu 1b. Kaynakta izinli olan bir girdinin §1.1 yoluna konması kapıyı gevşetmez, daha sıkı tutar. Bu yüzden ihlal değil. Sorun yalnızca metnin doğruluğu ve kaldırma koşulunun gerekçeyle çelişmesi (bulgu 1).
3. **DZ5'te yazılı olmayan taşıma:** bulgu 2.
4. **S12 tavanlarının bugünkü sayıya (1, 6) eşitlenmesi:** uygun. "Yeni kullanımı yasak: tavan büyümez, kalıba yeni dosya giremez" cümlesi §1.1'in yeni kullanım yasağını karşılıyor.
5. **İzin kaydının adı:** bulgu 5.
6. **§15.32'deki eskimiş cümle:** bulgu 4.
7. **§4.2 pyright satırı ve "tek kapı":** karar etkilemez, öneri olarak aşağıda.

## Doğrulananlar

- **pyright CLI:** `--outputjson` var ("Output results in JSON format"). Çıkış kodları: 0 hata yok, 1 hata var, 2 ölümcül hata, 3 yapılandırma okunamadı, 4 geçersiz parametre. "Çıkış koduna değil tabana bakar" tasarımı bu kodlarla uyumlu. Yine de test 2–4 kodlarında (araç ya da yapılandırma hatası) kırmızı vermeli; aşağıdaki öneriye bakın.
- **Plan B3 ile uyum:** §15 girişi ve §15.32'deki pyright metni B3'le birebir. "basic kip" ifadesi kalkmış.
- **Kaynağa dönüş kalemleri (S2 logo, S11, S6 harf katlama, S12 `parts` / `sections` / `fields`):** kaynak satırlarıyla eşleşiyor (`…onyuz.md` S2 "izinli logo dosyalarında", S11 `k("…(en çok|en fazla|en az) \d…")`, S12 "ad kalıbı izin listesi"). "Yama değildir, çünkü …" gerekçeleri doğru.
- **§1.1 parçaları:** ADR + kayıt + §15 maddesi + kaldırma koşulu ve tarihi + kodda `YAMA(TL izni: …)` işareti (7b ile) mevcut. Koşulun içeriği bulgu 1 ve 2'ye bağlı.

## ÖNERİLER (karar etkilemez)

- **§4.2 pyright satırı:** Şu an "pyright (`[tool.pyright]`, CI), `tests/test_type_checking.py`" diyor. "Tek CI kapısı `tests/test_type_checking.py` (pyright `--outputjson`, `pyright_errors.json` tabanıyla tam eşitlik)" olarak yazılması, §15 ve ek 2 ile aynı dili kurar.
- **`test_type_checking.py` çıkış kodları:** Test, pyright çıkış kodu 2–4'te (ölümcül hata, yapılandırma, parametre) tabana bakmadan kırmızı vermeli. Aksi hâlde boş JSON "hata yok" diye okunur.
- **§12:** v5 tasarım kapısında S5 dosya yolunu ve C3 kaldırma koşulunun DZ5'te karşılığı olup olmadığını doğrulamadım. Önceki UYGUN kararım bu iki noktada eksikti.

## Kaynaklar

- `git show 63641799`; `git diff eb95ddf1 63641799 -- docs/planlar/DZ2.md` (boş); `git show eb95ddf1:docs/planlar/DZ2.md` (B3 satır 247–288, C3 satır 354–381)
- `docs/denetim/2026-11-22-duzenli-kod-standardi-onyuz.md` S1–S16 tablosu (S2, S5, S6, S11, S12 satırları)
- `docs/denetim/2026-11-23-dz2-v4-tasarim.md` (S5 playground değerlendirmesi), `docs/denetim/2026-11-23-dz2-v5-tasarim.md`
- `docs/planlar/DZ4.md` satır 571–585 (sürüm 12, `b0b65134`); `docs/denetim/2026-11-23-dz4-v12-tasarim.md`
- `docs/planlar/DZ5.md` (satır 266, 322, 367; playground / side-panel / charts / sections işi yok)
- `docs/denetim/README.md` satır 10, 20
- `docs/ANAYASA.md` satır ~310–316 (§4.2 tablosu), 844–890 (§15 girişi, §15.32), 986–993 (§15.34)
- `frontend/src/components/shared/playground/` (`layout.tsx`, `run-details.tsx`); `frontend/src/test/rules/style.ts:66`
- https://github.com/microsoft/pyright/blob/main/docs/command-line.md (`--outputjson`, çıkış kodları)
