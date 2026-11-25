# SON — Anayasa taslağı (A1, A2)

**Durum: taslak sürüm 1 (2026-11-25), planner.** Kaynak plan: `docs/planlar/SON.md` sürüm 2. TL kararları (2026-11-25,
aynen): K1 "Tek paket geçiş (Önerilen)"; K2 "Sıfırla (Önerilen)"; K3–K5 "Hepsi kabul (Önerilen)"; K6 "sunumda güncelleme
yapmadım."; ayrıca TL kararı (2026-11-25): "davranışı değiştirmeyen kapanış kararlarını yönetici verir; reviewer hat
sonunda toplu inceler".

- **Yürürlük:** A1, TL onaylı tek commit'le (ANAYASA §10 › Anayasa ve rol dosyası değişikliğinin yürürlüğü). Anayasa
  incelemesi SON tasarım kapısıyla aynı turda. A2, SON hatları bittikten sonra, teslim kapısından önce ayrı TL onaylı
  commit; metni bu taslakta A1'le birlikte onaylanır, harfiyen uygulanır.
- **A1 commit'lenmeden** yönetici kapanış kararı, hat sonu toplu reviewer, `TL istisnası:` satırı ve db-roles kapalı
  liste kalemi kullanılamaz.
- Biçim: her madde için hedef dosya, eski metin (aynen, varsa) ve yeni metin. "Ekle" maddelerinde yer yazılır.
- ADR biçimi: karar, gerekçe, reddedilenler, geri dönüş koşulu (§10).

---

## A1

### 1. ADR-098 ek 5 (`docs/adr/README.md`, ADR-098 ek 4'ün ardına ekle)

