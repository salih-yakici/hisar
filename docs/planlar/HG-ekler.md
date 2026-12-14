# HG ekleri — harfiyen metinler (plan `docs/planlar/HG.md` sürüm 2)

Yürürlük adım 3a'da TL onaylı commit'le. Satır numaraları `3e66e69b` (main) içindir. Uygulayan, satırları güncel
HEAD'de yeniden bulur; metin aynıysa numara farkı yalnızca yerdir (keşif). "→" sağındaki metin harfiyen girer.

## E0 — ADR-105 (`docs/adr/README.md` sonuna, ADR-104'ten sonra `---` ile)

```markdown
## ADR-105 — Tek akış: tek plan, tek tasarım turu, tek kontrol; ajan hook'ları (HG, 2026-12-14)

**Durum:** kabul (TL 2026-12-14: "Bu ADR son geliştirmeden bağımsız tüm platfromu kapsamalı hook tarafı okey";
"Kritikleri engellesin"; iş başına tek kayıt: "Evet, tek dosya"). Plan `docs/planlar/HG.md` sürüm 2.

**Bağlam.** Platformdaki her iş (kod, test, altyapı, katalog, değerlendirme, alan belgesi) aynı sırayla ilerler: plan,
TL onayı, tasarım kapısı, kod, inceleme, teslim kapısı, push. Bu sıra doğrudur ve kalır. Zamanla sıranın içine,
küçük bir bulguyu yeni plan sürümüne, yeni tasarım turuna, ara incelemeye ya da yeni kayıt dosyasına çeviren kurallar
eklendi. Bu kurallar aynı işe birden çok kez baktırır; denetimin gücünü artırmaz.

**Karar.**
1. **Tek akış.** Hangi iş olursa olsun: plan → TL onayı → tasarım kapısı (tek tur) → kod → tek kontrol (sonda) →
   TL push onayı → CI → birleştirme. İş türüne göre ayrı yol (hafif / tam) yoktur.
2. **Plan tek sayfadır:** amaç, kabul ölçütleri, etki haritası (§10, eşik ADR-102 madde 4), riskli alanlar (güvenlik,
   kiracı, dış API, veri), adım → sahip, en çok üç TL sorusu (önerili); varsa hazır çözüm notu (§6) ve yama şüphesi
   (§1.1). Uygulama ayrıntısı (iç ad, dosya içi yapı, kod ya da test metni) planda yer almaz. Harfiyen metin yalnızca
   işin konusu anayasa, ADR, `.claude` ya da kullanıcıya görünen metinse yazılır ve ayrı ek dosyada durur.
3. **Doğrulama erken yapılır.** Altyapı ya da dış bileşen (imaj, sürüm, model, tarayıcı, dış API, LiteLLM, küme)
   işinde kabul ölçütünü sınayan gerçek denetim ya da derleme plan onayından önce bir kez, oturumun geçici dizininde
   koşulur; çıktısı plana girer. Koşulamıyorsa nedeni ve koşulacağı adım planda yazılır.
4. **Tasarım kapısı tek turdur.** Denetmen bakar; plan riskli alan işaretliyse `security`, dış API'de
   `public-api-engineer`, kalite veto alanında `ai-quality` aynı turda bakar. Kararlar:
   - `UYGUN`: bulgular `TESLİM NOTLARI` olarak kayda yazılır. Plan dosyası değişmez; plan ve notlar birlikte işin
     tanımıdır. Notları sahip ajan karşılar, tek kontrol her notu doğrular.
   - `YENİDEN`: yalnızca bulgu kabul ölçütünü ya da kapsamı değiştiriyorsa. Yeni plan sürümü, TL onayı, yine tek tur.
   - `UYGUN DEĞİL`: iş durur, TL karar verir.
   Kod yalnızca `UYGUN` kararla yazılır. Tasarım kapısında `ŞARTLI UYGUN` kararı yoktur.
5. **Keşif tur açmaz.** Kod sırasında çıkan her şey (yeni sürüm bulgusu, betik hatası, eksik tüketici, iç ad, sıra,
   kayıt yeri …) planı iptal etmez. Sahip ajan çözer, commit iletisine `Keşif: <ne> — <çözüm>` yazar; keşifler teslimde
   TL'ye tek tabloyla raporlanır. **Yeni tur yalnızca şu üç tetikle açılır:**
   - kabul ölçütü değişir (kullanıcıya görünen davranış ve veto alanında eşik / set dahil);
   - kapsam genişler (yeni iş, yeni bağımlılık ya da teknoloji, yama);
   - güvenlik, kiracı sınırı, veri (göç, saklanan ad) ya da dış API'ye planda olmayan bir dokunuş.
   Tetikte iş durur, TL'ye tek soru gider; TL kabul ederse madde 4'teki `YENİDEN` yolu izlenir. Tür belirsizse
   tetiktir. Hiçbir keşif şunlara izin vermez: testi silmek, atlatmak ya da beklentisini zayıflatmak, planlanan testi
   daraltmak, kabul ölçütünü gevşetmek, kapı atlatmak, denetmen kararını yorumlamak.
6. **Tek kontrol, sonda.** Aşama sonunda, push'tan önce reviewer, denetmen ve gerekiyorsa `security` / `ai-quality`
   (veto alanı) ile `public-api-engineer` (dış API) birlikte bakar. Kod ya da teste ait bulgu aynı kapıda kapanır:
   düzeltme commit'leri atılır, bulguyu veren rol yalnızca açık bulguları doğrular, karar aynı kayıt bölümüne yazılır.
   Teslimdeki `ŞARTLI UYGUN` böylece kapının içinde `UYGUN`'a döner; yeni tur açılmaz. Bulgu bir tetikse madde 5.
   Veto ve dış sözleşme onayı bu iki noktada (tasarım, tek kontrol) verilir; commit başına ayrı onay ve iş ortasında
   ara inceleme yoktur. Push yalnızca `UYGUN` tek kontrolle yapılır.
7. **İş başına tek kayıt dosyası** (`docs/denetim/<tarih>-<iş>.md`). Her kapı kararı ve TL kararı sona numaralı bölüm
   olarak eklenir; önceki bölüm değişmez, değişirse karar düşer. CI (`tl_approval.py`) kayda yalnızca sona eklendiğini
   ve atıf yapılan plan SHA'sının son tasarım bölümünün `KARAR: UYGUN` olduğunu denetler. Eski kayıtlar geçerlidir:
   bölümsüz dosya tek tasarım bölümüdür.
8. **Ajan hook'ları** (`.claude/settings.json`, betik `.github/scripts/agent_hooks.py`). Engeller: `.env` okuma ya da
   tarama, `git push --force` ve türevleri, `git rebase`, `-F` dışı ya da `tl_approval.py --pending`'den geçmeyen
   `git commit`. Geri bildirim: düzenlenen dosyada ruff, prettier, eslint. Alt ajan bitişinde aralık denetimi. Hook
   erken uyarıdır, CI bağlayıcı kalır. `.claude/settings.json` değişikliği anayasa değişikliği gibi işlem görür.
9. **Değişmeyenler.** §7 değişmezleri, `security` ve `ai-quality` vetosu, `public-api-engineer` onayı, kiracı
   izolasyonu, §8 yığın tablosu, "bir satır dahil kapısız kod yok", `TL onayı:` ve `Denetim:` satırları, CI, etki
   haritası, adım başı commit, aynı anda tek aşama kodu, acil durum yolu, düzenli denetim, anayasa değişikliği
   incelemesi. Değişen yalnızca aynı işe kaç kez bakıldığıdır.
10. **Yürürlükten kaldırılanlar.** Bu karar şunları kaldırır ya da değiştirir (metinler anayasa ve rol dosyalarından
    aynı commit'te silinir): tasarım kapısında `ŞARTLI UYGUN` ve şart sonrası yeniden denetim; `TESLİM NOTLARI`'nın
    "tek yol" ölçütü; ADR-102 madde 2'nin (A) / (B) / (C) ayrımı ve kayıt dosyaları (`yonetici-karar`, `tl-karar`),
    `Yönetici kararı:` ve `Tüketici:` satırları; "planın sabitlediği ad ve yol"un yeni sürüm açması; listede olmayan
    tüketicinin işi durdurması; iki tur hedefi ve üçüncü tur sorusu; teslimde şart sonrası yeni kayıt dosyasıyla
    yeniden teslim; sahipler arası zincirde ara inceleme; veto ve dış sözleşme onayının commit başına verilmesi; her
    kararın ayrı dosyası.

**Gerekçe.** Bir işe ne kadar sık bakıldığı ile ne kadar iyi bakıldığı ayrı şeylerdir; güvence, doğru noktada bir kez
ve eksiksiz bakmaktan gelir. Tasarımda kabul ölçütü, kapsam ve riskli alanlar; sonda ise kodun kendisi denetlenir, bu
iki nokta arasında çıkan küçük konular kaydedilip sonda doğrulanır. Gerçek risk taşıyan değişiklikler (kabul ölçütü,
kapsam, güvenlik, kiracı, veri, dış API) yine yeni tura gider; bu yüzden hiçbir güvence gevşemez. Kayıt tek dosyada
toplanınca hem karar izi korunur hem de kaydın kendisi yeni iş doğurmaz.

**Reddedilenler.**
- Tasarım kapısını küçük işlerde atlamak: "bir satır dahil" ilkesini boşaltır.
- `ŞARTLI UYGUN`'u kod izni yapmak: kabul ölçütünü değiştiren bulgu da kodu başlatırdı; yerine `YENİDEN` ayrımı.
- İşe göre hafif / tam yol: ikinci bir akış ve sınıflama tartışması doğurur; riskli alan işareti aynı işi görür.
- Yalnızca CI'a güvenip tek kontrolü kaldırmak: CI mimari uygunluğu ve kapsamı ölçmez.
- Git `commit-msg` kancası: yerelde atlanabilir (ADR-093); Claude Code hook'u ajan araç çağrısına bağlıdır.

**Geri dönüş koşulu.**
- Kaldırılan bir ara kontrolün yakalayacağı bir hata push'tan sonra (CI ya da sunucuda) çıkarsa o kontrol bu ADR'ye
  ekle geri gelir.
- Bir keşfin sonradan tetik türünde olduğu anlaşılırsa o tür madde 5 tetik listesine ekle girer.
- Tek kayıt dosyası bir karar düşmesini kaçırırsa madde 7 geri alınır, dosya başına karara dönülür.
- Hook kuralı yanlış pozitifle işi engellerse kural TL onaylı `settings.json` commit'iyle kapatılır; CI kalır.
- Sonraki üç işte yönetici tasarım ve teslim turu, kayıt dosyası ve TL sorusu sayısını TL'ye tek tabloyla raporlar.
```

