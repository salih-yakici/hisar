# DYS — Skill'e gerçekten dosya eklenir; araç kullanım sınırlarını kurum Ayarlar'dan yönetir

**Durum: sürüm 1 (2026-12-30). Maketi TL onayladı ("maket uygun"). Planı, iki sorunun önerilerini ve ADR-076 ekini TL onayladı ("onaylıyorum", 2026-12-30). Tasarım kapısı bekliyor.**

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

**TL'ye sorular (ikisinde de öneri onaylandı, 2026-12-30)**
1. **Karttaki tur notu değişsin mi?** Her asistanın ayrıca kendi "Araç turu sınırı" var (varsayılan 8). Toplamı 100 yapsan da 8 turluk asistan 8 turda durur (bir turda birden çok araç çağırabilir). Maketteki not bunu yalnız "daraltmak için" diye anlatıyor, yanıltır.
   - **Öneri:** not şu olsun: "Her asistanın ayrıca kendi araç turu sınırı vardır (varsayılan 8). Hangisi önce dolarsa o geçerlidir. Değiştirmek için: Asistanı düzenle › Davranış › Araç turu sınırı."
   - Alternatif: maketteki not aynen kalsın.
2. **Platformun (operatörün) kuruma özel verdiği değeri kurum değiştirebilsin mi?**
   - **Öneri:** evet, görev ayarlarındaki gibi son yazan geçerli. Platform sınırsız ya da 100'ün üstünü verdiyse kurum onu değiştirebilir ama kendisi geri alamaz; satırda bu yazar.
   - Alternatif: platform değer verdiyse satır kurumda salt okunur olsun.

**Makete göre küçük farklar:** dosya adındaki Türkçe harfler tireye değil karşılığına döner (`şablon.md` → `sablon.md`). "Varsayılana dön" de iki sınırın sırasını bozamaz. Platformun verdiği değer için satırda "Operatör ayarladı" rozeti ve "Sınırsız" yazısı çıkar. İzni olmayan yönetici değerleri yalnız görür.
**Adım → sahip:** sınır kuralı (platform-engineer) → uçlar (agent-engineer) → varsayılan 15 (devops) → ekranlar (frontend-engineer) → E2E metni (test-engineer).
**Risk:** aynı aracın hakkı 6'dan 15'e çıkınca takılan bir asistan durmadan önce daha çok deneme yapar, jeton harcaması artabilir; toplam 30 sınırı değişmez.

## Teknik ek

### Bugün (ölçüldü, main 2c7cb685)
- **Dosya:** `fields-parts.tsx` › `FilesField`: "Dosya ekle" yalnız `references/dosya-N.md` yollu boş satır açar. API `files: dict[str, str]`; dosya tarayıcıda metin olarak okunur, **arka uç değişmez**. `check_files` yolu, uzantıyı, NUL'u, sayıyı ve toplam baytı zaten denetler.
- **256 KB:** `skill_total_max_bytes` ön yüzde bugün okunmuyor, ama `/tenants/me` › `limits` bütün kısıtları ek alan olarak taşıyor. `TENANT_LIMITS_DEFAULT`'a satır yeter (`tenant_logo_max_bytes` emsali).
- **SKILL.md:** sunucu yalnız kökteki `SKILL.md`'yi reddeder; `references/SKILL.md` geçer. Ön yüz ayrıca engeller.
- **Sınırların uygulanışı:** `run_layers.py` › `limit_layer`, LangChain `ToolCallLimitMiddleware`. İkisinin de `BOUNDS` satırı yok; kurum bugün değiştiremez.
- **Satır bileşeni iki kopya:** `task-limits.tsx` › `LimitRow` ve `user-budget.tsx` › `BudgetRow`.

### Sorulan dört konu
| Konu | Koddan yanıt |
|---|---|
| (a) Sonraki mesajda geçerli mi | Evet. `PgTenantLimits.get` her okumada veritabanına gider, önbellek yok. Süren koşuda ana sınırlar başta okunur; alt görev açılırken toplam yeniden okunur, yeni değer orada hemen etkili olabilir |
| (b) Operatörle öncelik | Aynı satır, son yazan geçerli; `set_by` kimin yazdığını gösterir. Operatör 0 verdiyse değer "Sınırsız", kutu boş, "Kaydet" geçerli sayı yazılınca açılır. Kurumun geri dönüşü platform varsayılanınadır; operatör değerini kurum sıfırlayamaz (403, bugünkü kural) |
| (c) Aynı araç ≤ toplam | Kurumun yazmasında ve varsayılana dönüşünde serviste, kaydedilecek değerle ötekinin etkin değeri karşılaştırılır; ikisinden biri 0 ise kural uygulanmaz. Operatör ya da yeni varsayılan sırayı bozarsa koşu yine güvenli: önce dolan sınır keser. Ekran değeri olduğu gibi gösterir; kurum "aynı araç"ı düşürerek ya da toplamı yükselterek düzeltir. Aynı anda iki yazma sırayı bozabilir; sonucu aynı, kilit eklenmez |
| (d) Tur sınırı | Ayrı ayar: `min(asistanın max_tool_calls, agent_max_turns)`. Asistanda 1–64, varsayılan 8; **kurum tavanı 64** (30 değil). Bir turdaki paralel çağrılar tek tur sayılır. Dolunca model araçsız bir kez daha çağrılır. Soru 1 |

