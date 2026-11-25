# SON — Anayasa taslağı (A1, A2)

**Durum: taslak sürüm 3 (2026-11-25), planner. Sürüm 2 anayasa incelemesi 2. tur ŞARTLI UYGUN (`docs/denetim/2026-11-25-son-anayasa-incelemesi-2.md`); tek şart (§ 10g `public-api-engineer.md:3`) işlendi (§ "Sürüm 2 → 3"). Kaynak plan `docs/planlar/SON.md` sürüm 4. Sürüm 1 @ 46ac1301 anayasa incelemesi ŞARTLI UYGUN
(`docs/denetim/2026-11-25-son-anayasa-incelemesi.md`, 8 bulgu); şartlar ve öneriler işlendi (§ "Sürüm 1 → 2").** Kaynak
plan: `docs/planlar/SON.md` sürüm 4. TL kararları (2026-11-25, aynen): K1 "Tek paket geçiş (Önerilen)"; K2 "Sıfırla
(Önerilen)"; K3–K5 "Hepsi kabul (Önerilen)"; K6 "sunumda güncelleme yapmadım."; K7 "Özetleri de yenile (Önerilen)"; K8
"T1'i plandan çıkar (Önerilen)"; K9 "ADR'de dış sınır istisnası (Önerilen)". Yönetici kapanış yetkisi ve hat sonu
reviewer için TL'nin sözü `docs/denetim/2026-11-25-tl-karar-son-kapanis.md` kaydındadır (yönetici yazar, A1'den önce).

- **Yürürlük:** A1, TL onaylı tek commit'le (ANAYASA §10 › Anayasa ve rol dosyası değişikliğinin yürürlüğü). Anayasa
  incelemesi SON tasarım kapısıyla aynı turda. A2, SON hatları bittikten sonra, teslim kapısından önce ayrı TL onaylı
  commit; metni bu taslakta A1'le birlikte onaylanır, harfiyen uygulanır (yalnızca `<ölçülen>` yerleri doldurulur).
- **A1 commit'lenmeden** yönetici kapanış kararı, hat sonu toplu reviewer, `TL istisnası:` satırı ve db-roles kapalı
  liste kalemi kullanılamaz.
