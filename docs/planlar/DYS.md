# DYS — Skill'e gerçekten dosya eklenir; araç kullanım sınırlarını kurum Ayarlar'dan yönetir

**Durum: sürüm 2 (2026-12-30). TL onayladı: maket, plan sürüm 2, aynı araç sınırı 15 (tek seferlik istisna) ve ADR-076 eki. Tasarım kapısının ikinci bakışı bekliyor.**

## Sayfa 1 — TL için

**İstek (aynen):** "dosya ekle diyince path veriyor, dosya ekleyemiyorum. araç çağırma sınırı dinamik yönetilmli ayarlarda" · "sen araç tur sınırı ve diğer konu için geliştirmeye başla maket uygun"
**Onaylı maket:** `.claude/worktrees/_maketler/src/dosya-sinir.html` (depoda değil).

**Kabul**
1. Skill düzenleyicide dosya sürüklenip bırakılır ya da "Dosya seç" ile birden çok seçilir; yolu kendiliğinden yazılır, değiştirilebilir. "Boş dosya yaz" kalır. Satırda boyut, satır sayısı, İçerik, Değiştir ve kaldır var.
2. Metin olmayan, sayıyı ya da toplam 256 KB'ı aşan dosya, adı ve nedeni yazılarak reddedilir; uygun olanlar eklenir.
3. Yönergede adı geçen dosya ekli değilse sarı uyarı çıkar; kaydetmeyi engellemez.
4. Ayarlar › Asistanlar'da "Araç kullanım sınırları" kartı: bir cevapta toplam araç çağrısı (varsayılan 30, 5–100) ve aynı aracın çağrısı (varsayılan 6 → 15, 2–50). Aynı araç toplamı geçemez; kurum sınırsız seçemez; "Varsayılana dön" var.
5. Değişiklik sonraki mesajda geçerlidir ve denetim kaydına yazılır.

**Riskli alan:** yetki. Sınırları, bugün görev ayarlarını, kişi bütçesini ve web aramasını değiştiren izin değiştirir (varsayılan kurum sahibi); bu izni taşıyan özel roller de bu yeni hakkı alır. Güvenlik görüşü istenir. Göç ve dış API değişikliği yok.
**Kapsam dışı:** Word, PDF, resim gibi dosyalar; zip; asistanın araç turu varsayılanı.

**TL'ye tek soru (cevap: 15, istisna onaylandı, 2026-12-30):** Aynı aracın bir cevaptaki hakkını 6'dan 15'e çıkarmak, bir sınırı tek seferde en çok iki katına çıkarma kuralımızı aşıyor. Bu seferlik istisna olarak 15'e çıkaralım mı, yoksa 12'de mi kalsın?
- **Öneri: 15.** Onayladığın makette bu değer var; toplam 30 sınırı yine korur. Teklif asistanı denemesinde "Araç kullanma hakkım doldu" iletisini gördün; nedenin bu sınır olduğu ölçülmedi.
- Alternatif: 12. Kurala uyar, istisna gerekmez; yetmezse kurum kendisi yükseltir.

**Sürüm 1'e göre ne değişti:** yukarıdaki soru eklendi. Platformun kuruma verdiği değerde iki kat kuralı sürer. Toplam sınırın kesin tavan olmadığı (onaydan sonra süren işte sayaç baştan başlayabilir) belgelere yazılır. Ötekiler iş sırası ve küçük dosya kurallarıdır.
**Onaylanan iki karar:** (1) kart notu: "Her asistanın ayrıca kendi araç turu sınırı vardır (varsayılan 8). Hangisi önce dolarsa o geçerlidir. Değiştirmek için: Asistanı düzenle › Davranış › Araç turu sınırı." (2) Platformun kuruma verdiği değeri kurum değiştirebilir, son yazan geçerlidir; platform sınırsız ya da 100'ün üstünü verdiyse kurum onu kendisi geri alamaz ve satırda bu yazar.
**Makete göre küçük farklar:** dosya adındaki Türkçe harfler tireye değil karşılığına döner (`şablon.md` → `sablon.md`). "Varsayılana dön" de iki sınırın sırasını bozamaz. Platformun verdiği değer için satırda "Operatör ayarladı" rozeti ve "Sınırsız" yazısı çıkar. İzni olmayan yönetici değerleri yalnız görür.
**Adım → sahip:** sınır kuralı (platform-engineer) → servis (agent-engineer) → bağlantı ve yetki (platform-engineer) → uç testleri (agent-engineer) → varsayılan 15 (devops) → ekranlar (frontend-engineer) → E2E metni (test-engineer).
**Risk:** aynı aracın hakkı 6'dan 15'e çıkınca takılan bir asistan durmadan önce daha çok deneme yapar, jeton harcaması artabilir; toplam 30 sınırı değişmez. Toplam sınır frendir, kesin tavan değildir.