## E1 — ADR işaret notları ve ADR-103 ek 2 (`docs/adr/README.md`; ADR metni tarihçedir, silinmez)

Her işaret ilgili maddenin başına köşeli parantezle eklenir (ADR-101 / ADR-102 emsali):

| Yer | Eklenen işaret |
|---|---|
| ADR-098 ek 5 madde 1 (`:4998`, mevcut işaretten sonra) | `[**ADR-105 ile kaldırıldı:** kayıt dosyası ve `Yönetici kararı:` satırı yok; uygulama seçimi `Keşif:` satırıdır.]` |
| ADR-098 ek 5 madde 2 (`:5017`) | `[**ADR-105 madde 6 ile kaldırıldı:** ara inceleme ve commit başına veto / onay yok; tek kontrol sonda.]` |
| ADR-098 ek 5 madde 4 (`:5031`) | `[**ADR-105 madde 7 ile değişti:** TL kararı işin kayıt dosyasında bölümdür; `TL istisnası:` satırı kalır.]` |
| ADR-101 madde 1 (`:5193`, mevcut işaretten sonra) | `[**ADR-105 madde 5 ile değişti:** listede olmayan tüketici keşiftir; riskli alana değiyorsa tetiktir.]` |
| ADR-102 madde 1 (`:5270`) | `[**ADR-105 madde 2 ile değişti:** plan tek sayfa, uygulama ayrıntısız.]` |
| ADR-102 madde 2 (`:5274`) | `[**ADR-105 madde 5 ile kaldırıldı:** (A) / (B) / (C) yerine keşif ve üç tetik; son alt madde (yasaklar) aynen kalır.]` |
| ADR-102 madde 3 (`:5309`) | `[**ADR-105 madde 4 ile değişti:** kabul ölçütünü ya da kapsamı değiştirmeyen her bulgu not; "tek yol" ölçütü yok.]` |
| ADR-102 madde 5 (`:5323`) | `[**ADR-105 ile kaldırıldı:** iki tur hedefi ve üçüncü tur sorusu; tasarım kapısı tek tur. Son alt madde (TL isteğini aşan öneri) kalır.]` |
| ADR-093 madde 2 (`:4186`) | `[**ADR-105 madde 7 ile değişti:** kayıt yalnızca sona eklenir; karar son tasarım bölümünden okunur.]` |