- **A1 dışında uygulanan onaylı metinler (yolun ya da başlığın doğduğu commit'te; BK K17 emsali):** § 10e / § 10f'nin
  `lib/roles.ts` cümleleri F0'da; § 10g (docs/03 bölüm adı) X1'de. İletide `Anayasa metni: docs/planlar/SON-anayasa.md § <n>`.
- Biçim: her madde için hedef dosya, eski metin (aynen) ve yeni metin. ADR biçimi: karar, gerekçe, reddedilenler, geri
  dönüş koşulu (§10).

---

## A1

### 1. ADR-098 ek 5 (`docs/adr/README.md`, ADR-098 ek 4'ün ardına ekle)

```markdown
**ADR-098 ek 5 (2026-11-25, SON A1 — `docs/planlar/SON.md` sürüm 4 @ <plan-sha>, denetmen: <tasarım kaydı>; taslak
`docs/planlar/SON-anayasa.md` sürüm 3 @ <plan-sha>, anayasa incelemesi: <kayıt>).** TL kararı (2026-11-25; sözü
`docs/denetim/2026-11-25-tl-karar-son-kapanis.md`): yönetici kapanış kararı ve hat sonu reviewer; BK teslim kaydı
(`docs/denetim/2026-11-25-bk-teslim.md`) bulgu 2. **Karar:**
1. **Yönetici kapanış kararı (§10'a sınırlı istisna).** TL bir plan için yetkiyi kendi sözüyle bir `docs/denetim/`
   kaydına (`<tarih>-tl-karar-<plan>-<konu>.md`) yazdırırsa yönetici o planın kapsamı içinde **davranışı değiştirmeyen
   kapanış kararlarını** verir. Tanım: planın açıkça adını vermediği iç ad (yardımcı, sınıf, test kurumu kısa adı) ya da
   planın sırasını belirlemediği hat içi sıra; planın kendisinin listelediği eşdeğer seçenekler arasında seçim.
   Sınırlar:
   - (a) plan dışına çıkmayı yetkilendirmez; §10 "Uygulamada plan dışına çıkmak gerekirse durulur" aynen geçerlidir;
   - (b) kapı atlatmaz; denetmen kararını yorumlamaz ya da değiştirmez; ŞARTLI UYGUN / UYGUN DEĞİL'de TL karar verir;
   - (c) şunlar yetkiye **girmez**: dış yüzey (HTTP uç, şema, hata kodu, dış değer), kullanıcıya görünen davranış, veri
     (göç, saklanan değer), bağımlılık ve teknoloji (§6, §8), §6 hazır çözüm seçimi ve "kendi kodumuz" kararı (§1.1
     madde 1), kabul ölçütü ve test planı (§9; daraltma da), sahiplik ve sahiplik istisnaları (dosyayı başka ajana
     vermek, `Bağlı dosya:`, `TL istisnası:`), yama izni, kural kapsamı değişikliği, güvenlik / kiracı sınırı, veto alanı
     (`security`, `ai-quality`), dış sözleşme onayı (`public-api-engineer`), anayasa ya da `.claude` metninde geçen ad
     ve yol, planın sabitlediği ad ve yol;
   - (d) her karar verildiği gün `docs/denetim/<YYYY-AA-GG>-yonetici-karar-<plan>-<konu>.md` kaydına yazılır (konu,
     seçenekler, karar, gerekçe, (c) listesinin hiçbirine girmediğinin gerekçesi) ve TL'ye raporlanır; kararı uygulayan
     her commit iletisinde `Yönetici kararı: docs/denetim/<kayıt>.md` satırı bulunur; TL kararı geri alabilir (yeni
     commit'le); teslim kapısı kayıtları ve ileti atıflarını tek tek denetler;
   - (e) yetki TL'nin kayıtta adını verdiği planla sınırlıdır; başka plana taşınmaz.
2. **Hat sonu toplu reviewer.** Hat: aynı aşamada aynı sahibin sırayla yürüttüğü adımlar. `reviewer` her adım
   commit'ini ayrı değil, hattın son commit'inden sonra hattın commit'lerini birlikte inceler. **Sahipler arası zincir:**
   bir commit başka sahibin adımının girdisiyse (plan sırasında o adım bu commit'ten sonra başlıyorsa) hat o noktada
   kapanır; reviewer o noktaya kadarki commit'leri bağımlı adım başlamadan inceler, bulgu aynı sahibin düzeltme
   commit'iyle kapanır, bağımlı adım ondan sonra başlar. Plan zincir noktalarını adım adım yazar. Veto alanı
   (`security` / `ai-quality`) ve dış yüzey onayı (`public-api-engineer`) commit başına kalır. Teslim kapısı bütün
   hatların ve zincir noktalarının inceleme sonucuna bakar.
3. **Kaynağa bağlı dosyalar kapalı listesine kalem:** `infra/openbao/db-roles.toml`'da `python -m scripts.db_roles toml`'un
   koddan türettiği satırlar — **yalnızca komutun çıktısı**, elle düzenleme yok
   (`tests/test_openbao_config.py::test_db_roles_file_matches_code`). Kaynağı (süreç giriş noktası, import grafiği,
   `scripts/db_roles.py`) değiştiren sahibin commit'ine girer; sahibi devops danışılandır; ileti satırı
   `Bağlı dosya: infra/openbao/db-roles.toml (sahip: devops, danışıldı)`. **Bir sürece modül rolü ekleyen (yetkiyi
   genişleten) satırda** `security` danışılır ve iletide ayrıca `Güvenlik danışması: <rol> (<süreç> += <modül>)`
   yazılır; daraltan satır için security danışması plana bağlıdır.
4. **`TL istisnası:` ileti satırı.** Kapalı listede olmayan başka sahipli bir dosyaya TL'nin tek seferlik yazılı
   kararıyla dokunulan commit'te `Bağlı dosya:` yerine
   `TL istisnası: <YYYY-AA-GG> — "<TL'nin sözü>" — <yol> (sahip: <rol>, danışıldı; kayıt docs/denetim/<kayıt>.md)`
   yazılır; karar önce `docs/denetim/<tarih>-tl-karar-<plan>-<konu>.md` kaydına yazılır. `Bağlı dosya:` etiketi yalnızca
   kapalı listedeki yollar içindir. Emsal oluşturmaz; aynı tür istisna ikinci kez gerekirse kapalı listeye ADR ekiyle
   girer. ANAYASA §11 madde 1 ve `auditor.md` teslim kapısı madde 10 bu satırı ikinci sahiplik istisnası olarak sayar.
5. **`.claude` yolları (BK K19 kalıcı).** Kodu taşıyan, bölen ya da yeniden adlandıran her commit
   `.claude/agents/*.md` ve `.claude/skills/*/SKILL.md` içindeki ilgili yol, `dosya::Sembol` çapası ve örnek çiti
   atfını aynı commit'te günceller; yalnızca yol değişir, metin değişmez; ileti satırı
   `Anayasa metni: ADR-098 ek 5 madde 5 <dosya>:<satır> <eski yol> → <yeni yol>`. Metin değişikliği ayrı anayasa
   değişikliğidir. (`docs/planlar/BK-anayasa-A1-ek1.md` § 0'daki "BK'de" sınırı kalkar.) ANAYASA §10 › Kapsam bu
   maddeye atıf verir.
Gerekçe: (1) TL'nin süre kararı; kapanış işlerinde TL'ye gelen soruların bir kısmı davranışı değiştirmeyen uygulama
seçimleriydi. Sınırlar §10'un korumak istediğini (kapı, plan, TL'nin dış yüzey, veri, hazır çözüm ve kabul kararı)
yerinde bırakır; kayıt ve ileti atfı teslim kapısının kararları kendisi bulmasını sağlar. (2) Commit başı inceleme aynı
hatta aynı dosyayı tekrar okutuyor; zincir noktasında erken inceleme, bulgunun başka sahibin işine taşınmasını önler.
(3) BK'de iki commit db-roles satırını kapalı liste dışında "Bağlı dosya" diye yazdı (86d1a5f2, 76891fa7); dosya
üretilen tiplerle aynı türdendir; rol genişlemesi güvenlik sınırıdır (§7.2), bu yüzden security danışması. (4) Tek
seferlik kararlar yanlış etikete sığdırıldı.
Reddedilenler: yönetici kararını sınırsız bırakmak (§10'un ilkesini boşaltır); her kapanış kararını TL'ye sormaya devam
(TL kararıyla çelişir); sahipler arası zincirde de yalnızca hat sonu inceleme (bulgu bağımlı işe taşınır); db-roles için
her planda ayrı TL istisnası (emsal birikir); `TL istisnası:` yerine "Bağlı dosya" etiketini genişletmek (kapalı liste
açık uçlu olur).
Geri dönüş: teslim kapısında yönetici kararının madde 1 sınırlarını aştığı ya da kayıt / ileti atfı olmadan uygulandığı
bir bulgu çıkarsa madde 1 askıya alınır ve TL karar verir; reviewer bulgusunun başka sahibin commit'ine taşındığı bir
teslim olursa madde 2 commit başına döner; `db-roles.toml` commit dışı (kurulumda türetilen) olursa madde 3 düşer.
```

### 2. ANAYASA §10 ve §11

**2a. §10 (`docs/ANAYASA.md:669`).** Eski:
```markdown
- **TL'ye ulaşılamıyorsa iş durur;** yetki devri yoktur.
```
Yeni:
```markdown
- **TL'ye ulaşılamıyorsa iş durur;** yetki devri yoktur. Tek istisna: TL'nin bir plan için kendi sözüyle
  `docs/denetim/` kaydına yazdırdığı yetkiyle, o planın kapsamındaki davranışı değiştirmeyen kapanış kararları
  yöneticidedir; sınırları, kayıt, `Yönetici kararı:` ileti satırı ve geri alma ADR-098 ek 5 madde 1'de. Plan dışına
  çıkma, kapı, denetmen kararı, dış yüzey, veri, bağımlılık, hazır çözüm seçimi, kabul ölçütü ve test planı, sahiplik ve
  anayasa bu istisnaya girmez.
```

**2b. §11 madde 1 (`docs/ANAYASA.md:763–764`).** Eski:
```markdown
- Bir ajan kendi modülü dışında değişiklik gerektiğini görürse yapmaz, sahibine ve TL'ye söyler. İstisna yalnızca
  kaynağa bağlı dosyaların kapalı listesidir (ADR-098 ek 1, ek 3, `team-workflow` › Kaynağa bağlı dosyalar).
```
Yeni:
```markdown
- Bir ajan kendi modülü dışında değişiklik gerektiğini görürse yapmaz, sahibine ve TL'ye söyler. İstisna yalnızca
  kaynağa bağlı dosyaların kapalı listesi (ADR-098 ek 1, ek 3, ek 4, ek 5; `team-workflow` › Kaynağa bağlı dosyalar) ve
  TL'nin tek seferlik yazılı kararıyla, kayıtlı ve iletide `TL istisnası:` satırlı değişikliktir (ADR-098 ek 5 madde 4).
```

**2c. §10 › Kapsam (`docs/ANAYASA.md:725–727`).** Eski parça:
```markdown
`.claude/` altındaki her şey (`agents/`, `skills/`, `README.md`) ve
  kök `CLAUDE.md` anayasa değişikliği gibi işlem görür (TL onayı + denetmen incelemesi).
```
Yeni parça:
```markdown
`.claude/` altındaki her şey (`agents/`, `skills/`, `README.md`) ve
  kök `CLAUDE.md` anayasa değişikliği gibi işlem görür (TL onayı + denetmen incelemesi); tek istisna, kodu taşıyan /
  bölen commit'te yalnızca yol ve çapa güncellemesidir (ADR-098 ek 5 madde 5).
```

### 3. ADR-099 (`docs/adr/README.md`, ADR-098'in eklerinin ardına yeni ADR)

```markdown
## ADR-099 — Dış HTTP API değişiklik kuralı: duyuru, istekte bir sürüm eşanlamlı, yanıtta hemen (SON, 2026-11-25)

Bağlam: §17 satır 12 dış HTTP API'de hata kodu, durum ve değer değişikliğinin duyurusunu ve sürümlenmesini açık
bırakmıştı; ADR-095 madde 5 geçici olarak docs/03 `### Hata kodu değişiklikleri` bölümünü sürüm notu saydı. DZ6 (SON
hattı) dış değerleri değiştiriyor: ses kimliği, duygu, kontrol sonucu, tını, ses etiketi. TL kararları (2026-11-25): K1
"Tek paket geçiş (Önerilen)", K7 "Özetleri de yenile (Önerilen)".
Karar:
1. **Kapsam ("dış"):** API anahtarıyla ya da gömme belirteciyle çağrılan bütün uçlar — genel ses / RAG API'si, `/v1/*`
   (sohbet, koşular, görev tetiği), Agent Protocol, gömülü sohbet (`/embed/v1`, `apps/portal_api/api/views/embed.py`) —
   ve onların hata gövdesi. Portal ve ops-api iç yüzeydir (ön yüz aynı sürümle dağıtılır).
