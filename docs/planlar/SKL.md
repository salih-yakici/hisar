# SKL — Skill'ler sayfası: kurumun skill'leri görünür ve düzenlenir, yeni tasarım

**Durum: sürüm 2 (2026-12-29). Maket: TL onayladı ("onaylıyorum"). Plan, iki küçük farkıyla: TL onayladı ("Uygun"). Tasarım kapısı bekliyor.**

## Sayfa 1 — TL için

**İstek (aynen, 2026-12-29):** "yeni eklediğim skill'i asistanlar altından seçebilmeme rağmen skill sayfasında gelmiyor. Edit edemedim." · "Sayfa hepsi ile açılsın" · "Skill sayfasını tasarım ile birlikte güncelle, mevcut tasarımı da daha iyi olabilir"
**Neden:** sayfa yalnız platformun hazır skill'leriyle açılıyor, arama da yalnız onlara bakıyor.
**Onaylı maket:** `.claude/worktrees/_maketler/skiller-yeni.html` (depoda değil). "Makette örnek" kartlar ve alttaki maket çubuğu ürüne girmez.

**Kabul**
1. Sayfa "Hepsi" ile açılır: üstte "Kurumunun skill'leri", altta "Hazır skill'ler"; ikisi de ada göre.
2. Arama, Hepsi / Kurumun / Platform (sayılarıyla), kategori ve tür listeleri birlikte süzer; sonucu olmayan bölüm görünmez.
3. Kurum kartında yayın durumu ve doğrudan "Düzenle" var. Kartın geri kalanına basınca önizleme açılır; orada da "Düzenle" üstte.
4. Kurumun hiç skill'i yoksa yerinde açıklama ve "Kendi skill'ini yaz" çıkar. Eşleşme yoksa "Süzgeci temizle".
5. Seçimler adreste kalır, eski bağlantılar çalışır. Katalog ve Araçlar'ın görünümü değişmez.

**Riskli alan:** yok (yalnız ekran). **Kapsam dışı:** skill düzenleyicisi, asistan formundaki seçim, sunucu.
**Makete göre küçük fark:** Finans, IT, Güvenlik gibi Katalog'da da olan kategoriler oradaki simgeyi kullanır; önizlemede bugünkü dosya listesi ve önerilen bağlantılar kalır.
**Adım:** ekran, test ve belge (frontend-engineer), aynı itişte E2E satırı (test-engineer).

## Teknik ek

**Bugün (ölçüldü, main 57ae7ccc):** `routes/_app/skills/index.tsx` varsayılanı `platform`. `skills-panel.tsx` (276 satır) tek ızgara; kartın tamamı `<button>` (`BrowseCard`), içine Düzenle konamaz. 22 hazır skill, 12 kategori. Birim testi yok. `Browse` üç yerde: Skill'ler, Katalog, Araçlar › Hazır sistemler.

### Hazır çözüm notu
| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Bölümlü liste | `Browse`'a bölüm ve liste kipi eklemek; baştan ızgara yazmak; `Browse`'u bölüm başına bir kez kullanmak | Sonuncusu: araç çubuğu verilmeyince `Browse` yalnız ızgarayı ve "Daha fazla göster"i çizer (testli davranış). `Browse` hiç değişmez, öteki sayfalar etkilenmez |
| Araç çubuğu | `Browse`'un çipleri | Skill sayfasının kendi satırı, var olan `SearchInput`, `Tabs`, `NativeSelect` ile |
| Kaynak seçimi | `FilterChips`; `Tabs` (`RangeTabs` emsali) | `Tabs`: makete uyan görünüm. Sonuçlar `TabsContent` içinde, böylece seçimin paneli de olur |
| Kart içinde ikinci eylem | `BrowseCard`; `visual-card.tsx` › `STRETCHED_LINK` (`AssistantCard` emsali) | İkincisi: başlık düğmesi kartı kaplar, "Düzenle" onun üstünde ayrı bağlantı. İç içe etkileşimli öğe yok |
| Kategori simgesi | `template-preview.tsx` › `TemplateIcon`; ikinci harita | `components/shared/category-icon.tsx`'e taşınır, iki özellik de oradan alır |