```markdown
**ADR-098 ek 5 (2026-11-25, SON A1 — `docs/planlar/SON.md` sürüm 2 @ <plan-sha>, denetmen: <tasarım kaydı>; taslak
`docs/planlar/SON-anayasa.md` @ <plan-sha>, anayasa incelemesi: <kayıt>).** TL kararları (2026-11-25): "davranışı
değiştirmeyen kapanış kararlarını yönetici verir; reviewer hat sonunda toplu inceler"; BK teslim kaydı
(`docs/denetim/2026-11-25-bk-teslim.md`) bulgu 2. **Karar:**
1. **Yönetici kapanış kararı (§10'a sınırlı istisna).** TL bir plan için yazılı olarak yetki verirse (plan Durum
   satırında ya da `docs/denetim/` kaydında TL'nin sözüyle), yönetici o planın kapsamı içinde **davranışı değiştirmeyen
   kapanış kararlarını** verir. Tanım: dış yüzeyi (HTTP uç, şema, hata kodu), kullanıcıya görünen davranışı, veriyi
   (göç, saklanan değer), bağımlılığı, güvenlik / kiracı sınırını ve anayasayı değiştirmeyen; planın izin verdiği
   seçenekler arasında seçim ya da planın bıraktığı uygulama ayrıntısı (iç dosya / yardımcı adı, hat içi adım sırası,
   eşdeğer uygulama biçimi). Sınırlar:
   - (a) plan dışına çıkmayı yetkilendirmez; §10 "Uygulamada plan dışına çıkmak gerekirse durulur" aynen geçerlidir;
   - (b) kapı atlatmaz; denetmen kararını yorumlamaz ya da değiştirmez; ŞARTLI UYGUN / UYGUN DEĞİL'de TL karar verir;
   - (c) yeni bağımlılık, yeni teknoloji, yama izni, kural kapsamı değişikliği, veto alanı (`security`, `ai-quality`) ve
     dış sözleşme onayı (`public-api-engineer`) bu yetkiye girmez;
   - (d) her karar verildiği gün `docs/denetim/<YYYY-AA-GG>-yonetici-karar-<plan>-<konu>.md` kaydına yazılır (konu,
     seçenekler, karar, gerekçe, "davranış değişmez" gerekçesi) ve TL'ye raporlanır; TL kararı geri alabilir (yeni
     commit'le);
   - (e) yetki TL'nin yazdığı planla sınırlıdır; başka plana taşınmaz.
2. **Hat sonu toplu reviewer.** Hat: aynı aşamada aynı sahibin sırayla yürüttüğü adımlar. `reviewer` her adım
   commit'ini ayrı değil, hattın son commit'inden sonra hattın bütün commit'lerini birlikte inceler. Veto alanı
   (`security` / `ai-quality`) ve dış yüzey onayı (`public-api-engineer`) commit başına kalır. Reviewer bulgusu hat
   içinde yeni adım commit'iyle kapanır; teslim kapısı bütün hatların inceleme sonucuna bakar.
3. **Kaynağa bağlı dosyalar kapalı listesine kalem:** `infra/openbao/db-roles.toml`'da `python -m scripts.db_roles toml`'un
   koddan türettiği satırlar. Kaynağı (süreç giriş noktası, import grafiği, `scripts/db_roles.py`) değiştiren sahibin
   commit'ine girer; sahibi devops danışılandır; ileti satırı
   `Bağlı dosya: infra/openbao/db-roles.toml (sahip: devops, danışıldı)`. Satır elle yazılmaz; komutun çıktısıdır
   (`tests/test_openbao_config.py::test_db_roles_file_matches_code`).
4. **`TL istisnası:` ileti satırı.** Kapalı listede olmayan başka sahipli bir dosyaya TL'nin tek seferlik yazılı
   kararıyla dokunulan commit'te `Bağlı dosya:` yerine
   `TL istisnası: <YYYY-AA-GG> — "<TL'nin sözü>" — <yol> (sahip: <rol>, danışıldı; kayıt docs/denetim/<kayıt>.md)`
   yazılır; karar önce `docs/denetim/` altına kaydedilir. `Bağlı dosya:` etiketi yalnızca kapalı listedeki yollar
   içindir. Emsal oluşturmaz; aynı tür istisna ikinci kez gerekirse kapalı listeye ADR ekiyle girer.
5. **`.claude` yolları (BK K19 kalıcı).** Kodu taşıyan, bölen ya da yeniden adlandıran her commit
   `.claude/agents/*.md` ve `.claude/skills/*/SKILL.md` içindeki ilgili yol, `dosya::Sembol` çapası ve örnek çiti
   atfını aynı commit'te günceller; yalnızca yol değişir, metin değişmez; ileti satırı
   `Anayasa metni: ADR-098 ek 5 madde 5 <dosya>:<satır> <eski yol> → <yeni yol>`. Metin değişikliği ayrı anayasa
   değişikliğidir. (`docs/planlar/BK-anayasa-A1-ek1.md` § 0'daki "BK'de" sınırı kalkar.)
Gerekçe: (1) TL'nin süre kararı; kapanış işlerinde TL'ye gelen soruların çoğu davranışı değiştirmeyen uygulama
seçimleriydi (BK K18, K19 emsali). Sınırlar §10'un korumak istediğini (kapı, plan, TL'nin dış yüzey ve veri kararı)
yerinde bırakır. (2) Commit başı inceleme aynı hatta aynı dosyayı tekrar tekrar okutuyor; hat bütünü tutarlılığı daha
iyi gösterir. (3) BK'de iki commit db-roles satırını kapalı liste dışında "Bağlı dosya" diye yazdı (86d1a5f2, 76891fa7);
dosya üretilen tiplerle aynı türdendir. (4) Aynı bulgunun öteki yarısı: tek seferlik kararlar yanlış etikete
sığdırıldı.
Reddedilenler: yönetici kararını sınırsız bırakmak (§10'un "yetki devri yoktur" ilkesini boşaltır); her kapanış
kararını TL'ye sormaya devam (TL kararıyla çelişir); db-roles için her planda ayrı TL istisnası (emsal birikir);
`TL istisnası:` yerine "Bağlı dosya" etiketini genişletmek (kapalı liste açık uçlu olur).
Geri dönüş: teslim kapısında yönetici kararının madde 1 sınırlarını aştığı bir bulgu çıkarsa madde 1 askıya alınır ve
TL karar verir; hat sonu incelemede veto alanı bulgusunun geç görüldüğü bir teslim olursa madde 2 commit başına döner;
`db-roles.toml` commit dışı (kurulumda türetilen) olursa madde 3 düşer.
```