2. **Duyuru:** dış hata kodu, HTTP durumu, değer kümesi ya da alan adı değişikliği docs/03 `### Dış sözleşme
   değişiklikleri` tablosuna satırla yazılır (tarih, eski, yeni, uçlar, geçiş biçimi). Bölüm bugünkü `### Hata kodu
   değişiklikleri` bölümünün yeni adıdır; eski satırlar korunur. Yazan `public-api-engineer`, değişikliğin planında adım
   olarak.
3. **Yanıt tarafı:** yeni değer hemen döner; eski değer için eşanlamlı dönüş tutulmaz (ADR-095 ilkesi).
4. **İstek tarafı:** kaldırılan ya da yeniden adlandırılan istek değeri **bir sürüm** eşanlamlı kabul edilir (tek
   eşleme, sahip modülün domain'inde). Bu geçiş kodudur: ANAYASA §15'e madde olarak, kaldırma koşuluyla ("sunucu bu
   sürümle güncellendikten sonraki ilk plan") kod yazılmadan önce girer. §15'te yazılı olmayan eşanlamlı yamadır (§1.1).
5. **Saklanan veri:** değer değişikliği veriyi göçle yeniden yazar (bakım penceresi, ADR-096; genişlet + dönüştür →
   daralt). Okumada kalıcı eski → yeni eşleme yoktur. **Değişmez kayıt** (ör. `assistant_versions`) yalnızca değerin adı
   değişiyorsa ve **her planda ayrı TL kararıyla** göç içinde tetikleyici kapatılarak yeniden yazılabilir (emsal göç
   0081). O kayda bağlı **bütün** saklı özetler (kaydın kendi parmak izi sütunu, değerlendirme özeti ve taslak kopyası,
   bekleyen dört göz isteklerinin özeti ve donmuş yükü) aynı göçte, yalnızca saklı değer eski veriden hesaplanana tam
   eşitse yeniden hesaplanır; plan bu özetleri plan zamanında ölçüp listeler. **`audit_log` ve öteki iş kanıtı kayıtları
   (denetim kaydı, biten koşunun girdisi / çıktısı) yeniden yazılmaz.**
6. **Biçim değişikliği** (gövde yapısı, zorunlu alan ekleme, uç kaldırma) yol sürümü (`/v2`) ister ve ayrı ADR'dir;
   değer ve ad değişikliği yol sürümü istemez.
7. **Model çıktısı:** modele istenen JSON değerleri İngilizce, talimat metni Türkçe (§4.2.1); değer değişikliği
   `ai-quality` danışmasıyla, kalite ölçümü sunucuda güçlü modelle.
8. **Anayasadaki yeri:** kural §13 › Uç nokta'da; §17 satır 12 kapandı; ADR-095 madde 5 bu ADR ile değişti.
Gerekçe: dış istemcinin kodu bizim dağıtımımızla aynı anda değişmez; istekte bir sürüm tolerans istemciye geçiş süresi
verir, yanıtı hemen değiştirmek iki değer kümesinin birlikte yaşamasını önler. Okumada kalıcı eşleme süresiz geçiş kodu
olurdu. Bağlı özetleri yeniden hesaplamamak kullanıcıya görünen davranışı değiştirirdi ("yayınlanmamış değişiklik",
bayat dört göz isteği; SON tasarım kaydı bulgu 1).
Reddedilenler: istek ve yanıtta eşanlamsız kırıcı değişiklik (istemci aynı gün güncellemek zorunda); okumada süresiz
eşleme; değişmez kayda genel yeniden yazma izni (TL kararı olmadan); her değer değişikliğinde `/v2` (yük orantısız);
sürüm başlığı (`Api-Version`) (bugün tek sürüm yaşıyor, istemci sayısı küçük).
Geri dönüş: dış istemci sözleşmesi (SLA) birden fazla sürümün eşzamanlı yaşamasını isterse sürüm başlığı ya da yol
sürümü için yeni ADR; eşanlamlı sürenin "bir sürüm" yetmediği bir müşteri kaydı olursa madde 4 süresi ADR ekiyle uzar.
```

### 3a. ADR-095 notları (`docs/adr/README.md`, ADR-095 içinde)

- Madde 5'in sonuna ekle: `[**ADR-099 ile değişti (2026-11-25, SON):** duyuru, istek / yanıt geçişi ve değer
  değişiklikleri ADR-099'da; bölüm adı `### Dış sözleşme değişiklikleri`; geçici uygulama kalktı.]`
- Madde 4'ün sonuna ekle: `[Bölüm adı ADR-099 ile `### Dış sözleşme değişiklikleri` oldu.]`
- "Sonuçlar" paragrafının son cümlesinin ("Dış API sürümleme kararı verilince … geçici uygulama kalkar.") sonuna ekle:
  `[Karar verildi: ADR-099; kural ANAYASA §13 › Uç nokta'da.]`

### 4. ANAYASA §13 › Uç nokta ve §17 satır 12

**4a. §13 › Uç nokta (`docs/ANAYASA.md:819–821`).** Eski:
```markdown
**Uç nokta:** sözleşme `docs/03`'te; kiracı süzgeci + yetki; dört test (mutlu yol, yetkisiz, geçersiz girdi, çapraz
kiracı); hata kodu docs/03 hata tablosunda satır (`tests/test_error_codes.py`) ve ön yüzde Türkçe karşılığı; uzun işse kuyrukta; kısıt uygulanıyor; dış sistemde kaynak yaratıyor ya da tekrarı
zararlıysa idempotent (§5).
```
Yeni:
```markdown
**Uç nokta:** sözleşme `docs/03`'te; kiracı süzgeci + yetki; dört test (mutlu yol, yetkisiz, geçersiz girdi, çapraz
kiracı); hata kodu docs/03 hata tablosunda satır (`tests/test_error_codes.py`) ve ön yüzde Türkçe karşılığı; uzun işse kuyrukta; kısıt uygulanıyor; dış sistemde kaynak yaratıyor ya da tekrarı
zararlıysa idempotent (§5). **Dış uçta** (API anahtarı ya da gömme belirteciyle çağrılan) hata kodu, durum, değer ya da
alan adı değişikliği docs/03 `### Dış sözleşme değişiklikleri` tablosunda satır ister; yanıtta yeni değer hemen döner,
istekte eski değer bir sürüm eşanlamlı kabul edilir (§15'e kaldırma koşuluyla), gövde biçimi değişikliği `/v2` ve ayrı
ADR ister; onay `public-api-engineer` (ADR-099).
```

**4b. §17 satır 12 (`docs/ANAYASA.md:1106`).** Eski (aynen):
```markdown
| 12 | Dış HTTP API'de (genel ses / RAG API'si, `/v1/runs`, API anahtarlı istemciler) hata kodu ya da durum değişikliğinin duyurusu ve sürümlenmesi tanımlı değil (B8 yalnızca modül sözleşmelerini düzenler). Geçici uygulama (ADR-095): docs/03 `### Hata kodu değişiklikleri` bölümü sürüm notu sayılır (bölüm DZ4 adım 2 ile açılır); eski kod için eşanlamlı dönüş tutulmaz. Sahibi `public-api-engineer` (AS, ADR-098); boşluğun kapatılması DZ6 | DZ4 adım 2; dış HTTP API'yi değiştiren sonraki aşamalar |
```
Yeni:
```markdown
| 12 | Kapandı (SON A1): §13 › Uç nokta, ADR-099 (dış sözleşme değişikliği: duyuru tablosu, yanıtta hemen, istekte bir sürüm eşanlamlı, biçimde `/v2`) | — |
```

### 5. ANAYASA §15 madde 35 (`docs/ANAYASA.md`, madde 34'ün ardına ekle)

```markdown
35. **DZ6 dış ses kimliği eşanlamlısı** (SON, ADR-099 madde 4; geçiş kodu): `/v1/audio/speech` ve ses kimliği alan
    öteki dış isteklerde `voice="varsayilan"` `default` olarak kabul edilir; eşleme yalnızca `modules/voice/domain`'de,
    tek sözlükte. Yanıtlar, saklanan veri ve iç kod yalnızca `default`'u kullanır. Yeni kullanım yasak. **Kaldırma
    koşulu:** sunucu SON'lu sürümle güncellendikten sonraki ilk plan eşlemeyi ve testini siler (`docs/planlar/SON.md`
    › İleride).
```

### 6. ADR-094 ek 10 (`docs/adr/README.md`, ADR-094 ek 9'un ardına ekle)

```markdown
**ADR-094 ek 10 (2026-11-25, SON A1 — `docs/planlar/SON.md` sürüm 4 @ <plan-sha>).** TL kararları (2026-11-25): K2
"Sıfırla (Önerilen)", K9 "ADR'de dış sınır istisnası (Önerilen)". **Karar:**
1. **Güvensiz tip dönüşümü tabanı sıfırlanır ve dosya silinir.** `frontend/eslint-suppressions.json`'daki girdiler (107)
   kodla düzeltilir: react-hook-form `useWatch({ control, compute })`, zod şeması, tip yüklemli değer kümesi denetimi
   (`lib/lookup.ts` / `lib/sso.ts` deseni), daraltma. Dosya SON F4e'de silinir ve yeniden yazılmaz; ek 9 madde 2'nin
   "yalnızca küçülür" cümlesi "dosya yok; yeniden yazılmaz (`--suppress-rule` / `--suppress-all` yasak)" olur.
2. **`src/components/ui/**` kural dışı:** `no-unsafe-type-assertion` bu yolda kapalıdır (shadcn üretimi, elle
   düzenlenmez; ön yüz kural testleri de bu yolu dışarıda tutar: `architecture.test.ts:139–146`,
   `test/rules/layers.ts:84`). Yapılandırma `calculateConfigForFile` ile ölçülür: `components/ui` dosyasında kapalı,
   öteki ürün dosyasında `error`.
3. **Dış sınır izin listesi (kuralın parçası, taban değil; §4.2 › Kod standardı):** genel sınırda kaçınılmaz tip
   dönüşümü satır içi
   `// eslint-disable-next-line @typescript-eslint/no-unsafe-type-assertion -- izin (ADR-094 ek 10): <gerekçe>`.
   **Tavan 8**, izinli dosyalar: `src/lib/api-client.ts`, `src/lib/enum-map.ts`, `src/lib/i18n.ts`,
   `src/lib/voice-call/transport.ts`. Liste ve tavan yalnızca küçülür; SON F4b'de ölçülen kesin liste bu ekin
   kapanış notuna yazılır (A2). `src/code-standard.test.ts` sayar: gerekçesiz, etiketsiz, izinli dosya dışında ya da
   tavanı aşan bastırma kırmızı (kırmızı örnekle). `reportUnusedDisableDirectives: 'error'` açık kalır.
4. **Yama değildir, çünkü** (K9; §4.2 "taban girdisini izin listesine taşımak §1.1 madde 5 sayılır" cümlesiyle ilişki):
   bu girdiler kuralın görmezden geldiği ihlaller değil, kural tanımının eksik kalan **dış sınır istisnasıdır**. Ek 9
   kuralı açarken, tip bilgisinin derleyiciye dışarıdan geldiği sınırı (HTTP yanıt gövdesinin üretilen tipe bağlandığı
   tek yer `api-client`, derleyicinin denetlediği `enumMap` dönüşümü, i18next kaynak tipi, pipecat RTVI mesaj tipi)
   tanımlamadı; §4.2.10'un arka uçtaki "`Any` yalnızca dış sınırda" istisnasının ön yüz karşılığı yoktu. Bu ek, istisnayı
   kural tanımına ADR ekiyle sonradan yazar. Ayırt edici koşulların hepsi aranır: (i) girdi dış sınırdadır ve izinli
   dosya listesindedir; (ii) kodla düzeltilebilen her taban girdisi düzeltilmiştir (SON F4b–F4e); (iii) girdi başına
   gerekçe yazılıdır; (iv) tavan sabittir, yalnızca küçülür; (v) kırmızı örnek izinli dosya dışındaki dönüşümü
   yakalamaya devam eder. Bu koşullardan birini sağlamayan girdi izin listesine taşınamaz; o taşıma §1.1 madde 5'tir.
Gerekçe: TL kararları; tabanın tamamı kurulu yığınla düzelir, kalan yerler tipin dışarıdan geldiği sınırdır.
Reddedilenler: tabanı yalnızca küçülür bırakmak (TL K2); kalan girdileri yama izni kaydıyla, kaldırma koşullu almak (TL
K9; kaldırılabilecek bir koşulu yok, sınır kalıcıdır); `components/ui`'yi elle düzeltmek (shadcn kuralı); genel sınırda
her yanıtı çalışma anında zod ile doğrulamak (bütün API yanıtları için şema; üretilen tipler varken tekrar).
Geri dönüş: typescript-eslint kuralı kaldırırsa ek 9'un geri dönüşü; tavan aşılması gerekirse yeni ek ve TL; izinli bir
dosyada dış sınır dışı bir dönüşümün izinle bırakıldığı bir teslim bulgusu çıkarsa madde 3–4 yeniden TL'ye gelir.
```

### 7. ADR-094 ek 11 (`docs/adr/README.md`, ek 10'un ardına ekle)

```markdown
**ADR-094 ek 11 (2026-11-25, SON A1 — `docs/planlar/SON.md` sürüm 4 @ <plan-sha>).** TL kararı K5 (2026-11-25):
"Hepsi kabul (Önerilen)". **Karar:** ruff `DTZ` (flake8-datetimez; kurulu ruff 0.16.10) `select`'e girer; kapsam
backend, `evals/`, `infra/` (CI ruff kapsamı). Ürün kodunda gün ya da an süreç saatinden alınmaz: kurum günü
`apps/shared/views/days.py` `tenant_today`, UTC gün `datetime.now(UTC).date()`. Taban ve izin listesi yok: SON
hattında bütün yerler (37: ürün 3, test 11, evals 22, infra 1; ayrıca CI kapsamı dışındaki
`catalog/skills/pdf-report/scripts/report.py:108`) düzeltilir, kural düzeltmelerden sonraki commit'te (SON P6) açılır.
Gerekçe: BK'den kalan üç `date.today()` elle bulundu; kural yenisini CI'da yakalar. §4.2 "saat dilimi değişmezi"
kuralının eşi.
Reddedilenler: `git grep` ile elle izleme; yalnızca ürün koduna uygulamak (testler de süreç saatine bağlı gün
üretmesin; `tests/**` ruff kod listesi `test_ruff_baseline.py`'de sınırlı).
Geri dönüş: ruff kuralı kaldırırsa elle inceleme maddesine döner.
```

### 8. ANAYASA §4.2 › Kod standardı

**8a. Backend satırı** (`docs/ANAYASA.md:318`), "Kural" hücresinin sonu. Eski:
```markdown
hız sınırı `RateBucket` ile (S2–S12); saat dilimi değişmezi yalnızca ayar tanımında
```
Yeni:
```markdown
hız sınırı `RateBucket` ile (S2–S12); saat dilimi değişmezi yalnızca ayar tanımında; süreç saatinden gün / dilimsiz an yok (ruff `DTZ`, ADR-094 ek 11)
```
"Denetleyen" hücresine ekle: `; ruff DTZ`.

**8b. Ön yüz satırı** (`docs/ANAYASA.md:320`). Eski:
```markdown
güvensiz tip dönüşümü yok (`no-unsafe-type-assertion`, tip bilgili; test dosyaları hariç, taban ESLint toplu bastırma dosyası — ADR-094 ek 9)
```
Yeni:
```markdown
güvensiz tip dönüşümü yok (`no-unsafe-type-assertion`, tip bilgili; test dosyaları ve `components/ui` hariç; taban yok, dış sınırda tavanlı izin listesi — ADR-094 ek 9, ek 10)
```

**8c. "Her iki taraf" satırı** (`docs/ANAYASA.md:322`). Eski:
```markdown
hedef kaydın rol değeri ön yüzde yalnızca `features/users/roles.ts`'te, arka uçta `Role` enum'uyla veri olarak (§7.18)
```
Yeni:
```markdown
hedef kaydın rol değeriyle karşılaştırma ön yüzde yalnızca `features/users/roles.ts`'te (rol etiket haritası `lib/roles.ts`'te, `enumMap(roleValues)`), arka uçta `Role` enum'uyla veri olarak (§7.18)
```

**8d. İzin listesi paragrafı** (`docs/ANAYASA.md:308–310`; K9). Eski:
```markdown
ya da tavanı büyütmek ADR eki ve TL onayıyla yapılır; taban girdisini izin listesine taşımak §1.1 madde 5 (kuralı
görünmez kılmak) sayılır.
```
Yeni:
```markdown
ya da tavanı büyütmek ADR eki ve TL onayıyla yapılır; taban girdisini izin listesine taşımak §1.1 madde 5 (kuralı
görünmez kılmak) sayılır. Tek ayrım: kural tanımının eksik kalan **dış sınır istisnası** (tip ya da veri bilgisinin
derleyiciye dışarıdan geldiği, kodla düzeltilemeyen sınır) ADR ekiyle ve TL onayıyla kural tanımına sonradan yazılabilir;
girdi dış sınırda ve izinli dosya listesinde olmalı, kodla düzeltilebilen bütün taban girdileri düzeltilmiş olmalı,
girdi başına gerekçe, sabit tavan ve izinli dosya dışını yakalayan kırmızı örnek bulunmalı (emsal ADR-094 ek 10 madde 4).
Bu koşulları sağlamayan taşıma §1.1 madde 5'tir.
```

### 9. ANAYASA §15 madde 32 (`docs/ANAYASA.md:918–919`)

Eski:
```markdown
      dönüşümü (ADR-094 ek 9): `!` tabana girmez, BK adım 19'da düzeltilir; güvensiz tip dönüşümü tabanı
      `frontend/eslint-suppressions.json` (108) yalnızca küçülür, boşaltma planı yok (dokunulan dosyada düzeltilir).
```
Yeni:
```markdown
      dönüşümü (ADR-094 ek 9): `!` tabana girmez, BK adım 19'da düzeltilir; güvensiz tip dönüşümü tabanı
      `frontend/eslint-suppressions.json` (107) → SON F4a–F4e, dosya silinir (ADR-094 ek 10; dış sınırda tavanlı izin
      listesi).
```
Aynı maddenin "Backend kod standardı" alt maddesine, "pyright `pyright_errors.json` ve standart kip dosya listesi → 11
(…)" cümlesinin ardına ekle: `Standart kip dosya listesi 4 → 3: SON P3 (`avatar_image.py`, Pillow `ImageOps.fit`); kalan
üç dosya TL 2026-11-23 ve SON K4 kararıyla standart kipte. Ruff `DTZ` (ADR-094 ek 11) tabansız: SON P6.`

### 10. `.claude` ve `docs/denetim/README.md` değişiklikleri

**10a. `.claude/skills/team-workflow/SKILL.md` › Akış, madde 7 (A1).** Eski:
```markdown
7. **İnceleme** — `reviewer`; veto alanındaysa `security` / `ai-quality`; dış yüzeyse `public-api-engineer` onayı.
```
Yeni:
```markdown
7. **İnceleme** — `reviewer`, hat sonunda toplu; sahipler arası zincirde (başka sahibin adımının girdisi olan commit)
   bağımlı adım başlamadan (ADR-098 ek 5 madde 2); veto alanındaysa `security` / `ai-quality` ve dış yüzeyse
   `public-api-engineer` onayı commit başına.
```

**10b. Aynı dosya, "Yönetici (ana oturum)" paragrafının sonuna ekle (A1):**
```markdown
**Kapanış kararı (ADR-098 ek 5 madde 1):** TL bir plan için yetkiyi kendi sözüyle `docs/denetim/<tarih>-tl-karar-<plan>-<konu>.md`
kaydına yazdırdıysa yönetici o planın kapsamındaki davranışı değiştirmeyen kapanış kararlarını verir (planın adını
vermediği iç ad, planın sırasını belirlemediği hat içi sıra, planın listelediği eşdeğer seçenek); her kararı
`docs/denetim/<tarih>-yonetici-karar-<plan>-<konu>.md`'ye yazar, TL'ye raporlar; kararı uygulayan commit iletisinde
`Yönetici kararı: docs/denetim/<kayıt>.md`. Plan dışı değişiklik, kapı, denetmen kararı, dış yüzey, veri, bağımlılık,
§6 hazır çözüm seçimi, kabul ölçütü ve test planı, sahiplik ve istisnaları, veto alanı, anayasa / `.claude` metninde ve
planda sabit ad ve yol bu yetkiye girmez; "Dur ve rapor et" listesi aynen geçerlidir.
```

**10c. Aynı dosya › Kaynağa bağlı dosyalar (A1).** Eski parça:
```markdown
`backend/pyproject.toml` `[tool.pyright] strict` listesinde strict'e alınan, taşınan ya da bölünen dosyanın yol satırı (listeden çıkarma hariç; ADR-098 ek 4 madde 2 a). Bunlar testler gereği
```
Yeni parça:
```markdown
`backend/pyproject.toml` `[tool.pyright] strict` listesinde strict'e alınan, taşınan ya da bölünen dosyanın yol satırı (listeden çıkarma hariç; ADR-098 ek 4 madde 2 a); `infra/openbao/db-roles.toml`'da yalnızca `python -m scripts.db_roles toml` çıktısı olan satırlar (sahip devops; bir sürece modül rolü ekleyen satırda ayrıca `security` danışması ve `Güvenlik danışması:` ileti satırı; ADR-098 ek 5 madde 3). Bunlar testler gereği
```
Başlıktaki atıf: `(ADR-098 ek 1, ek 3, ek 4)` → `(ADR-098 ek 1, ek 3, ek 4, ek 5)`.

**10d. Aynı dosya › Kayıt ve trailer, "Muaf:" maddesinden önce ekle (A1):**
```markdown
- **Tek seferlik TL istisnası (ADR-098 ek 5 madde 4):** kapalı listede olmayan başka sahipli dosyaya TL'nin yazılı
  kararıyla dokunan commit'te `TL istisnası: <YYYY-AA-GG> — "<TL'nin sözü>" — <yol> (sahip: <rol>, danışıldı; kayıt
  docs/denetim/<kayıt>.md)`. `Bağlı dosya:` yalnızca kapalı liste içindir.
- **Yönetici kararı (ADR-098 ek 5 madde 1 d):** kapanış kararını uygulayan commit'te `Yönetici kararı: docs/denetim/<kayıt>.md`.
- **`.claude` yolları (ADR-098 ek 5 madde 5):** kodu taşıyan / bölen commit `.claude` yol ve çapa başvurusunu aynı
  commit'te günceller (yalnızca yol); ileti satırı `Anayasa metni: ADR-098 ek 5 madde 5 <dosya>:<satır> <eski> → <yeni>`.
```

**10e. `.claude/skills/frontend-gates/SKILL.md`.**
- Satır :148–149 (**F0 commit'inde**; `lib/roles.ts` o commit'te doğar). Eski:
  ```markdown
  - **Rol adı değişmezi** (`"owner"`, `"admin"`, `"member"`) yalnızca `frontend/src/features/users/roles.ts`'te; öteki
    yerde izin `can()` ile.
  ```
  Yeni:
  ```markdown
  - **Rol adı değişmeziyle karşılaştırma** (`"owner"`, `"admin"`, `"member"`) yalnızca `frontend/src/features/users/roles.ts`'te;
    rol etiketi `frontend/src/lib/roles.ts`'ten (`enumMap(roleValues)`); öteki yerde izin `can()` ile.
  ```
- Satır :156–158 (**A1**). Eski:
  ```markdown
    değer kümesinde arama tip yüklemli denetimle (`lib/sso.ts` deseni). Güvensiz tip dönüşümü tabanı ESLint'in toplu
    bastırma dosyasıdır; dosyaya yeni girdi yazılmaz (`--suppress-rule` / `--suppress-all` yok), yalnızca küçülür.
  ```
  Yeni:
  ```markdown
    değer kümesinde arama tip yüklemli denetimle (`lib/sso.ts` deseni); form değeri `useWatch({ control, compute })`.
    Güvensiz tip dönüşümü tabanı SON'da sıfırlanır ve dosya silinir (ADR-094 ek 10); dış sınırda yalnızca izinli
    dosyada, tavanlı ve `-- izin (ADR-094 ek 10): <gerekçe>` etiketli satır içi bastırma; `--suppress-rule` /
    `--suppress-all` yok.
  ```

**10f. `.claude/skills/review-format/SKILL.md:77` (F0 commit'inde).** Eski:
```markdown
- [ ] İzin `can()` ile; rol adı değişmezi yalnızca `frontend/src/features/users/roles.ts`'te.
```
Yeni:
```markdown
- [ ] İzin `can()` ile; rol adı değişmeziyle karşılaştırma yalnızca `frontend/src/features/users/roles.ts`'te, etiket `frontend/src/lib/roles.ts`'ten.
```

**10g. docs/03 bölüm adını anan `.claude` satırları (X1 commit'inde; bölüm o commit'te yeniden adlanır).** Her birinde
yalnızca bölüm adı değişir: "Hata kodu değişiklikleri" → "Dış sözleşme değişiklikleri", ve ADR atfı `(ADR-099)`:
- `.claude/agents/planner.md:106` — "docs/03 › Hata kodu değişiklikleri duyurusu" → "docs/03 › Dış sözleşme
  değişiklikleri duyurusu (ADR-099)";
- `.claude/agents/public-api-engineer.md:32` — "Hata biçimi › Hata kodu değişiklikleri" → "Hata biçimi › Dış sözleşme
  değişiklikleri";
- `.claude/agents/public-api-engineer.md:111` — "docs/03 › Hata biçimi › Hata kodu değişiklikleri tablosuna satır" →
  "docs/03 › Hata biçimi › Dış sözleşme değişiklikleri tablosuna satır (ADR-099)";
- `.claude/agents/public-api-engineer.md:123` — "› Hata kodu değişiklikleri:" → "› Dış sözleşme değişiklikleri:";
- `.claude/skills/review-format/SKILL.md:87` — "docs/03 › Hata biçimi › Hata kodu değişiklikleri satırı" → "docs/03 ›
  Hata biçimi › Dış sözleşme değişiklikleri satırı (ADR-099)".
- `.claude/agents/public-api-engineer.md:3` (açıklama satırı) — "docs/03 › Hata kodu değişiklikleri" → "docs/03 ›
  Dış sözleşme değişiklikleri".
- X1'de `git grep -n "Hata kodu değişiklikleri" -- .claude` 0 olmalı.

**10h. `.claude/agents/auditor.md` › Teslim kapısı madde 10 (:110–111; A1).** Eski:
```markdown
10. Her commit yalnızca sahibinin yollarına mı dokunuyor (`team-workflow` sahiplik matrisi; istisna yalnızca
    `team-workflow` › Kaynağa bağlı dosyalar kapalı listesi ve commit iletisinde `Bağlı dosya:` satırı varsa); göç başı tek mi?
```
Yeni:
```markdown
10. Her commit yalnızca sahibinin yollarına mı dokunuyor (`team-workflow` sahiplik matrisi; istisna yalnızca
    `team-workflow` › Kaynağa bağlı dosyalar kapalı listesi ve commit iletisinde `Bağlı dosya:` satırı, ya da TL'nin
    tek seferlik kararı: `docs/denetim/` kaydı ve iletide `TL istisnası:` satırı — ADR-098 ek 5 madde 4); rol genişleten
    `db-roles.toml` satırında `Güvenlik danışması:` var mı; yönetici kapanış kararı uygulanan commit'te
    `Yönetici kararı:` satırı ve kayıt var, karar ek 5 madde 1 (c) listesinin dışında mı; göç başı tek mi?
```

**10i. `docs/denetim/README.md` (A1 commit'inde, yönetici uygular; metin burada onaylı).** "TL yama izni" maddesinin
ardına ekle:
```markdown
- TL kararı (tek seferlik istisna, yetki, vazgeçme): `<tarih>-tl-karar-<plan>-<konu>.md` (TL'nin sözü aynen, kapsam,
  süre). `TL istisnası:` ve yönetici yetkisi bu kayda atıf verir (ADR-098 ek 5 madde 1, 4).
- Yönetici kapanış kararı: `<tarih>-yonetici-karar-<plan>-<konu>.md` (konu, seçenekler, karar, gerekçe, ek 5 madde 1 (c)
  dışında olduğunun gerekçesi); uygulayan commit `Yönetici kararı:` satırıyla atıf verir.
```

---

## A2 (SON hatları bitince; metin A1'le onaylı)

### 11. ANAYASA §15 madde 32 kapanış sayıları

Ön yüz alt maddesinde `→ SON F4a–F4e, dosya silinir` yerine `→ kapandı (SON F4e; dosya silindi; dış sınır izin satırı
<ölçülen> / tavan <ölçülen>)`. Backend alt maddesinde `Standart kip dosya listesi 4 → 3: SON P3` → `standart kip 3 dosya
(SON P3)`; `Ruff DTZ … SON P6` → `ruff DTZ: tam yasak (SON P6)`.

### 12. ANAYASA §15 giriş paragrafı (`docs/ANAYASA.md:873–874`)

Eski parça:
```markdown
`frontend/src/baselines/*.json`, `frontend/eslint-suppressions.json` (ESLint toplu bastırma; yalnızca kuralın açıldığı commit'te yazılır, sonra yalnızca küçülür — ADR-094 ek 9), ruff `noqa` yorumları
```
Yeni parça:
```markdown
`frontend/src/baselines/*.json`, ruff `noqa` yorumları
```
(ESLint toplu bastırma dosyası SON'da silindi; ADR-094 ek 10. Cümle akışında "ve pyright tabanı" aynen kalır.)

### 13. `.claude/agents/public-api-engineer.md:161–168`

Eski (aynen):
```markdown
- **DZ6 kapsamı** (`docs/planlar/DZ5.md` adım 12b, K4; ayrı plan, TL kararı): dış `/v1` API'ye ya da model çıktısına
  değen Türkçe değerler İngilizceye geçmedi. Ses kimliği `varsayilan` (`backend/modules/voice/contract/core.py`
  `DEFAULT_VOICE`, `catalog/voices/default.yaml`, değişmez asistan sürümlerinin tanımı); duygu
  `olumlu` / `notr` / `olumsuz` (`backend/modules/voice/contract/batches.py` `SENTIMENTS`, `/v1/audio/batches`);
  kontrol sonucu `uydu` / `uymadi` / `gecersiz` (`backend/modules/voice/contract/calls.py` `CHECK_RESULTS`). Bu
  değerleri DZ6 planı olmadan değiştirme; DZ6'da değişiklik notu ve geçiş yolu senin işin, kod modül sahiplerinin.
- **Açık boşluk:** dış API sürümleme kararı §17 satır 12'de açık; o karar verilene kadar docs/03 değişiklik notu sürüm
  notu sayılır. Kalıcı kural önerisi `planner` ile ADR taslağı olarak gelir.
```
(Not: `catalog/voices/default.yaml` yolu V3'te ek 5 madde 5'e göre güncellenmiş hâlidir.)
Yeni:
```markdown
- **Dış sözleşme değişikliği (ADR-099, ANAYASA §13 › Uç nokta):** her dış hata kodu / durum / değer değişikliği docs/03
  `### Dış sözleşme değişiklikleri` tablosunda; yanıtta yeni değer hemen, istekte bir sürüm eşanlamlı (ANAYASA §15'e
  kaldırma koşuluyla), biçim değişikliği `/v2` ve ayrı ADR. Duyuru satırı ve geçiş yolu senin işin, kod modül
  sahiplerinin. İlk uygulama DZ6 (SON): ses kimliği `default`, duygu `positive / neutral / negative`, kontrol sonucu
  `met / not_met / not_applicable`, tını `female / male`, ses etiketi `call_center / announcement / narration`
  (`backend/modules/voice/contract/values.py`); `voice="varsayilan"` eşanlamlısı §15 madde 35.
```

### 14. `.claude/agents/voice-engineer.md:126–128`

Eski (aynen):
```markdown
- **Ses kimliği ve değerler:** `varsayilan`, `olumlu` / `notr` / `olumsuz`, `uydu` / `uymadi` / `gecersiz` dış API'ye
  ve model çıktısına değer; İngilizceye geçişi ayrı plan DZ6'dadır (`docs/planlar/DZ5.md` adım 12b). DZ6 planı
  olmadan değiştirme.
```
Yeni:
```markdown
- **Ses kimliği ve değerler (ADR-099):** değer kümeleri voice sözleşmesinde `StrEnum` (`contract/values.py`:
  `Sentiment`, `CheckResult`, `VoiceGender`, `VoiceTag`), ses kimliği `DEFAULT_VOICE = "default"`. Dış API'ye ya da
  model çıktısına değen değer değişikliği ADR-099'a göre plan ister (göç, docs/03 duyurusu `public-api-engineer`'da,
  istekte bir sürüm eşanlamlı §15'te). `voice="varsayilan"` eşanlamlısı §15 madde 35'tir; yeni kullanım yasak.
```

### 15. ADR-094 ek 10 kapanış notu

Ek 10 madde 3'ün sonuna: `[Kapanış notu (SON F4e): izinli dosyalar <ölçülen liste>, izin satırı <n>; tavan <n>'e iner.]`
(Değerler F4b–F4e raporundan; tavan yalnızca küçülür.)

---

## Sürüm 1 → 2 (`docs/denetim/2026-11-25-son-anayasa-incelemesi.md`, ŞARTLI UYGUN)

| Bulgu / öneri | Karşılayan madde |
|---|---|
| 1. `TL istisnası:` §11 ve `auditor.md` ile çelişiyor | § 2b (§11 madde 1, ek 4–5 atfı), § 10h (`auditor.md` madde 10), § 1 madde 4 son cümle |
| 2. Ek 10 ve §4.2 "taban → izin" cümlesi (K9 "ADR'de dış sınır istisnası (Önerilen)") | § 6 madde 4 ("Yama değildir, çünkü …", koşullar i–v), § 8d (§4.2 cümlesine ayrım) |
| 3. T1 için ADR (K8 "T1'i plandan çıkar (Önerilen)") | T1 plandan çıktı; taslakta madde yok |
| 4a. ADR-099'un `.claude` başvuruları | § 10g (X1'de), § 13, § 14 |
| 4b. ADR-095 notu | § 3a |
| 4c. Kuralın gövdedeki yeri; §17 satırı A1'de "Kapandı" | § 4a (§13 › Uç nokta), § 4b, ADR-099 madde 8 |
| 4d. Değişmez kayıt: `audit_log` hariç, bağlı özetler tamamı, her planda TL kararı | ADR-099 madde 5 (K7 dahil) |
| 4. `voice-engineer.md:126` | § 14 (A2) |
| 5 (i)–(iii). İstisnanın açık uçlu ifadeleri; §6, kabul / test planı, sahiplik, anayasa / `.claude` adları | § 1 madde 1 tanımı daraltıldı ve (c) genişletildi; § 2a, § 10b |
| 5 (iv). Commit'ten izlenebilirlik; README adlandırması | § 1 madde 1 (d) (`Yönetici kararı:` satırı), § 10d, § 10h, § 10i |
| 6. "Hat" tanımı sahipler arası bağımlılığı görmüyor | § 1 madde 2 (zincir noktası), geri dönüş koşulu "bulgunun başka sahibin commit'ine taşınması", § 10a |
| 7. db-roles rolü sessizce genişletebilir | § 1 madde 3 (yalnızca komut çıktısı; genişleten satırda `security` ve `Güvenlik danışması:`), § 10c, § 10h |
| 8. §10 › Kapsam koşulsuz | § 2c, § 1 madde 5 son cümle |
| Öneri: gömülü sohbet "dış" tanımında | ADR-099 madde 1, § 4a |
| Öneri: README `tl-karar-*` | § 10i |
| SON tasarım kaydı bulgu 1 (bağlı özetler), bulgu 3 (`voice-engineer.md`), bulgu 4 (zincir), bulgu 6 (yetki kaynağı), bulgu 8 (§15 girişi) | ADR-099 madde 5; § 14; § 1 madde 2; § 1 madde 1 ve üst bilgi; § 12 |

## Sürüm 2 → 3 (`docs/denetim/2026-11-25-son-anayasa-incelemesi-2.md`, ŞARTLI UYGUN)

| Şart | Karşılayan madde |
|---|---|
| `public-api-engineer.md:3` "docs/03 › Hata kodu değişiklikleri" satırı § 10g'ye girsin, "değişmez" cümlesi silinsin | § 10g yeni madde (X1 commit'inde); "değişmez" cümlesi silindi |