### Kararlar
| Konu | Karar |
|---|---|
| Adres | Varsayılan `all`, yazılmaz; `platform` ve `org` yazılır. `?source=` ve `?tab=` bugünkü gibi okunur. Kaynak değişince kategori sıfırlanır |
| Tür değişmezleri | Kaynak ve tür üretilen dizilerden (`skillOutSourceValues`, `skillKindValues`); `"task" / "format"` karşılaştırması yerine `oneOf`, etiket `KIND_LABEL`'dan. Yeni tür gelirse liste kendiliğinden büyür |
| Sayılar | Kaynak sayıları süzgeçten bağımsız toplam; kategori sayıları seçili kaynağa göre (maketteki gibi) |
| "Daha fazla göster" | Her bölümün kendi 24'lük sayacı; arama ya da süzgeç değişince ikisi de başa döner |
| Kurum boşken | Kutu yalnız arama, tür ve kategori boşken ve kaynak Platform değilken; altında hazır skill'ler sürer. Izgara başındaki eski "Kendi skill'ini yaz" kartı kalkar, düğme başlıkta kalır |
| Süzgeci temizle | Arama, tür ve kategoriyi temizler, kaynağa dokunmaz; odak aramaya döner |
| Kart | Simge, ad (`h3`), "kategori · tür" (kategori boşsa ya da türle aynıysa yalnız tür), iki satır açıklama, dosya sayısı; kurumda `PublishBadge` ve "Düzenle" (erişilebilir adı "<ad>: düzenle"). Açma düğmesinin adı yalnız skill adı |
| Simge rengi | Şablonlarda bugünkü tek ton aynen. Skill'de maketteki beş ton: `chart-1`, `2`, `4`, `5` ve nötr; yeni renk tokenı yok. Simge dekoratif, kategori yanında yazılı. Bilinmeyen kategoride şablonda bugünkü, skill'de belge simgesi |
| Ekran okuyucu | Bölümler başlığıyla adlı `section`; sonuç sayısı görünmez canlı bölgede |
| Metin | Sayfa açıklaması: "Bir işin nasıl yapılacağını bir kez yaz, bütün asistanların aynı şekilde yapsın." Öteki metinler maketten; `locales/en` karşılıkları eklenir, kullanılmayanlar silinir |

### Etki haritası
| Tüketici | Etki |
|---|---|
| `template-card.tsx`, `template-panel.tsx`, `template-preview.tsx` | `TemplateIcon` yerine ortak simge; görünüm aynı (katalog kategorileri bugünkü haritada var, "Örnek" genel simgede kalır) |
| `/skills`'e gidenler (`navigation.ts`, `skill-editor.tsx`, `$slug.tsx`) | Parametresiz; artık Hepsi açılır |
| `Browse`, `BrowseCard` ve kullananları | Yok |
| `docs/10` › Skill'ler, Göz atma; `docs/design-dna.md` › Göz atma satırı | Bölümlü düzen ve simge tonları yazılır |
| `frontend/e2e/skills.spec.ts` | Kart düğmesinin adı artık yalnız "JQL yazımı"; bugünkü `/JQL yazımı/` deseni yine tek eşleşir. "Platform deposu varsayılan" açıklaması eskir |
| Şema, uç, göç, kısıt | Yok |

### Adım
1. **frontend-engineer**, iki commit:
   a. Davranışsız taşıma (§4.2.12): ortak kategori simgesi; kart ve önizleme `skills-panel.tsx`'ten ayrı dosyalara.
   b. Yeni sayfa, testler, çeviri, `docs/10`, `docs/design-dna.md`.
2. **test-engineer:** `skills.spec.ts` açıklaması; kart düğmesi tam adla aranır; skill yayınlandıktan sonra `/skills`'te kurum kartının "Düzenle"si denetlenir. E2E koşulmaz (yalnız TL isterse); lint ve tip.

**Birim testleri (`renderRoute`):** parametresiz açılışta iki bölüm ve sıraları; aramanın iki bölümde de bulması, boş kalan bölümün gizlenmesi; adres (`all` yazılmaz, `platform` ve `org` yazılır, `?tab=org`, `?tab=platform`, `?source=all`); kaynak değişince kategorinin sıfırlanması; kurum kartında "Düzenle" bağlantısı önizleme açmaz, başlık açar; hazır kartta "Düzenle" yok; üç yayın durumu; kurum boşken kutu, süzgeç varken kutu yerine "Süzgeci temizle"; bir bölümde "Daha fazla göster" ötekini büyütmez ve arama değişince sıfırlanır; izinsiz kullanıcı bugünkü iletiyi görür. Var olan `browse.test.tsx` değişmeden geçer.
**Tarayıcı:** açık ve koyu tema, geniş / tablet / telefon (yatay taşma yok, dokunma hedefi 44 px); yalnız klavyeyle kart, Düzenle, önizleme ve odağın karta dönüşü; Katalog ve Araçlar › Hazır sistemler önce / sonra aynı.
Sonda `frontend-gates` tam koşusu ve teslim kapısı.

### İzleme
| İstek | Madde |
|---|---|
| "skill sayfasında gelmiyor" / "Sayfa hepsi ile açılsın" | Kabul 1, 2 |
| "Edit edemedim" | Kabul 3 |
| "tasarım ile birlikte güncelle" | Kabul 1–4, maket |