## Teknik ek

### Bugün (ölçüldü, main 2c7cb685)
- **Dosya:** `fields-parts.tsx` › `FilesField`: "Dosya ekle" yalnız `references/dosya-N.md` yollu boş satır açar. API `files: dict[str, str]`; dosya tarayıcıda metin olarak okunur, **arka uç değişmez**. `check_files` yolu, uzantıyı, NUL'u, sayıyı ve toplam baytı zaten denetler.
- **256 KB:** `skill_total_max_bytes` ön yüzde bugün okunmuyor, ama `/tenants/me` › `limits` bütün kısıtları ek alan olarak taşıyor. `TENANT_LIMITS_DEFAULT`'a satır yeter (`tenant_logo_max_bytes` emsali).
- **SKILL.md:** sunucu yalnız kökteki `SKILL.md`'yi reddeder; `references/SKILL.md` geçer. Ön yüz ayrıca engeller.
- **Sınırların uygulanışı:** `run_layers.py` › `limit_layer`, LangChain `ToolCallLimitMiddleware`. İkisinin de `BOUNDS` satırı yok; kurum bugün değiştiremez.
- **Koşu sayacı kalıcı değil:** kurulu pakette `run_tool_call_count` bir `UntrackedValue` ("never checkpointed"). Onayda duran koşu sürdürülünce sayaç baştan başlayabilir; adım 2a testle doğrular (K4).
- **İki kat kuralı:** `limits.toml` başlığı, docs/11 › Gevşetme süreci; operatörün yazmasında kod da uygular (`MAX_INCREASE_FACTOR`). Değer 0 iken iki katı da 0 olduğundan hiçbir yükseltme geçmez.
- **Okuma izni:** `TaskLimitsService.view` izin sormaz; yetkiyi yalnız `access_map.py` satırı koyar.
- **Satır bileşeni iki kopya:** `task-limits.tsx` › `LimitRow` ve `user-budget.tsx` › `BudgetRow`.

### Sorulan dört konu
| Konu | Koddan yanıt |
|---|---|
| (a) Sonraki mesajda geçerli mi | Evet. `PgTenantLimits.get` her okumada veritabanına gider, önbellek yok. Süren koşuda ana sınırlar başta okunur; alt görev açılırken toplam yeniden okunur, yeni değer orada hemen etkili olabilir |
| (b) Operatörle öncelik | Aynı satır, son yazan geçerli; `set_by` kimin yazdığını gösterir. Operatör 0 verdiyse değer "Sınırsız", kutu boş, "Kaydet" geçerli sayı yazılınca açılır. Operatör 0'dan başka sayıya doğrudan çıkamaz, önce varsayılana döner. Kurumun geri dönüşü platform varsayılanınadır; operatör değerini kurum sıfırlayamaz (403, bugünkü kural) |
| (c) Aynı araç ≤ toplam | Kurumun yazmasında ve varsayılana dönüşünde serviste, kaydedilecek değerle ötekinin etkin değeri karşılaştırılır; ikisinden biri 0 ise kural uygulanmaz. Kural yalnız bu gruptadır ve kaydetmeden önce çalışır. Operatör ya da yeni varsayılan sırayı bozarsa koşu yine güvenli: önce dolan sınır keser. Ekran değeri olduğu gibi gösterir; kurum "aynı araç"ı düşürerek ya da toplamı yükselterek düzeltir. Aynı anda iki yazma sırayı bozabilir; sonucu aynı, kilit eklenmez |
| (d) Tur sınırı | Ayrı ayar: `min(asistanın max_tool_calls, agent_max_turns)`. Asistanda 1–64, varsayılan 8; **kurum tavanı 64** (30 değil). Bir turdaki paralel çağrılar tek tur sayılır. Dolunca model araçsız bir kez daha çağrılır. Onaylanan karar 1 |