ADR-103'ün sonuna (ek 1'den sonra):

```markdown
**Ek 2 (2026-12-14, HG; ADR-105 madde 8).** Madde 3 belge testleri listesine `backend/tests/test_agent_hooks.py`
eklendi: test `.claude/settings.json`'u okur, belge PR'ında da koşmalıdır. `ci_parts.py` › `DOCS_TESTS` aynı işte
güncellenir; eşitlik testi değişmez.
```

## E2 — `docs/ANAYASA.md`

**§10 sıra bloğu, `:682–699` →**

```text
1. Görev        (TL)        → kapsam ve kabul ölçütü
2. Plan         (planner)   → tek sayfa (ADR-105): amaç, kabul ölçütleri, etki haritası (§10), riskli alanlar
                              (güvenlik, kiracı, dış API, veri), adım → sahip, en çok 3 karar sorusu; hazır çözüm notu
                              (§6), yama şüphesi varsa "Yama değildir, çünkü …" (§1.1); altyapı ve dış bileşen işinde
                              ön doğrulamanın çıktısı. Uygulama ayrıntısı yok. docs/planlar/ altında.
   ── DUR: planı TL'ye sun, cevabı bekle ──
3. TL onayı     (TL)        → planı onaylar, düzeltir ya da reddeder; onaylanan plan commit edilir (onay kanıtıyla)
4. Tasarım kapısı (denetmen; riskli alanda security, dış API'de public-api-engineer, veto alanında ai-quality aynı
                   turda) → tek tur; o commit'teki planı kendisi okur; karar işin docs/denetim/ kaydına
   ── DUR: karar UYGUN değilse kod yok ──
5. Uygulama     (sahip ajan) → planın ve kayıttaki TESLİM NOTLARI'nın kapsamı; küçük, geri alınabilir adımlar; testler
                              yeşil; adım başı commit, `Denetim:` satırıyla main'e girer, push edilmez; keşif `Keşif:`
                              satırıyla
6. Öz-kontrol   (uygulayan) → bitti tanımı (§13)
7. Teslim kapısı (tek kontrol: reviewer ve denetmen; veto alanındaysa security / ai-quality; dış API'de
                   public-api-engineer; birlikte) → aşama sonunda, push'tan önce; push öncesi yerelde
                              `python3 .github/scripts/tl_approval.py origin/main HEAD` yeşil
8. TL onayı     (TL)        → push (TL isteyince) → CI → birleştirme
```