### 2. ANAYASA §10 (`docs/ANAYASA.md:669`)

Eski:
```markdown
- **TL'ye ulaşılamıyorsa iş durur;** yetki devri yoktur.
```
Yeni:
```markdown
- **TL'ye ulaşılamıyorsa iş durur;** yetki devri yoktur. Tek istisna: TL'nin bir plan için yazılı olarak verdiği,
  o planın kapsamındaki davranışı değiştirmeyen kapanış kararları yöneticidedir; sınırları, kayıt ve geri alma
  ADR-098 ek 5 madde 1'de. Plan dışına çıkma, kapı, denetmen kararı, dış yüzey, veri, bağımlılık ve anayasa bu
  istisnaya girmez.
```

### 3. ADR-099 (`docs/adr/README.md`, ADR-098'in ardına yeni ADR)

```markdown
## ADR-099 — Dış HTTP API değişiklik kuralı: duyuru, istekte bir sürüm eşanlamlı, yanıtta hemen (SON, 2026-11-25)

Bağlam: §17 satır 12 dış HTTP API'de (genel ses / RAG API'si, `/v1/*`, Agent Protocol, API anahtarlı istemciler) hata
kodu, durum ve değer değişikliğinin duyurusunu ve sürümlenmesini açık bırakmıştı; ADR-095 geçici olarak docs/03
`### Hata kodu değişiklikleri` bölümünü sürüm notu saydı. DZ6 (SON hattı) dış değerleri değiştiriyor: ses kimliği,
duygu, kontrol sonucu, tını, ses etiketi. TL kararı K1 (2026-11-25): "Tek paket geçiş (Önerilen)".
Karar:
1. **Duyuru:** dış hata kodu, HTTP durumu, değer kümesi ya da alan adı değişikliği docs/03 `### Dış sözleşme
   değişiklikleri` tablosuna satırla yazılır (tarih, eski, yeni, uçlar, geçiş biçimi). Bölüm bugünkü `### Hata kodu
   değişiklikleri` bölümünün yeni adıdır; eski satırlar korunur. Yazan `public-api-engineer`, değişikliğin planında
   adım olarak.
2. **Yanıt tarafı:** yeni değer hemen döner; eski değer için eşanlamlı dönüş tutulmaz (ADR-095 ilkesi).
3. **İstek tarafı:** kaldırılan ya da yeniden adlandırılan istek değeri **bir sürüm** eşanlamlı kabul edilir (tek
   eşleme, sahip modülün domain'inde). Bu geçiş kodudur: ANAYASA §15'e madde olarak, kaldırma koşuluyla
   ("sunucu bu sürümle güncellendikten sonraki ilk plan") kod yazılmadan önce girer. §15'te yazılı olmayan eşanlamlı
   yamadır (§1.1).
4. **Biçim değişikliği** (gövde yapısı, zorunlu alan ekleme, uç kaldırma) yol sürümü (`/v2`) ister ve ayrı ADR'dir;
   değer ve ad değişikliği yol sürümü istemez.
5. **Saklanan veri:** değer değişikliği veriyi göçle yeniden yazar (bakım penceresi, ADR-096; genişlet + dönüştür →
   daralt). Okumada kalıcı eski → yeni eşleme yoktur. Değişmez kayıt (ör. `assistant_versions`) yalnızca değerin adı
   değişiyorsa, göç içinde tetikleyici kapatılarak yeniden yazılabilir (emsal göç 0081); o kayda bağlı özetler
   (değerlendirme parmak izi) yalnızca eski özete tam eşitse yeniden hesaplanır.
6. **Model çıktısı:** modele istenen JSON değerleri İngilizce, talimat metni Türkçe (§4.2.1); değer değişikliği
   `ai-quality` danışmasıyla, kalite ölçümü sunucuda güçlü modelle.
Gerekçe: dış istemcinin kodu bizim dağıtımımızla aynı anda değişmez; istekte bir sürüm tolerans istemciye geçiş süresi
verir, yanıtı hemen değiştirmek iki değer kümesinin birlikte yaşamasını önler. Okumada kalıcı eşleme süresiz geçiş
kodu olurdu.
Reddedilenler: istek ve yanıtta eşanlamsız kırıcı değişiklik (istemci aynı gün güncellemek zorunda); okumada süresiz
eşleme; her değer değişikliğinde `/v2` (yük orantısız); sürüm başlığı (`Api-Version`) (bugün tek sürüm yaşıyor, istemci
sayısı küçük).
Geri dönüş: dış istemci sözleşmesi (SLA) birden fazla sürümün eşzamanlı yaşamasını isterse sürüm başlığı ya da yol
sürümü için yeni ADR; eşanlamlı sürenin "bir sürüm" yetmediği bir müşteri kaydı olursa madde 3 süresi ADR ekiyle
uzar.
```

### 4. ANAYASA §17 satır 12 (`docs/ANAYASA.md:1106`)

Eski (aynen):
```markdown
| 12 | Dış HTTP API'de (genel ses / RAG API'si, `/v1/runs`, API anahtarlı istemciler) hata kodu ya da durum değişikliğinin duyurusu ve sürümlenmesi tanımlı değil (B8 yalnızca modül sözleşmelerini düzenler). Geçici uygulama (ADR-095): docs/03 `### Hata kodu değişiklikleri` bölümü sürüm notu sayılır (bölüm DZ4 adım 2 ile açılır); eski kod için eşanlamlı dönüş tutulmaz. Sahibi `public-api-engineer` (AS, ADR-098); boşluğun kapatılması DZ6 | DZ4 adım 2; dış HTTP API'yi değiştiren sonraki aşamalar |
```
Yeni (A1):
```markdown
| 12 | Karar verildi (SON, ADR-099): dış hata kodu / durum / değer değişikliği docs/03 `### Dış sözleşme değişiklikleri` tablosunda; yanıtta yeni değer hemen, istekte bir sürüm eşanlamlı (§15 kaydıyla), biçim değişikliği `/v2` (ayrı ADR). Sahibi `public-api-engineer`. İlk uygulama DZ6 (SON hattı); satır A2'de "Kapandı" olur | SON |
```

### 5. ANAYASA §15 madde 35 (`docs/ANAYASA.md`, madde 34'ün ardına ekle)

```markdown
35. **DZ6 dış ses kimliği eşanlamlısı** (SON, ADR-099 madde 3; geçiş kodu): `/v1/audio/speech` ve ses kimliği alan
    öteki dış isteklerde `voice="varsayilan"` `default` olarak kabul edilir; eşleme yalnızca `modules/voice/domain`'de,
    tek sözlükte. Yanıtlar, saklanan veri ve iç kod yalnızca `default`'u kullanır. Yeni kullanım yasak. **Kaldırma
    koşulu:** sunucu SON'lu sürümle güncellendikten sonraki ilk plan eşlemeyi ve testini siler (`docs/planlar/SON.md`
    › İleride).
```

### 6. ADR-094 ek 10 (`docs/adr/README.md`, ADR-094 ek 9'un ardına ekle)

```markdown
**ADR-094 ek 10 (2026-11-25, SON A1 — `docs/planlar/SON.md` sürüm 2 @ <plan-sha>).** TL kararı K2 (2026-11-25):
"Sıfırla (Önerilen)". **Karar:**
1. **Güvensiz tip dönüşümü tabanı sıfırlanır.** `frontend/eslint-suppressions.json`'daki girdiler (107) kodla
   düzeltilir: react-hook-form `useWatch({ control, compute })`, zod şeması, tip yüklemli değer kümesi denetimi
   (`lib/lookup.ts` / `lib/sso.ts` deseni), daraltma. Dosya SON F4e sonunda boştur ve silinir; ek 9 madde 2'nin "yalnızca
   küçülür" cümlesi "boştur; yeniden yazılmaz" olur.
2. **`src/components/ui/**` kural dışı:** `no-unsafe-type-assertion` bu yolda kapalıdır (shadcn üretimi, elle
   düzenlenmez; ön yüz kural testleri de bu yolu dışarıda tutar). Yapılandırma `calculateConfigForFile` ile ölçülür:
   `components/ui` dosyasında kapalı, öteki ürün dosyasında `error`.
3. **İzin listesi (kuralın parçası, taban değil; §4.2 › Kod standardı):** genel sınırda kaçınılmaz tip dönüşümü satır
   içi `// eslint-disable-next-line @typescript-eslint/no-unsafe-type-assertion -- izin (ADR-094 ek 10): <gerekçe>`.
   **Tavan 8**, izinli dosyalar: `src/lib/api-client.ts`, `src/lib/enum-map.ts`, `src/lib/i18n.ts`,
   `src/lib/voice-call/transport.ts` (SON F4b'de ölçülen kesin liste bu ekin kapanış notuna yazılır; liste ve tavan
   yalnızca küçülür). `src/code-standard.test.ts` sayar: gerekçesiz, etiketsiz, izinli dosya dışında ya da tavanı
   aşan bastırma kırmızı (kırmızı örnekle). `reportUnusedDisableDirectives: 'error'` açık kalır.
Gerekçe: TL kararı; tabanın tamamı kurulu yığınla düzelir, kalan genel sınır yerleri (`api-client` yanıt tipi,
`enumMap`'in derleyici denetimli tek dönüşümü, i18next kaynak tipi, pipecat mesaj tipi) dış sınırdır (§4.2.10'un `Any`
istisnasının ön yüz karşılığı).
Reddedilenler: tabanı yalnızca küçülür bırakmak (TL); `components/ui`'yi elle düzeltmek (shadcn kuralı); genel
sınırda da zod ile her yanıtı çalışma anında doğrulamak (bütün API yanıtları için şema; üretilen tipler varken
tekrar).
Geri dönüş: typescript-eslint kuralı kaldırırsa ek 9'un geri dönüşü; tavan aşılması gerekirse yeni ek ve TL.
```

### 7. ADR-094 ek 11 (`docs/adr/README.md`, ek 10'un ardına ekle)

```markdown
**ADR-094 ek 11 (2026-11-25, SON A1 — `docs/planlar/SON.md` sürüm 2 @ <plan-sha>).** TL kararı K5 (2026-11-25):
"Hepsi kabul (Önerilen)". **Karar:** ruff `DTZ` (flake8-datetimez; kurulu ruff 0.16.10) `select`'e girer; kapsam
backend, `evals/`, `infra/` (CI ruff kapsamı). Ürün kodunda gün ya da an süreç saatinden alınmaz: kurum günü
`apps/shared/views/days.py` `tenant_today`, UTC gün `datetime.now(UTC).date()`. Taban ve izin listesi yok: SON
hattında bütün yerler (37: ürün 3, test 11, evals 22, infra 1) düzeltilir, kural düzeltmelerden sonraki commit'te (SON
P6) açılır.
Gerekçe: BK'den kalan üç `date.today()` elle bulundu; kural yenisini CI'da yakalar. §4.2 "saat dilimi değişmezi" kuralının
eşi.
Reddedilenler: `git grep` ile elle izleme; yalnızca ürün koduna uygulamak (testler de süreç saatine bağlı gün
üretmesin; `tests/**` ruff kod listesi `test_ruff_baseline.py`'de sınırlı).
Geri dönüş: ruff kuralı kaldırırsa elle inceleme maddesine döner.
```

### 8. ANAYASA §4.2 › Kod standardı tablosu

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
güvensiz tip dönüşümü yok (`no-unsafe-type-assertion`, tip bilgili; test dosyaları ve `components/ui` hariç; taban yok, genel sınırda tavanlı izin listesi — ADR-094 ek 9, ek 10)
```

**8c. "Her iki taraf" satırı** (`docs/ANAYASA.md:322`). Eski:
```markdown
hedef kaydın rol değeri ön yüzde yalnızca `features/users/roles.ts`'te, arka uçta `Role` enum'uyla veri olarak (§7.18)
```
Yeni:
```markdown
hedef kaydın rol değeriyle karşılaştırma ön yüzde yalnızca `features/users/roles.ts`'te (rol etiket haritası `lib/roles.ts`'te, `enumMap(roleValues)`), arka uçta `Role` enum'uyla veri olarak (§7.18)
```

### 9. ANAYASA §15 madde 32, ön yüz alt maddesi (`docs/ANAYASA.md:918–919`)

Eski:
```markdown
      dönüşümü (ADR-094 ek 9): `!` tabana girmez, BK adım 19'da düzeltilir; güvensiz tip dönüşümü tabanı
      `frontend/eslint-suppressions.json` (108) yalnızca küçülür, boşaltma planı yok (dokunulan dosyada düzeltilir).
```
Yeni:
```markdown
      dönüşümü (ADR-094 ek 9): `!` tabana girmez, BK adım 19'da düzeltilir; güvensiz tip dönüşümü tabanı
      `frontend/eslint-suppressions.json` (107) → SON F4a–F4e (ADR-094 ek 10; genel sınırda tavanlı izin listesi).
```
Aynı maddenin "Backend kod standardı" alt maddesine ekle: `pyright standart kip dosya listesi 4 → 3: SON P3
(\`avatar_image.py\`, Pillow \`ImageOps.fit\`); kalan üç dosya TL 2026-11-23 ve SON K4 kararıyla standart kipte.`

### 10. `.claude` değişiklikleri (A1 commit'inde)

**10a. `.claude/skills/team-workflow/SKILL.md` › Akış, madde 7.** Eski:
```markdown
7. **İnceleme** — `reviewer`; veto alanındaysa `security` / `ai-quality`; dış yüzeyse `public-api-engineer` onayı.
```
Yeni:
```markdown
7. **İnceleme** — `reviewer`, hat sonunda toplu (hattın bütün commit'leri birlikte; ADR-098 ek 5 madde 2); veto alanındaysa
   `security` / `ai-quality` ve dış yüzeyse `public-api-engineer` onayı commit başına.
```

**10b. Aynı dosya, "Yönetici (ana oturum)" paragrafının sonuna ekle:**
```markdown
**Kapanış kararı (ADR-098 ek 5 madde 1):** TL bir plan için yazılı yetki verdiyse yönetici o planın kapsamındaki
davranışı değiştirmeyen kapanış kararlarını verir (iç ad, hat içi sıra, planın izin verdiği eşdeğer seçenek); her
kararı `docs/denetim/<tarih>-yonetici-karar-<plan>-<konu>.md`'ye yazar ve TL'ye raporlar. Plan dışı değişiklik, kapı,
denetmen kararı, dış yüzey, veri, bağımlılık, veto alanı ve anayasa bu yetkiye girmez; "Dur ve rapor et" listesi aynen
geçerlidir.
```

**10c. Aynı dosya › Kaynağa bağlı dosyalar, kapalı liste cümlesi.** Eski parça:
```markdown
`backend/pyproject.toml` `[tool.pyright] strict` listesinde strict'e alınan, taşınan ya da bölünen dosyanın yol satırı (listeden çıkarma hariç; ADR-098 ek 4 madde 2 a). Bunlar testler gereği
```
Yeni parça:
```markdown
`backend/pyproject.toml` `[tool.pyright] strict` listesinde strict'e alınan, taşınan ya da bölünen dosyanın yol satırı (listeden çıkarma hariç; ADR-098 ek 4 madde 2 a); `infra/openbao/db-roles.toml`'da `python -m scripts.db_roles toml`'un koddan türettiği satırlar (sahip devops; ADR-098 ek 5 madde 3). Bunlar testler gereği
```
Başlıktaki atıf: `(ADR-098 ek 1, ek 3, ek 4)` → `(ADR-098 ek 1, ek 3, ek 4, ek 5)`.

**10d. Aynı dosya › Kayıt ve trailer, "Muaf:" maddesinden önce ekle:**
```markdown
- **Tek seferlik TL istisnası (ADR-098 ek 5 madde 4):** kapalı listede olmayan başka sahipli dosyaya TL'nin yazılı
  kararıyla dokunan commit'te `TL istisnası: <YYYY-AA-GG> — "<TL'nin sözü>" — <yol> (sahip: <rol>, danışıldı; kayıt
  docs/denetim/<kayıt>.md)`. `Bağlı dosya:` yalnızca kapalı liste içindir.
- **`.claude` yolları (ADR-098 ek 5 madde 5):** kodu taşıyan / bölen commit `.claude` yol ve çapa başvurusunu aynı
  commit'te günceller (yalnızca yol); ileti satırı `Anayasa metni: ADR-098 ek 5 madde 5 <dosya>:<satır> <eski> → <yeni>`.
```

**10e. `.claude/skills/frontend-gates/SKILL.md`.** Eski (:148–149):
```markdown
- **Rol adı değişmezi** (`"owner"`, `"admin"`, `"member"`) yalnızca `frontend/src/features/users/roles.ts`'te; öteki
  yerde izin `can()` ile.
```
Yeni:
```markdown
- **Rol adı değişmeziyle karşılaştırma** (`"owner"`, `"admin"`, `"member"`) yalnızca `frontend/src/features/users/roles.ts`'te;
  rol etiketi `frontend/src/lib/roles.ts`'ten (`enumMap(roleValues)`); öteki yerde izin `can()` ile.
```
Eski (:156–158):
```markdown
  değer kümesinde arama tip yüklemli denetimle (`lib/sso.ts` deseni). Güvensiz tip dönüşümü tabanı ESLint'in toplu
  bastırma dosyasıdır; dosyaya yeni girdi yazılmaz (`--suppress-rule` / `--suppress-all` yok), yalnızca küçülür.
```
Yeni:
```markdown
  değer kümesinde arama tip yüklemli denetimle (`lib/sso.ts` deseni); form değeri `useWatch({ control, compute })`.
  Güvensiz tip dönüşümü tabanı yok (ADR-094 ek 10); genel sınırda yalnızca izinli dosyada, tavanlı ve
  `-- izin (ADR-094 ek 10): <gerekçe>` etiketli satır içi bastırma; `--suppress-rule` / `--suppress-all` yok.
```
(Geçiş notu: F4a–F4e bitene kadar dosya yalnızca küçülür; yeni metin A1'le yürürlükte, taban F4e'de boşalır.)

**10f. `.claude/skills/review-format/SKILL.md:77`.** Eski:
```markdown
- [ ] İzin `can()` ile; rol adı değişmezi yalnızca `frontend/src/features/users/roles.ts`'te.
```
Yeni:
```markdown
- [ ] İzin `can()` ile; rol adı değişmeziyle karşılaştırma yalnızca `frontend/src/features/users/roles.ts`'te, etiket `lib/roles.ts`'ten.
```

**Not:** `lib/roles.ts` F0'da doğar; A1 F0'dan önce commit'lenirse `test_agent_docs::test_paths_exist` 10e / 10f'teki
yeni yolu bulamaz. Bu yüzden 10e ve 10f'nin `lib/roles.ts` geçen cümleleri **F0'ın commit'ine** girer (metin burada
onaylı; iletide `Anayasa metni: docs/planlar/SON-anayasa.md § 10e, § 10f`); A1 commit'i 10a–10d'yi ve 10e'nin ikinci
parçasını taşır. (BK K17 emsali.)

---

## A2 (SON hatları bitince; metin A1'le onaylı)

### 11. ANAYASA §17 satır 12

A1'deki satır şu olur:
```markdown
| 12 | Kapandı (SON, ADR-099): dış sözleşme değişiklikleri docs/03 `### Dış sözleşme değişiklikleri` tablosunda; yanıtta yeni değer hemen, istekte bir sürüm eşanlamlı (§15 kaydıyla), biçim değişikliği `/v2`. İlk uygulama DZ6 (SON V3, V4, X1) | — |
```

### 12. ANAYASA §15 madde 32 kapanış sayıları

Ön yüz alt maddesinde: `→ SON F4a–F4e` yerine `→ kapandı (SON F4e; dosya silindi, izin satırı <ölçülen> / 8)`.
Backend alt maddesinde: `pyright standart kip 3 dosya (SON P3)`; `ruff DTZ: tam yasak (SON P6)`.

### 13. `.claude/agents/public-api-engineer.md:161–166`

Eski (aynen):
```markdown
- **DZ6 kapsamı** (`docs/planlar/DZ5.md` adım 12b, K4; ayrı plan, TL kararı): dış `/v1` API'ye ya da model çıktısına
  değen Türkçe değerler İngilizceye geçmedi. Ses kimliği `varsayilan` (`backend/modules/voice/contract/core.py`
  `DEFAULT_VOICE`, `catalog/voices/varsayilan.yaml`, değişmez asistan sürümlerinin tanımı); duygu
  `olumlu` / `notr` / `olumsuz` (`backend/modules/voice/contract/batches.py` `SENTIMENTS`, `/v1/audio/batches`);
  kontrol sonucu `uydu` / `uymadi` / `gecersiz` (`backend/modules/voice/contract/calls.py` `CHECK_RESULTS`). Bu
  değerleri DZ6 planı olmadan değiştirme; DZ6'da değişiklik notu ve geçiş yolu senin işin, kod modül sahiplerinin.
- **Açık boşluk:** dış API sürümleme kararı §17 satır 12'de açık; o karar verilene kadar docs/03 değişiklik notu sürüm
  notu sayılır. Kalıcı kural önerisi `planner` ile ADR taslağı olarak gelir.
```
Yeni:
```markdown
- **Dış sözleşme değişikliği (ADR-099):** her dış hata kodu / durum / değer değişikliği docs/03 `### Dış sözleşme
  değişiklikleri` tablosunda; yanıtta yeni değer hemen, istekte bir sürüm eşanlamlı (ANAYASA §15'e kaldırma
  koşuluyla), biçim değişikliği `/v2` ve ayrı ADR. Duyuru satırı ve geçiş yolu senin işin, kod modül sahiplerinin.
  İlk uygulama DZ6 (SON): ses kimliği `default`, duygu `positive / neutral / negative`, kontrol sonucu
  `met / not_met / not_applicable`, tını `female / male`, ses etiketi `call_center / announcement / narration`
  (`backend/modules/voice/contract/values.py`); `voice="varsayilan"` eşanlamlısı §15 madde 35.
```

### 14. ADR-094 ek 10 kapanış notu

Ek 10 madde 3'ün sonuna: `[Kapanış notu (SON F4e): izinli dosyalar <ölçülen liste>, izin satırı <n>; tavan <n>'e iner.]`
(Değerler F4e raporundan; tavan yalnızca küçülür.)

---

## İzleme

| TL kararı / bulgu | Madde |
|---|---|
| "davranışı değiştirmeyen kapanış kararlarını yönetici verir" | § 1 madde 1, § 2 (§10 istisnası), § 10b |
| "reviewer hat sonunda toplu inceler" | § 1 madde 2, § 10a |
| BK teslim bulgu 2: db-roles kapalı liste | § 1 madde 3, § 10c |
| BK teslim bulgu 2: tek seferlik TL istisnası satırı | § 1 madde 4, § 10d |
| BK K19 kalıcı | § 1 madde 5, § 10d |
| K1 "Tek paket geçiş (Önerilen)" | § 3 (ADR-099), § 4, § 5, § 11, § 13 |
| K2 "Sıfırla (Önerilen)" | § 6 (ek 10), § 8b, § 9, § 10e, § 12, § 14 |
| K3–K5 "Hepsi kabul (Önerilen)" | K4: § 9; K5 b: § 7 (ek 11), § 8a; K5 c: § 8c, § 10e, § 10f |
| K6 "sunumda güncelleme yapmadım." | anayasa etkisi yok (SON › İleride) |