Kapsam ayrıntısı (docs/07 ve docs/11'e): toplam **kesin tavan değildir**; onaydan sonra süren koşuda sayaç baştan başlayabilir, süren paralel alt görevler anlık sayılmaz. Düzeltmesi kapsam dışı. Alt görevler toplama dahildir, alt asistan kendi hakkıyla koşar; aynı araç sayacı her alt görevde ayrıdır.

### Hazır çözüm notu
| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Bırakma alanı | `react-dropzone` (yığında yok); `upload-area.tsx`; kurulumdaki `FileDrop` (kendisi düğme, içine iki düğme giremez) | `UploadArea`'nın kutusu davranışsız `components/shared`'e taşınır, iki özellik kullanır |
| Metin okuma | `file.text()` (bozuk baytı sessizce değiştirir); `TextDecoder` | Tarayıcının `TextDecoder("utf-8", { fatal: true })`'u: UTF-8 olmayanı ayırır, BOM'u atar |
| Ayar mekanizması | Yeni servis; `/tasks/limits`'e grup eklemek (okuma izni üyede, görev ekranına karışır); `TaskLimitsService`'i yeni grupla kurmak | Sonuncusu: servis `groups` alacak biçimde yazılı, kişi bütçesi ve web araması böyle kullanıyor. İkinci kopya yok |
| Ayar satırı | Üçüncü kopya; ortak bileşen | `LimitRow` ortaklaşır, iki kopya birleşir |
| Kurum aralığı | `BOUNDS` | Tek başına yetmez: operatöre ve konsol tavanına da uygulanır, operatör 0 ve 100 üstünü hiç veremez olurdu. Katalogda yalnız kurumun yazmasında geçerli ayrı aralık (`TENANT_BOUNDS`) |

### Kararlar
| Konu | Karar |
|---|---|
| Yol | `.py .sh .js .ts .sql` → `scripts/`, ötekiler `references/`. Ad önce NFC'ye çevrilir, sonra `features/skills/schemas.ts`'teki var olan harf tablosuyla geçerli yola döner (öteki karakter tire, baştaki nokta ve tire atılır, uzantı korunarak 64 karakter). Uzantı küçük harfe çevrilir (`RUN.PY` → `run.py`): `Skill.scripts` küçük harfe bakar |
| Boş kalan ad | Ad tümüyle atılırsa (`---.md`) kullanılmayan ilk `dosya-N` verilir; var olan satırın yerine geçmez |
| Aynı ad | Var olan satırın yerine geçer, "Yeni içerikle değişti" yazar. Aynı seçimde iki dosya aynı yola düşerse ikincisi reddedilir, sessizce ezilmez |
| Denetim sırası | Okumadan önce: uzantı, `SKILL.md`, sayı, `file.size` (tek başına toplam sınırı aşan dosya hiç okunmaz). Okuduktan sonra: UTF-8, NUL, toplam boyut |
| Boyut | Sunucudaki gibi satır sonu `\n`'e ve metin NFC'ye çevrildikten sonra bayt sayılır; satırdaki boyut ve kaydederken yapılan denetim de aynı sayımı kullanır |
| Gösterim | Dosya adı ve içeriği her yerde düz metindir; HTML ya da markdown olarak çizilmez |
| Reddetme | Uzantı; UTF-8 değil ya da NUL ("UTF-8 olarak kaydedip yeniden seç"); sayı; toplam boyut; `SKILL.md` her büyüklükte harfle ("Bu dosya yönergenin kendisi; metnini Yönerge alanına yapıştır"). Nedenler `role="alert"` bölgesinde |
| Değiştir | Yol korunur, aynı denetimler. Boyut, değişen dosyanın eski hâli düşülerek hesaplanır |
| Kaydederken | Elle yazılan içerik de toplam boyuta sayılır; şema sunucuyla aynı kuralı uygular. "Boş dosya yaz" sayı dolunca pasif |
| Yönerge uyarısı | İnsanın yazdığı metinde `scripts/…` ve `references/…` yollarını arar. **Yalnız düzenleyicide görünür; modele gitmez, model çıktısı okunmaz.** `skills/<başka skill>/…` yolu uyarı vermez |
| Uçlar | `GET /tenants/me/tool-limits`, `PUT …/{key}`, `POST …/{key}/reset`. Satır: `key, value, default, min, max, editable, set_by`; gövde bugünkü `TaskLimitIn` / `TaskLimitResetIn`. Bu iki anahtar dışındaki 403, bilinmeyen 404 |
| Kurum aralığı (K2) | `LimitsService.change` içinde, yalnız `within_bounds=True` yolunda. `BOUNDS`'ta da `TENANT_BOUNDS`'ta da olmayan anahtar reddedilir (`limit_not_tenant_scoped`); bir anahtar iki listede birden bulunamaz (testli) |
| Operatörün yazması | Bugünkü gibi: tek seferde en çok iki kat; aralık uygulanmaz; 0 verebilir. 0'dan sonra yükseltme yok, önce varsayılana dönülür |
| Sıra kuralı (K3) | Yalnız bu grupta, kaydetmeden önce. Reddedilen istek değer de `limit.changed` de bırakmaz; öteki grupların davranışı değişmez |
| Ekranda sıra | Sıra bozulacaksa istek gitmez, satırda neden ve çare yazar ("önce toplamı yükselt" / "önce aynı aracın sınırını düşür"). "Varsayılana dön" için de geçerli |
| Ortak satır | Sunucudan yeni değer gelince kutu yenilenir. Bugün yalnız kişi bütçesi böyle; görev ayarlarına yeni davranıştır, taşımadan ayrı commit |
| Yetki | Yeni izin yok. Okuma (K1) `access_map.py`'de açıkça `studio.assistants.manage` ister, yazma ve varsayılana dönüş `harness.tasks.limits`. Yeni izin rol kataloğunu ve hazır rolleri büyütürdü. Yalnız sınır değiştirme izni olan özel rol kartı göremez; docs/10'a yazılır. İznin adı işini anlatsın: "Görev, bütçe ve araç sınırlarını değiştir" |
| Hata | Yeni kod yok, `limit_invalid_value`. Bugünkü Türkçesi ("sıfır ya da daha büyük olmalı") aralık hatasında yanlış: "Değer izin verilen sınırların dışında." olur; `locales/en/errors.json` ve docs/03'ün hata tablosu da ("Kısıt değeri negatif olamaz") |
| Model | Modele giden metin eklenmez (§6.1 Ç8) |

### Etki haritası
| Ad | Tüketici | Adım |
|---|---|---|
| `TENANT_BOUNDS` | `catalog.py`, `LimitsService.change`, `TaskLimitsService.view`; operatör konsolu `BOUNDS` ile aynı kalır | 1, 2a |
| `harness.tasks.limits` etiketi | `permissions.py`; `permission-labels.ts`, `locales/en/access.json` | 1, 4 |
| Yeni uçlar | `access_map.py`, `portal_api/main.py`, `wiring/tasks.py`, üretilen tipler, docs/03 | 2a, 2b, 2c |
| `limit_invalid_value` metni | `errors.ts`, `locales/en/errors.json` (4); docs/03 hata tablosu (2c) | 2c, 4 |
| `agent_calls_per_tool` 15 | `limits.toml`, docs/11; testler değeri açıkça veriyor. `evals/` aynı dosyayı okur, sonraki ölçümler 15 ile koşar; eski sonuçlarla karşılaştırılırken bilinmeli | 3 |
| `LimitRow` / `BudgetRow` | Ayarlar › Görevler, Analitik › kişi bütçesi; `task-limits.test.tsx`; kişi bütçesinin testi yok, taşımadan önce yazılır; `e2e/tasks-limits.spec.ts` metinleri aynı kalır | 4 |
| `UploadArea` | Koleksiyon yükleme, görünüm aynı | 4 |
| Ayar araması | `settings-index.ts` yeni kayıt (`studio.assistants.manage`), `settings-page.tsx` çapası ve bölüm açıklaması | 4 |
| Kalkan metin | "Betikler sandbox gelene kadar çalıştırılmaz" (tr, `locales/en/skills.json`); `studio/contract/skills.py`'deki aynı anlamdaki yorum | 1, 4 |
| "Dosya ekle" | Yalnız skill düzenleyicide değişir; sohbetteki kalır. `e2e/skills.spec.ts` "Dosya ekle" ve "İçerik" adımları kırılır | 5 |
| Belgeler | docs/03 (uçlar), docs/07 (sınırları kurum da koyar, kesin tavan değil), docs/10 (iki ekran, kartı göremeyen rol), docs/11 (aralık, varsayılan ve istisna, sınırın kapsamı) | 1, 2b, 2c, 3, 4 |

### Adımlar
1. **platform-engineer:** kurum aralığı ve denetimi, izin etiketi, skill yorumu, docs/11 (aralık, operatör kuralı). Birim: kurum 0, 1, 51 (aynı araç) ve 4, 101 (toplam) yazamaz; operatör iki kata kadar yükseltir, adım adım 100'ü aşar, 0 verebilir; 0'dan sonra yükseltme reddedilir, varsayılana dönünce yine yükseltilir; iki listede olmayan anahtar reddedilir; listeler kesişmez; varsayılanlar aralıkta ve sıralı.
2. Üç commit; her biri tek sahibin dosyaları, istisna gerekmez:
   - **2a agent-engineer:** grup, sıra kuralı, servis testleri, bağlama (`wiring/tasks.py`), ayrı router dosyası. Router `main.py`'ye bağlanmaz, uç henüz açılmaz. Onaydan sonra süren koşuda sayacın davranışını ölçen test (K4).
   - **2b platform-engineer:** `main.py`, `access_map.py` (aynı commit: `test_access_map.py` tam eşitlik ister), üretilen tipler `Bağlı dosya:` satırıyla; docs/11'e K4 sonucu ve şu anlamda tek cümle: operatörün elinde bu iki sınırdan ayrı olarak model geçidinin dakikalık sınırları (`team_tpm`, `team_rpm`), eşzamanlı koşu sınırı (`agent_concurrency`), tur tavanı (`agent_max_turns`) ve koşu jeton bütçesi (`run_token_budget`; varsayılan kapalı, dolunca yalnız yeni alt görevi durdurur) vardır.
   - **2c agent-engineer:** API testleri, docs/03 (uçlar, hata metni), docs/07.
3. **devops:** `limits.toml` 6 → 15 ve docs/11'de satırın değeri ile istisna notu. TL'nin cevabı ve ADR-076 eki commit'lenmeden başlamaz; cevap 12 ise değer 12 olur, istisna cümleleri düşer. Yeni anahtar yok; yine de değer açılışta okunduğundan bütün uygulama servisleri yeniden kurulur.
4. **frontend-engineer:** ayrı commit'ler: (a) `user-budget.tsx`'in bugünkü davranışını ölçen test; (b) davranışsız taşıma: ortak satır ve bırakma alanı; (c) ortak satır sunucudan gelen değerle kutuyu yeniler; (d) skill dosyaları; (e) araç sınırları kartı, arama kaydı, çeviriler, docs/10.
5. **test-engineer:** `e2e/skills.spec.ts` yeni metinlere uyar. E2E koşulmaz.

`security` görüşü: 1 ve 2 (tasarım: ŞARTLI UYGUN, veto yok; koşullar K1–K5 yukarıda ve Doğrulama'da; teslimde yeniden). `public-api-engineer`: gerekmez, uçlar yalnız portal. `ai-quality`: gerekmez, set, eşik ve şablon değişmez.

**ADR-076 eki (taslak; TL onayıyla adım 1'den önce ayrı commit):**
> **Ek — kurumun araç sınırları (DYS, 2026-12-30).** Kurum sahibi `agent_tool_calls_per_run` (5–100) ve `agent_calls_per_tool` (2–50) değerlerini Ayarlar › Asistanlar'dan değiştirir; mekanizma ve izin görev ayarlarınınkiyle aynı. Fark: aralık yalnız kurumun yazmasında geçerlidir (`TENANT_BOUNDS`); operatör 0 (sınırsız) ve daha büyük değer verebilir, iki kat kuralı operatörde sürer. Kurum aynı aracın sınırını toplamın üstüne çıkaramaz. Toplam, kesin tavan değildir: koşu sayacı kalıcı tutulmaz ve süren paralel alt görevler anlık sayılmaz.
>
> Varsayılan `agent_calls_per_tool` 6 → 15. Bu, "tek seferde en çok iki kat" kuralının (docs/11 › Gevşetme süreci) TL onaylı, tek seferlik istisnasıdır. Dayanak: 6 hakkı teklif asistanı denemesinde yetmedi (TL gözlemi, 2026-12-30: "Araç kullanma hakkım doldu"); nedenin bu sınır olduğu ölçülmedi. Geri dönüş: 15 ile asistanların aynı aracı sonuç almadan art arda çağırdığı ya da jeton harcamasının bu yüzden arttığı görülürse varsayılan 6'ya döner; kurumların kendi yazdığı değerler değişmez.

**docs/11 istisna notu (taslak, adım 3):**
> `agent_calls_per_tool` 6 → 15, iki kat kuralının TL onaylı, tek seferlik istisnasıdır; dayanak ve geri dönüş koşulu ADR-076 ekindedir (DYS, 2026-12-30).

### Doğrulama
- **API sözleşmesi:** okuma ve yazma yetkisi ayrı ayrı (`studio.assistants.manage` olmayan okuyamaz, üye ve yalnız sınır izni olan rol dahil); aralık; sıra kuralı (yazma, varsayılana dönüş, biri 0 iken); `set_by`; operatör değerini sıfırlama 403; `limit.changed` kaydı; reddedilen istekten sonra değer ve kayıt değişmemiş; öteki gruplarda sıra kuralı yok, bugünkü testleri aynen geçer; başka kurumun değeri değişmez; `/tasks/limits` ve `/usage/limits` bu anahtarları kabul etmez.
- **Koşu:** aynı servis örneğiyle iki koşu arasında değişen sınır ikincide uygulanır. Onayda durup sürdürülen koşuda sayaç (K4): sonuç ne çıkarsa docs/07 ve docs/11'e o yazılır.
- **Dosya (vitest):** çoklu seçim ve bırakma; yol üretimi; aynı ad; aynı yola düşen iki ad; NFD yazılmış Türkçe ad; boş kalan ad; büyük harfli uzantı; sınırı tek başına aşan dosyanın içeriği okunmaz; CRLF'li ve NFD'li dosyanın boyutu sunucununkiyle aynı; HTML içeren ad ve içerik düz metin; windows-1254, NUL, resim, `SKILL.md`; 11. dosya; toplam boyut (tam sınır geçer, bir bayt fazlası geçmez); karışık seçimde uygun olanlar eklenir; Değiştir; kapalı satırın içeriği kaydedilir; uyarının çıkması, kaybolması ve kaydı engellememesi.
- **Kart (vitest):** dört durum; aralık iletisi; sıra iletisi istek gitmeden, iki yönde ve varsayılana dönüşte; sunucudan yeni değer gelince kutu yenilenir; iki rozet; "Sınırsız"; salt okunur görünüm; aramada çıkma. Görev ayarları testi ve kişi bütçesinin taşımadan önce yazılan testi taşımadan sonra aynen geçer.
- **Tarayıcı:** iki ekran açık / koyu, geniş / telefon, yalnız klavye. Sonda tek tam koşu ve teslim kapısı. Kalite ölçümü yok.

### İzleme
| İstek | Madde |
|---|---|
| "dosya ekle diyince path veriyor, dosya ekleyemiyorum" | Kabul 1–3 |
| "araç çağırma sınırı dinamik yönetilmli ayarlarda" | Kabul 4, 5 |
| "araç tur sınırı" | Onaylanan karar 1 |
| Tasarım kapısı bulgu 1, 2 | TL'ye tek soru ve ADR-076 eki; adım 2a–2c |
| Denetmenin küçük eksikleri | Kararlar, adım 1 ve 4, Doğrulama |
| Security K1–K5 | Kararlar (Yetki; Kurum aralığı; Sıra kuralı; Denetim sırası ve Gösterim), "Sorulan dört konu" altı (K4), Doğrulama |