**`:704–713` (yönetici uygulama kararı istisnası) →**

```text
- **TL'ye ulaşılamıyorsa iş durur;** yetki devri yoktur. Uygulamadaki keşif bu kurala girmez: sahip ajan çözer,
  `Keşif:` satırı yazar, teslimde TL'ye tek tabloyla raporlanır (ADR-105 madde 5).
```

**`:718–722` (karar plan sürümüne bağlıdır) →**

```text
- **Karar plan sürümüne bağlıdır.** Plan sürümü = TL onaylı plan commit'inin SHA'sı; kayda yazılır. Teslim kapısında
  `git diff <SHA> -- <plan>` boş olmalıdır; değilse karar düşmüştür. Plan yalnızca yeni tur tetiğinde değişir: TL'ye
  tek soru → yeni sürüm ve onay commit'i → tek tur tasarım kapısı. Tasarım kapısının bulguları plan dosyasına değil
  kayda `TESLİM NOTLARI` olarak girer; plan ve notlar birlikte işin tanımıdır.
```

**`:727–729`, "Teslim kapısı ŞARTLI UYGUN ise … (yeni kayıt dosyası)." cümlesi →**

```text
  Teslim kapısında kod ya da teste ait bulgu aynı kapıda kapanır: düzeltme commit'leri atılır, bulguyu veren rol
  yalnızca açık bulguları doğrular, karar aynı kayıt bölümüne yazılır; yeni tur açılmaz (ADR-105 madde 6).
```

**`:731–736` (ŞARTLI UYGUN kod izni değildir) →**

```text
- **Tasarım kapısı tek turdur.** Karar `UYGUN` (bulgular `TESLİM NOTLARI` olarak kayda; sahip ajan uygulamada
  karşılar, teslim kapısı her notu doğrular), `YENİDEN` (yalnızca bulgu kabul ölçütünü ya da kapsamı değiştiriyorsa:
  yeni plan sürümü, TL onayı, tek tur) ya da `UYGUN DEĞİL`. Kod yalnızca `UYGUN` kararla yazılır; tasarım kapısında
  `ŞARTLI UYGUN` kararı yoktur (ADR-105 madde 4).
```

**`:739–746` (plan dışına çıkmak) →**

```text
- **Uygulamada çıkan keşif** (yeni sürüm bulgusu, betik hatası, eksik tüketici, iç ad, sıra, kayıt yeri …) planı
  iptal etmez, tur açmaz: sahip ajan çözer, commit iletisine `Keşif: <ne> — <çözüm>` yazar. **Yeni tur tetikleri**
  yalnızca: (1) kabul ölçütü değişir (kullanıcıya görünen davranış, veto alanında eşik / set dahil); (2) kapsam genişler
  (yeni iş, yeni bağımlılık ya da teknoloji §6 / §8, yama §1.1); (3) güvenlik, kiracı sınırı, veri (göç, saklanan ad)
  ya da dış API'ye planda olmayan dokunuş. Tetikte iş durur, TL'ye tek soru gider. Tür belirsizse tetiktir. Hiçbir
  keşif şunlara izin vermez: test silme ya da atlatma, test beklentisini zayıflatma, planlanan testi daraltma, kabul
  ölçütünü gevşetme, kapı atlatma, denetmen kararını yorumlama. "Küçük olduğu için" kapı atlanmaz. Yönetici ve planner,
  TL isteğini aşan öneriyi plana koymaz; öneri önce TL'ye ayrı soru olarak, maliyetiyle gider.
```

**`:763–765`, "bunlar ADR-102 madde 2 (A)'dır. Planda yazılması zorunlu … plan dışıdır (yukarıdaki madde)." →**

```text
  zorunlu olarak arar; testleri adımın hedefli testine girer. Listede olmayan tüketici keşiftir; riskli alana (dış
  API, veri, kiracı) değiyorsa tetiktir. Yalnızca ekleme yapan plan "Etki haritası: yok (yalnızca ekleme)" yazar
  (ADR-101).
```

**`:784–786`, "kayıt da eklendiği commit'ten beri değişmemiş … SHA, `PLAN SÜRÜMÜ` satırındaki ilk SHA'dır." →**