Kapsam ayrıntısı (docs/11'e): alt görevler toplama dahildir, alt asistan kendi hakkıyla koşar; aynı araç sayacı her alt görevde ayrıdır.

### Hazır çözüm notu
| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Bırakma alanı | `react-dropzone` (yığında yok); `upload-area.tsx`; kurulumdaki `FileDrop` (kendisi düğme, içine iki düğme giremez) | `UploadArea`'nın kutusu davranışsız `components/shared`'e taşınır, iki özellik kullanır |
| Metin okuma | `file.text()` (bozuk baytı sessizce değiştirir); `TextDecoder` | Tarayıcının `TextDecoder("utf-8", { fatal: true })`'u: UTF-8 olmayanı ayırır, BOM'u atar |
| Ayar mekanizması | Yeni servis; `/tasks/limits`'e grup eklemek (okuma izni üyede, görev ekranına karışır); `TaskLimitsService`'i yeni grupla kurmak | Sonuncusu: servis `groups` alacak biçimde yazılı, kişi bütçesi ve web araması böyle kullanıyor. İkinci kopya yok |
| Ayar satırı | Üçüncü kopya; ortak bileşen | `LimitRow` ortaklaşır, iki kopya birleşir |
| Kurum aralığı | `BOUNDS` | Tek başına yetmez: operatöre ve konsol tavanına da uygulanır, operatör 0 ve 100 üstünü veremez olurdu. Katalogda yalnız kurumun yazmasında geçerli ayrı aralık (`TENANT_BOUNDS`) |

### Kararlar
| Konu | Karar |
|---|---|
| Yol | `.py .sh .js .ts .sql` → `scripts/`, ötekiler `references/`. Ad geçerli yola çevrilir (Türkçe harf karşılığı, öteki karakter tire, baştaki nokta ve tire atılır, uzantı korunarak 64 karakter) |
| Aynı ad | Var olan satırın yerine geçer, "Yeni içerikle değişti" yazar. Aynı seçimde iki dosya aynı yola düşerse ikincisi reddedilir, sessizce ezilmez |
| Reddetme | Uzantı; UTF-8 değil ya da NUL ("UTF-8 olarak kaydedip yeniden seç"); sayı; toplam boyut; `SKILL.md` her büyüklükte harfle ("Bu dosya yönergenin kendisi; metnini Yönerge alanına yapıştır"). Nedenler `role="alert"` bölgesinde |
| Değiştir | Yol korunur, aynı denetimler. Boyut, değişen dosyanın eski hâli düşülerek hesaplanır |
| Kaydederken | Elle yazılan içerik de toplam boyuta sayılır; şema sunucuyla aynı kuralı uygular. "Boş dosya yaz" sayı dolunca pasif |
| Yönerge uyarısı | İnsanın yazdığı metinde `scripts/…` ve `references/…` yollarını arar. **Yalnız düzenleyicide görünür; modele gitmez, model çıktısı okunmaz.** `skills/<başka skill>/…` yolu uyarı vermez |
| Uçlar | `GET /tenants/me/tool-limits`, `PUT …/{key}`, `POST …/{key}/reset`. Satır: `key, value, default, min, max, editable, set_by`; gövde bugünkü `TaskLimitIn` / `TaskLimitResetIn`. Bu iki anahtar dışındaki 403, bilinmeyen 404 |
| Yetki | Yeni izin yok. Okuma `studio.assistants.manage` (aynı bölümdeki kartlar gibi), yazma `harness.tasks.limits`. Yeni izin rol kataloğunu ve hazır rolleri büyütürdü. İznin adı işini anlatsın: "Görev, bütçe ve araç sınırlarını değiştir" |
| Hata | Yeni kod yok, `limit_invalid_value`. Bugünkü Türkçesi ("sıfır ya da daha büyük olmalı") aralık hatasında yanlış: "Değer izin verilen sınırların dışında." olur |
| Model | Modele giden metin eklenmez (§6.1 Ç8) |

### Etki haritası
| Ad | Tüketici | Adım |
|---|---|---|
| `TENANT_BOUNDS` | `catalog.py`, `LimitsService.change`, `TaskLimitsService.view`; operatör konsolu `BOUNDS` ile aynı kalır | 1, 2 |
| `harness.tasks.limits` etiketi | `permissions.py`; `permission-labels.ts`, `locales/en/access.json` | 1, 4 |
| Yeni uçlar | `access_map.py`, `portal_api/main.py`, `wiring/tasks.py`, üretilen tipler, docs/03 | 2 |
| `agent_calls_per_tool` 15 | `limits.toml`, docs/11; testler değeri açıkça veriyor. `evals/` aynı dosyayı okur, sonraki ölçümler 15 ile koşar; eski sonuçlarla karşılaştırılırken bilinmeli | 1, 3 |
| `LimitRow` / `BudgetRow` | Ayarlar › Görevler, Analitik › kişi bütçesi; `task-limits.test.tsx`; `e2e/tasks-limits.spec.ts` metinleri aynı kalır | 4 |
| `UploadArea` | Koleksiyon yükleme, görünüm aynı | 4 |
| Ayar araması | `settings-index.ts` yeni kayıt (`studio.assistants.manage`), `settings-page.tsx` çapası ve bölüm açıklaması | 4 |
| Kalkan metin | "Betikler sandbox gelene kadar çalıştırılmaz" (tr, `locales/en/skills.json`); `studio/contract/skills.py`'deki aynı anlamdaki yorum | 1, 4 |
| "Dosya ekle" | Yalnız skill düzenleyicide değişir; sohbetteki kalır. `e2e/skills.spec.ts` "Dosya ekle" ve "İçerik" adımları kırılır | 5 |
| Belgeler | docs/03 (uçlar), docs/07 (sınırları kurum da koyar), docs/10 (iki ekran), docs/11 (aralık, varsayılan) | 1, 2, 4 |

### Adımlar
1. **platform-engineer:** kurum aralığı ve denetimi, izin etiketi, skill yorumu, docs/11. Birim: kurum 0 / 4 / 101 yazamaz; operatör 0 ve 100 üstünü verebilir; varsayılanlar aralıkta ve sıralı.
2. **agent-engineer:** grup, sıra kuralı, üç uç, docs/03 ve docs/07; üretilen tipler `Bağlı dosya:` satırıyla. `access_map.py` ve `main.py` platform-engineer'ındır ve uçla aynı commit'te olmak zorundadır (`test_access_map.py`); kapalı listede yok, bu yüzden bu adımı **platform-engineer tamamlayıp commit'ler**, agent-engineer kendi dosyalarını çalışma ağacında hazır bırakır.
3. **devops:** `limits.toml` 6 → 15. Yeni anahtar yok; yine de değer açılışta okunduğundan bütün uygulama servisleri yeniden kurulur.
4. **frontend-engineer:** (a) davranışsız taşıma: ortak satır ve bırakma alanı; (b) skill dosyaları; (c) araç sınırları kartı, arama kaydı, çeviriler, docs/10.
5. **test-engineer:** `e2e/skills.spec.ts` yeni metinlere uyar. E2E koşulmaz.

`security` görüşü: 1 ve 2 (tasarım ve teslim). `public-api-engineer`: gerekmez, uçlar yalnız portal. `ai-quality`: gerekmez, set, eşik ve şablon değişmez. 

**ADR-076 eki (taslak; TL onayıyla adım 1'den önce ayrı commit):**
> **Ek — kurumun araç sınırları (DYS, 2026-12-30).** Kurum sahibi `agent_tool_calls_per_run` (5–100) ve `agent_calls_per_tool` (2–50) değerlerini Ayarlar › Asistanlar'dan değiştirir; mekanizma ve izin görev ayarlarınınkiyle aynı. Fark: aralık yalnız kurumun yazmasında geçerlidir (`TENANT_BOUNDS`); operatör 0 (sınırsız) ve daha büyük değer verebilir. Kurum aynı aracın sınırını toplamın üstüne çıkaramaz.

### Doğrulama
- **API sözleşmesi:** okuma ve yazma yetkisi ayrı ayrı; aralık; sıra kuralı (yazma, varsayılana dönüş, biri 0 iken); `set_by`; operatör değerini sıfırlama 403; `limit.changed` kaydı; başka kurumun değeri değişmez; `/tasks/limits` ve `/usage/limits` bu anahtarları kabul etmez.
- **Koşu:** aynı servis örneğiyle iki koşu arasında değişen sınır ikincide uygulanır.
- **Dosya (vitest):** çoklu seçim ve bırakma; yol üretimi; aynı ad; aynı yola düşen iki ad; windows-1254, NUL, resim, `SKILL.md`; 11. dosya; toplam boyut (tam sınır geçer, bir bayt fazlası geçmez); karışık seçimde uygun olanlar eklenir; Değiştir; kapalı satırın içeriği kaydedilir; uyarının çıkması, kaybolması ve kaydı engellememesi.
- **Kart (vitest):** dört durum; aralık ve sıra iletileri; iki rozet; "Sınırsız"; salt okunur görünüm; aramada çıkma. Görev ayarları ve kişi bütçesi testleri aynen geçer.
- **Tarayıcı:** iki ekran açık / koyu, geniş / telefon, yalnız klavye. Sonda tek tam koşu ve teslim kapısı. Kalite ölçümü yok.

### İzleme
| İstek | Madde |
|---|---|
| "dosya ekle diyince path veriyor, dosya ekleyemiyorum" | Kabul 1–3 |
| "araç çağırma sınırı dinamik yönetilmli ayarlarda" | Kabul 4, 5 |
| "araç tur sınırı" | Soru 1 |