```text
  değişmediğini (`git diff <sha> <commit> -- <plan>` boş) denetler; kayda eklendiği commit'ten beri yalnızca sona
  eklenmiş olmalıdır (önceki bölüm değiştiyse karar düşer). Karar, `PLAN SÜRÜMÜ` satırındaki ilk SHA'sı atıftaki SHA
  olan son tasarım kapısı bölümünden okunur; bölümsüz eski kayıt tek tasarım bölümüdür. Commit'ten önce aynı denetim
  ajan hook'unda `tl_approval.py --pending` ile koşar (ADR-105). Muaf: yalnızca anayasa / ADR / `CLAUDE.md` /
```

**`:793–796` (Kayıt) →**

```text
- **Kayıt:** her işin `docs/denetim/` altında tek kayıt dosyası vardır (adlandırma `docs/denetim/README.md`). Her
  kapı kararı (plan sürümü SHA'sı, karar, bulgular, notlar) ve TL kararı sona numaralı bölüm olarak eklenir; önceki
  bölüm değişmez. Denetmen dosya yazmadığı için kaydı yönetici, denetmen çıktısını **değiştirmeden** yazar ve
  commit'ler. Uygulama commit'i bu kayda atıf verir. Teslim kapısı kapsamın plan, notlar ve `Keşif:` satırlarıyla aynı
  olduğunu denetler.
```

**`:805–807` (Kanıt için deneme) →**

```text
- **Kanıt için deneme ve erken doğrulama:** bir yetenek iddiasını (§6) doğrulamak için depo dışında, oturumun geçici
  dizininde, commit edilmeyen ve depoya kopyalanmayan deneme yapılabilir; sonucu plana kanıt olarak yazılır. Altyapı ve
  dış bileşen işinde kabul ölçütünü sınayan gerçek denetim ya da derleme plan onayından önce bir kez koşulur;
  koşulamıyorsa nedeni ve koşulacağı adım planda yazılır (ADR-105 madde 3).
```

**§12 `:865–867` →**

```text
- **Tasarım kapısı:** her kod değişikliğinin, TL'nin onayladığı planı üzerinde, koddan önce (§10 adım 4); tek tur.
- **Teslim kapısı (tek kontrol):** her aşamanın sonunda, push'tan önce, reviewer ve veto rolleriyle birlikte (§10
  adım 7); açık bulgu aynı kapıda kapanır.
```

**§12 `:882–889` (Çıktı, kendi hatası) →**

```text
**Çıktı:** tasarımda `UYGUN` (varsa `TESLİM NOTLARI`) / `YENİDEN` / `UYGUN DEĞİL`; teslimde `UYGUN` / `ŞARTLI UYGUN`
(açık bulgular; aynı kapıda kapanır) / `UYGUN DEĞİL`. Her bulgu `dosya:satır`, kanıt ve önerilen düzeltmeyle, önem
sırasıyla. Hangi plan sürümünü (SHA) denetlediği yazılır. Karar işin `docs/denetim/` kaydına bölüm olarak girer (§10).

**Denetmenin kendi hatası:** önceki bir kararın yanlış olduğu anlaşılırsa denetmen işin kaydına yeni bölümle kararı
düşürür ve gerekçesini yazar; o karara dayanan iş durur, TL karar verir. Önceki bölüm değiştirilmez.
```

**§13 `:895–899` (Her değişiklik) →**

```text
**Her değişiklik:** TL onaylı plan commit'i ve denetmen UYGUN kaydı var, uygulama commit'i kayda atıf veriyor ve
kapsam plan, `TESLİM NOTLARI` ve `Keşif:` satırlarıyla aynı (§10, ADR-105); mimari testleri, `make lint`, `make test`
yeşil; push sonrası CI yeşil; yeni tablo bir modüle atanmış; yeni kalıp §5'teki ihtiyaç noktasında; etki haritasındaki
(§10) ve uygulamada bulunan her tüketici güncel ya da değişmediği gerekçeli; `TESLİM NOTLARI` karşılanmış; belge ve
sözleşme güncel.
```

## E3 — `docs/denetim/README.md` (tam metin)

```markdown
# Denetmen kararları

ANAYASA §10 ve §12, ADR-105: her işin burada tek kayıt dosyası vardır. Kod bu kayıt olmadan yazılmaz; uygulama
commit'i kayda atıf verir.

- Dosya adı: `<YYYY-MM-DD>-<iş>.md` (işin ilk kaydının tarihi).
- Her karar sona numaralı bölüm olarak eklenir: `## <n>. Tasarım kapısı — <tarih>`, `## <n>. Teslim kapısı — <tarih>`,
  `## <n>. TL kararı — <tarih>`. Önceki bölüm değiştirilmez (CI kayda yalnızca sona eklendiğini denetler).
- Bölüm içeriği: denetmen çıktısı **değiştirilmeden** (PLAN SÜRÜMÜ = TL onaylı plan commit'inin SHA'sı ve plan yolu,
  KARAR, ÖZET, BULGULAR, TESLİM NOTLARI, ÖNERİLER); teslimde reviewer ve veto rollerinin karar satırı aynen ve kapanış
  (açık bulguyu kapatan commit'ler, doğrulayan rol). Kaydı yönetici yazar ve commit'ler; denetmen dosya yazmaz.
- Uygulama commit'i: `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>`. `<plan-sha>` son tasarım bölümünün `PLAN SÜRÜMÜ`
  satırındaki ilk SHA'dır (tam ya da en az 7 hex); o bölümün `KARAR:` satırı UYGUN, SHA commit'in atası, plan o SHA'dan
  beri değişmemiş olmalı (`.github/scripts/tl_approval.py`). Kayıtlarda `Kapı muafı: yazım` geçmez.
- TL onayı plan commit'inin iletisinde durur: `TL onayı: <tarih> — "<TL'nin sözü>"`.
- TL kararı (tek seferlik istisna, vazgeçme, tetik sorusu): işin kaydında `TL kararı` bölümü (söz aynen, kapsam).
  `TL istisnası:` bu kayda atıf verir (ADR-098 ek 5 madde 4).
- TL yama izni (§1.1) ADR + ayrı kayıt: `<tarih>-yama-izni-<konu>.md` (kapsam, gerekçe, kaldırma koşulu ve tarihi);
  işler arası geçerli olduğu için iş kaydına girmez.
- ADR-105'ten önceki dosyalar (`<tarih>-<aşama>-<tasarim|teslim>[-n].md`, `-tl-karar-`, `-yonetici-karar-`) arşivdir:
  geçmiş commit'lerin atıfları için durur, yeni kural doğurmaz. [K1 = (b) ise bu madde: "ADR-105'ten önceki dosyalar
  silindi (commit `<sha>`); `git show <sha>^:<yol>` ile okunur. Atıfla tutulanlar: <liste>."]
```

## E4 — `.claude/skills/team-workflow/SKILL.md`

**`:77–131` (Akış, Yönetici, Uygulamada çıkan değişiklik) →**

```markdown
## Akış (§10'un ekipteki karşılığı, ADR-105)

1. **Görev** — TL: kapsam ve kabul ölçütü.
2. **Plan** — `planner`, tek sayfa: amaç, kabul ölçütleri, etki haritası, riskli alanlar, adım → sahip, en çok 3 TL
   sorusu; altyapı / dış bileşen işinde ön doğrulama çıktısı. Uygulama ayrıntısı yok. **Dur:** TL'ye sunulur.
3. **TL onayı** — onaylanan plan `TL onayı:` satırıyla commit edilir.
4. **Tasarım kapısı (tek tur)** — `auditor` o commit'teki planı kendisi okur; riskli alanda `security`, dış API'de
   `public-api-engineer`, veto alanında `ai-quality` aynı turda bakar. Kaydı yönetici aynen yazar. `UYGUN` → kod
   (`TESLİM NOTLARI` görev özetine girer); `YENİDEN` → yeni plan sürümü, TL onayı, tek tur; `UYGUN DEĞİL` → dur.
5. **Uygulama** — sahip ajan planın ve notların kapsamını yazar. Yazmadan önce etki haritasını güncel HEAD'de yeniden
   ölçer, davranış değişikliğinin çağıran, test, eval ve belge tüketicilerini `git grep` ile arar. Adım başı commit,
   `Denetim:` satırıyla; push yok. Keşif `Keşif:` satırıyla (aşağıda).
6. **Öz-kontrol** — §13 bitti tanımı ve kapı komutları (`backend-gates` / `frontend-gates`), çıkış koduyla.
7. **Teslim kapısı (tek kontrol)** — aşama sonunda, push'tan önce `reviewer`, `auditor` ve gerekiyorsa `security` /
   `ai-quality` / `public-api-engineer` birlikte. Kod ya da test bulgusu aynı kapıda kapanır: düzeltme commit'i, bulguyu
   veren rol yalnızca açık bulguları doğrular, karar aynı kayıt bölümüne.
8. **Push** — TL isteyince → CI → birleştirme.

**Yönetici (ana oturum):** işi sahiplik matrisine göre böler, görev özeti yazar, çakışmayı önler (aynı dosya aynı anda
iki ajana verilmez), kayıt bölümlerini yazıp commit'ler, raporları TL'ye aktarır. Planı `planner`, kodu sahip ajan
yazar; `test-engineer` gerektiğinde çağrılır. **Dur ve rapor et:** yeni tur tetiği, hazır çözüm bulunamaması (yama
değil, TL'ye seçenek; §1.1), denetmen UYGUN DEĞİL. "Başla", "devam et" kapı atlatmaz. TL isteğini aşan öneri plana
konmaz; önce TL'ye ayrı soru olarak, maliyetiyle gider.

**Keşif ve tetik (ADR-105 madde 5).** Kod sırasında çıkan her şey keşiftir: planı iptal etmez, tur açmaz. Sahip ajan
çözer, commit iletisine `Keşif: <ne> — <çözüm>` yazar. Başka sahibin dosyası gerekiyorsa yönetici o sahibe adım verir
(yine keşif). Yeni tur yalnızca üç tetikte: kabul ölçütü değişir (kullanıcıya görünen davranış, veto alanında eşik /
set dahil); kapsam genişler (yeni iş, bağımlılık ya da teknoloji, yama); güvenlik, kiracı sınırı, veri ya da dış
API'ye planda olmayan dokunuş. Tetikte ajan durur, yönetici TL'ye tek soru sorar. Tür belirsizse tetiktir. Test silme
ya da atlatma, beklentiyi zayıflatma, planlanan testi daraltma, kabul ölçütünü gevşetme, kapı atlatma ve denetmen
kararını yorumlama hiçbir durumda yapılmaz. İş sonunda TL'ye tek özet: yapılan, keşif tablosu, açık riskler, ölçüm.
```

**`:163`, "(emsal `docs/denetim/2026-11-23-izin-dz4-dz5-paralel.md`)" → "(iş kaydında `TL kararı` bölümü)".**

**`:186–195` →**

```markdown
- `backend/`, `frontend/`, `infra/`, `catalog/`, `evals/`, `.github/` ya da alan belgesine dokunan commit'te ayrıca
  `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>`. Betik son tasarım bölümünün `KARAR:` satırında yalnızca UYGUN'u
  kabul eder; SHA o bölümün `PLAN SÜRÜMÜ` satırındaki ilk SHA olmalı, commit'in atası olmalı; plan o SHA'dan beri
  değişmemiş, kayda yalnızca sona eklenmiş olmalı.
- **Tek seferlik TL istisnası (ADR-098 ek 5 madde 4):** kapalı listede olmayan başka sahipli dosyaya TL'nin yazılı
  kararıyla dokunan commit'te `TL istisnası: <YYYY-AA-GG> — "<TL'nin sözü>" — <yol> (sahip: <rol>, danışıldı; kayıt
  docs/denetim/<kayıt>.md)`. `Bağlı dosya:` yalnızca kapalı liste içindir.
- **Keşif (ADR-105 madde 5):** `Keşif: <ne> — <çözüm>` (betik denetlemez; teslim kapısı denetler).
```

**`:200–201` sonuna eklenir:** ` Ajan hook'u (`.claude/settings.json`) her `git commit -F` öncesinde
`tl_approval.py --pending`'i kendisi koşar; hook CI'ın yerini tutmaz.`

## E5 — `.claude/agents/auditor.md`

- `:3` içinde `UYGUN / ŞARTLI UYGUN / UYGUN DEĞİL` → `UYGUN / YENİDEN / UYGUN DEĞİL (tasarım), UYGUN / ŞARTLI UYGUN / UYGUN DEĞİL (teslim; açık bulgu aynı kapıda kapanır)`.
- `:50` sonuna: ` Tek tursun: kabul ölçütünü ya da kapsamı değiştirmeyen her bulgu `TESLİM NOTLARI`'dır; kaydın biçimi
  ve yeri, plan metninin üslubu bulgu değildir.`
- `:91–93` →

```text
Girdi: aşamanın planı, işin `docs/denetim/` kaydı ve değişiklik (`git diff` / dal). Reviewer ve veto rolleri aynı anda
bakar. Kayıt yoksa, son tasarım bölümü UYGUN değilse ya da `git diff <plan SHA> -- <plan>` boş değilse teslim kapısı
**UYGUN DEĞİL**dir (kapısız kod, §10). Açık bulgu varsa `ŞARTLI UYGUN` yazarsın; düzeltmeden sonra yalnızca açık
bulguları doğrular, aynı bölüme kapanışı yazarsın. Ölç:
```

- `:99–100` → `1. Planlanan yapıldı mı, fazlası / eksiği var mı? Kapsam plan sürümü, `TESLİM NOTLARI` ve `Keşif:`
  satırlarıyla aynı mı; keşiflerden biri yeni tur tetiği mi (§10, ADR-105 madde 5)?`
- `:128–130`, "uygulama kararı (ADR-102 madde 2 A) … TL kararı kaydı var mı;" → "`Keşif:` satırlı değişiklik tetik
  dışında mı;"
- `:139`, "uygulama kararı / `Tüketici:` satırında mı" → "`Keşif:` satırında mı".
- `:159–172` →

~~~text
- **UYGUN** — ihlal yok; ya da bulgular kabul ölçütünü ve kapsamı değiştirmiyor ve `TESLİM NOTLARI` olarak yazılır
  (teslimde tek tek doğrularsın).
- **YENİDEN** (yalnızca tasarım kapısı) — bulgu kabul ölçütünü ya da kapsamı değiştiriyor; yeni plan sürümü, TL onayı,
  tek tur. Kod izni değildir.
- **ŞARTLI UYGUN** (yalnızca teslim kapısı) — açık kod / test bulgusu; aynı kapıda kapanır, push ancak kapanış UYGUN'la.
- **UYGUN DEĞİL** — anayasa ihlali, amaç sapması ya da geri dönüşü pahalı borç. İş durur; TL karar verir.

Kayıt bölümünün ilk iki satırı (`tl_approval.py` bunları okur):

```text
PLAN SÜRÜMÜ: `<tam SHA>` — `docs/planlar/<ad>.md` (sürüm n)
KARAR: UYGUN
```
~~~

  (Eski `markdown` çiti ve `docs/denetim/2026-11-23-as-v5-tasarim.md` atfı kalkar; yeni örnek `text` çitindedir, çapa
  istemez.)
- `:189` → `KARAR: <UYGUN | YENİDEN | UYGUN DEĞİL> (tasarım) / <UYGUN | ŞARTLI UYGUN | UYGUN DEĞİL> (teslim)`;
  `:193` → `Kapanış (yalnızca teslimde): <açık bulgu → kapatan commit, doğrulandı / doğrulanmadı>`.

## E6 — `.claude/agents/planner.md`

- `:53–80` (iskelet ve Durum örneği) →

```text
# <KOD> — <tek satır amaç>
**Durum: sürüm n (tarih), <TL onayı / tasarım kararı tek satır>.**
## Sayfa 1 — TL için    en çok 15 satır: TL isteği (aynen) · amaç · kabul ölçütleri · riskli alanlar (güvenlik /
                        kiracı / dış API / veri / yok) · kapsam dışı · en çok 3 soru (öneri + alternatif) · adım →
                        sahip · risk; teknik terim yok
## Teknik ek            Bugün (ölçüldü; altyapı / dış bileşen işinde ön doğrulama çıktısı) · hazır çözüm notu (§6) ·
                        etki haritası (§10, eşik ADR-102 madde 4; yalnızca eklemede "yok (yalnızca ekleme)") · adımlar
                        (sahip, dosya / dizin, test seviyesi §9) · doğrulama · izleme (TL isteği → madde)
## Ekler                yalnızca iş anayasa / ADR / `.claude` / kullanıcı metni değiştiriyorsa: `<KOD>-ekler.md`
                        harfiyen metin
Uygulama ayrıntısı (iç ad, dosya içi yapı, kod ya da test metni) planda yazılmaz.
Yeni sürüm yalnızca tasarım kapısı YENİDEN dediğinde ya da TL tetiği kabul ettiğinde açılır.
```

- `:93–94` sonundaki "veto alanındaysa `security` / `ai-quality` adımda yazılır." → "veto alanı ve dış API sayfa 1'de
  riskli alan olarak işaretlenir (tasarım ve teslimde bakarlar)."
- `:100–101`, "Ders: `docs/denetim/2026-11-28-sa2-tasarim.md` bulgu 3." silinir.
- `:126` "; denetmen şartları sürüm başına ayrı tabloda" silinir; `:135–136` silinir.

## E7 — Öteki `.claude` dosyaları ve `CLAUDE.md`

- `.claude/skills/review-format/SKILL.md:98`: "`Tüketici:` / `Yönetici kararı:` satırında (ADR-102 madde 2 A)" →
  "`Keşif:` satırında (ADR-105 madde 5)".
- `.claude/agents/frontend-engineer.md:27`: "ŞARTLI UYGUN kod izni değildir" → "tasarım kapısı tek tur, kod yalnızca
  UYGUN'la".
- `CLAUDE.md:31–33` →

```text
- **Kapısız kod yok (§10, ADR-105).** Her işte, bir satır dahil, tek akış: **tek sayfa plan → TL onayı → tasarım
  kapısı (tek tur) → kod → tek kontrol (sonda) → TL onayıyla push**. Keşif tur açmaz; yeni tur yalnızca kabul ölçütü,
  kapsam ya da güvenlik / kiracı / veri / dış API'ye yeni dokunuşta. "Başla" kapı atlatmaz. Kararlar `docs/denetim/`'de.
```

## E8 — `.claude/settings.json` (yeni; adım 2 raporundaki biçim düzeltmesiyle)

```json
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "Bash", "hooks": [{ "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.github/scripts/agent_hooks.py\" pre-bash", "timeout": 30 }] },
      { "matcher": "Read|Grep|Glob|Edit|Write", "hooks": [{ "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.github/scripts/agent_hooks.py\" pre-file", "timeout": 5 }] }
    ],
    "PostToolUse": [
      { "matcher": "Edit|Write|MultiEdit", "hooks": [{ "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.github/scripts/agent_hooks.py\" post-edit", "timeout": 60 }] }
    ],
    "SubagentStop": [
      { "hooks": [{ "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.github/scripts/agent_hooks.py\" subagent-stop", "timeout": 30 }] }
    ]
  }
}
```
