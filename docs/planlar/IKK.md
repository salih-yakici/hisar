# IKK — Kurumun ilk kurulumu: asistana ad ve kimlik

**Durum: sürüm 1 (2026-12-29); maket onaylı ("Güzel onaylıyorum"). Plan TL onaylı (2026-12-29, "Uygundur"); tasarım kapısı bekliyor.**

## Sayfa 1 — TL için

**Amaç:** Yeni kurum portala ilk girdiğinde asistanının adını ve kimliğini kendisi yazar. Kod kimlik yazmaz; metin kurumun talimat alanında durur ve oradan değişir.

**Kabul**
1. Yeni kurumun yöneticisi ilk girişte maketteki açılışı ve dört adımı görür. Ad ve kimlik zorunlu; üslup, görünüm ve belgeler geçilebilir. Bitince küre kapanır, Sohbet "Merhaba, ben <ad>" ile açılır.
2. Kurulum bitene kadar öteki üyeler "Kurulum tamamlanmadı" ekranını görür; bitince ekran kendiliğinden Sohbet'e geçer.
3. Var olan kurumlar kilitlenmez. Yalnız talimatı boş ya da bizim hazır metnimizle aynı olan kurumun yöneticisi Genel bakış'ta hatırlatmayı görür. "Sonra" o oturumda gizler. Talimatını kendi yazmış kurum uyarılmaz.
4. Verilen ad ve simge sohbette, geçmişte ve analitikte görünür. Ad verilmemiş kurumda bugünkü "Genel asistan" kalır. Logo menünün üstünde görünür.
5. Formdaki kimlik ve üslup cümleleri öneridir. Ekranda ne yazıyorsa talimata o yazılır; sunucu cümle eklemez.
6. Yarıda kalırsa yüklenen logo ve belgeler durur, yazılanlar aynı sekmede korunur. İki yönetici birlikte doldurursa ilk bitirenin yazdığı geçerlidir; ikinciye bu söylenir.
7. Karşılama sayfası aynı görünür. Hareketi azalt açıksa geçişler sadeleşir.

**Bilmen gerekenler**
- Yeni kurumda yönetici de kurulumu bitirmeden portalın öteki sayfalarına giremez (makette çıkış yalnız "Çıkış yap").
- Kilit yalnız portal ekranındadır, güvenlik sınırı değildir. API, gömülü sohbet ve sesli görüşme değişmez.
- Belgeler "Kurum belgeleri" koleksiyonuna yazılır: kurumdaki herkes cevap alır, dış API'ye kapalıdır.
- Makete eklenen: yükleme ilerlemesi ve hatası, belgelerin koleksiyon adı, "başka bir yönetici bitirdi" iletisi.

**Riskli alanlar:** veri (göç), yetki (yeni uçlar), görsel yükleme (`security`), öneri cümleleri (`ai-quality`). Dış API: yok. **Kapsam dışı:** Doküman asistanının adı, "Başlarken" kartının içeriği, E2E koşusu.

**Soru 1 — Ayarlar için ayrı küçük maket getireyim mi? Karar: evet (öneri, TL onayı 2026-12-29).** Maket "sonra Ayarlar'dan değiştirebilirsin" diyor ama ad, simge ve logo alanlarının Ayarlar'daki yeri çizilmedi. Öneri: evet; öteki adımlar beklemez, yalnız adım 6 bekler. Alternatif: var olan ayar bileşenleriyle maketsiz.

**Adımlar:** 1 kayıt, göç ve uçlar → 2 adın sunucuda görünmesi (platform-engineer) → 3 küre ortak bileşene → 4 ad, simge ve logo ekranlarda → 5 kurulum, kilit, hatırlatma → 6 Ayarlar alanları (frontend-engineer) → 7 E2E metni (test-engineer).

## Teknik ek

### Bugün (ölçüldü, 0cf66305)
- **Ayar:** `tenant_general_assistant` (studio). Satır yoksa `GeneralAssistantSettings` varsayılanı; ad, simge, kurulum işareti yok. `GET /tenants/me/general-assistant` `chat.use`, `PUT` ve `/collections` `studio.assistants.manage` ister. `GET /tenants/me` her üyeye açıktır ve genel asistanın açık olup olmadığını zaten okur.
- **Yükleme emsali:** asistan avatarı nesne deposunda değil, `assistant_avatars` tablosundadır (WebP, en çok 64 KB, ETag'li uç). `hisar_core.images.clean_image` oranı koruyarak temizler, bomba ve meta veri denetimi içindedir. docgen logosu PNG'dir ve ayrı serviste durur.
- **Giriş:** `/onboarding` başvuru ekranıdır (`EntryPage`); etkin kurum `_app` rotasına düşer. Üye `routes/_app/index.tsx`'te Sohbet'e yönlenir.
- **Yönetici:** başvuran kişi `Role.OWNER` olur, onayda `rol:owner` alır; son sahip çıkarılamaz (`last_owner` 409). Bu yüzden ilk kullanıcı her zaman yetkilidir ve kurum portaldan yöneticisiz kalamaz.
- **Koleksiyon:** `allowed_groups` boşsa kurumdaki herkes kullanır; `api_access` varsayılanı kapalı; ad kurumda tekildir (`collection_name_taken`); sınır `collections_per_tenant`.
- **Göç başı:** 0137 (dosya sırasından; `alembic heads` adım 1'de koşulur).

### Hazır çözüm notu (§6)
| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Logo saklama | `assistant_avatars` deseni; MinIO (sohbet resmi); docgen şablon logosu | Tablo deseni: tek küçük görsel, kurumla birlikte silinir, süpürücü gerekmez. docgen ayrı servis ve kapatılabilir |
| Görsel temizleme | `clean_image`; `normalize_avatar` | `clean_image`. Avatar yolu kare kırpar, yatay logoyu bozar |
| Simge | 40 hazır avatar, `clean_preset`, `AssistantAvatar` | Aynen; maketteki dört simge listede var (`spark-navy`, `orbit-teal`, `cpu-purple`, `network-graphite`) |
| Belge yükleme | `UploadArea`, `useUploadDocument`, `/collections/{id}/documents` | Yükleme sırası `UploadArea`'dan ortak hook'a çıkar (davranışsız), iki ekran onu kullanır |
| Form, taslak, yoklama, geçiş | react-hook-form + zod, `lib/session-state`, TanStack Query `POLL`, `motion` / CSS | Yığında var; yeni bağımlılık yok |

### Veri ve göç
| Yer | Alan |
|---|---|
| `tenant_general_assistant` (studio, 0138) | `name text NULL` (1–40), `avatar text NULL` (yalnız `preset:`), `setup_state text NOT NULL DEFAULT 'pending'` (`pending`, `reminder`, `done`; sözleşmede `GeneralSetupState`) |
| `tenant_logos` (platform, 0139, yeni) | `tenant_id` PK → `tenants` CASCADE, `image bytea` (≤ 64 KB), `sha256`, `updated_at`; RLS + FORCE, `hisar_ro` kapalı |
| `infra/limits.toml` | `tenant_logo_max_bytes = 2097152` (önerilen varsayılan) |

- **Satır yoksa `pending`:** yeni kurum hiçbir kayıt açılmadan kurulumu görür.
- **Var olan kurum (`active`, `suspended`):** göç bir kez işaretler. Talimat boşsa ya da 0137'nin metniyle birebir aynıysa `reminder`, değilse `done`. Satırı olmayana, hazır metinle ve `reminder` işaretli satır açılır; yoksa kilitlenirdi. Bu saklanan değerin eşitliğidir, kalıp araması değildir; sonra yalnız işaret okunur.
- Onay bekleyen ya da kurulan kurum `pending` kalır. FORCE RLS için 0137'deki `NO FORCE` düzeni, `tenants` okuması dahil. Geri alma sütunları ve tabloyu kaldırır; açılan satırlar varsayılanla aynı olduğundan kalır.
- Kendi metninde kimlik yazmayan kurum (ör. yalnız "Resmi yaz.") da `done` olur: metni yorumlamayız.

### Sözleşme (portal içi, dış API değil)
| Uç | İzin | Not |
|---|---|---|
| `GET /tenants/me` | bugünkü (her üye) | yeni isteğe bağlı alanlar: `setup_state`, `general_assistant_name`, `general_assistant_avatar`, `logo` (sürüm) |
| `GET`, `PUT /tenants/me/general-assistant` | bugünkü | `name`, `avatar`; gönderilmeyen değişmez |
| `POST /tenants/me/general-assistant/setup` | `studio.assistants.manage` | `name`, `instructions` zorunlu ve boş olamaz, `avatar` isteğe bağlı. Tek yazımda kaydeder ve `done` yapar; zaten `done` ise 409 `general_setup_done` |
| `PUT`, `DELETE /tenants/me/logo` | `platform.settings.manage` | PNG, JPEG, WebP; SVG yok. 422 `tenant_logo_invalid`, 413 `payload_too_large` |
| `GET /tenants/me/logo.webp` | `chat.use` | ETag, `private`, `nosniff`. İzinsiz uç yalnız kimlik uçlarıdır (`test_access_map.py`), liste genişlemez; `chat.use` taşımayan özel rol Fabreon işaretini görür |

Yeni çıkış alanları varsayılansız `T | None = None` (ön yüz derlemesi kırılmaz). Denetim kaydında ad ve metin yazılmaz, yalnız durum.

### Kararlar
| Konu | Karar |
|---|---|
| Öneri cümleleri nerede | Yalnız ön yüz çevirisinde; form alanını doldurur. Ekrandaki son metin tek `instructions` olarak gider. Arka uçta kimlik ya da üslup sabiti yok, modele ek not yok (ADR-111) |
| `GENERAL_DEFAULT_INSTRUCTIONS` | Kalır ve değişmez. Üslup geçilirse ön yüz `GET`'ten gelen mevcut talimatı kimlik cümlesinin ardına koyar; "uydurma" cümlesi kaybolmaz, metnin ikinci kopyası oluşmaz |
| Ad modele gider mi | Koddan gitmez; yalnız kimlik cümlesinde yazıyorsa gider. Ayarlar'daki yardım metni: ad değişince talimattakini de değiştir |
| Kim doldurur | `studio.assistants.manage`, `platform.settings.manage` ve `knowledge.collections.manage` üçü de olan (sahip ve yönetici). Rol adına bakılmaz; eksik izinli özel rol bekleme ekranını görür |
| Kilit | Yeni `/setup` rotası; `_app` `beforeLoad` `pending` ise oraya yönlendirir, `done` ise `/setup` ana sayfaya döner. `/onboarding` değişmez. Durum okunamazsa kilitlenmez. Bekleme ekranı `POLL` ile yoklar |
| Sunucuda kilit | Yok: korunacak veri yok, API ve otomasyon kırılırdı |
| Hatırlatma | `reminder`, genel asistan açık ve üç izin varken; Genel bakış'ın en üstünde. "Sonra" sekme belleğinde. Yönetici Ayarlar'da talimatı ya da adı değiştirirse işaret `done` olur: elle yazılan metnin üstüne sihirbaz yazmaz |
| Aynı anda iki yönetici | Koşullu tek yazım (`setup_state <> 'done'`). İkinci 409 alır, metni yazılmaz, ileti görüp portala geçer |
| Yarıda bırakma | Ad, metinler ve simge `lib/session-state`'te. Logo seçilince yüklenir. Belge seçilince koleksiyon açılır ve genel sohbete hemen bağlanır |
| Hangi koleksiyon | Genel sohbete bağlı, herkese açık ve arşivde olmayan ilk koleksiyon; yoksa "Kurum belgeleri" açılır ve var olan bağlara eklenir. Ad doluysa sonuna sayı. Yeniden girişte ve ikinci yöneticide ikinci koleksiyon açılmaz |
| Yükleme ve bitirme | "Kurulumu bitir" süren yüklemeyi bekler, işlenmesini beklemez. Hatalı dosya satırında görünür ve bitirmeyi engellemez. "Kaldır" belgeyi Silinenler'e taşır |
| "Başlarken" kartı | Kalır; hatırlatma üstünde durur. Belge yüklendiyse koleksiyon adımı hazır belge olunca kendiliğinden tamamlanır |
| Küre | `components/shared/`'e aynı işaretleme ve CSS sınıflarıyla taşınır; karşılamaya özgü yer ve ölçü kuralları yerinde kalır |

### Öneri metinleri (harfiyen maketten; tür: davranış, kurumun talimat alanında)
Ç8: güçlü modelde de gerekir, kurumun kimliğini model bilemez; kod metne bakmaz, model değişse aynı davranır.
```text
Kimlik:       Sen {{kurum}} kurumunun asistanısın, adın {{ad}}. Çalışanlara günlük işlerinde yardım edersin.
Resmî:        Resmî bir dil kullan, tam cümlelerle yaz.
Kısa ve net:  Kısa ve net cevap ver, önce sonucu söyle.
Samimi:       Samimi ve sade bir dil kullan.
Üslubun ardı: Kullanıcının dilinde cevap ver. Bilmediğin bilgiyi uydurma; emin olmadığın yerde bunu söyle.
```

### Etki haritası (§10)
| Tüketici | Etki | Adım |
|---|---|---|
| `GENERAL_NAME`: `portal_api/api/conversations/conversations.py` | geçmişte kurumun adı, yoksa sabit | 2 |
| `BUILTIN_NAMES`, `name_of`: `assistant_health(_service)`, `usage_service`, `assistant_insights_service`, `run_trace_service`, `usage_patterns`, `value_service` | portal görünümlerinde kurumun adı | 2 |
| `ops_api/views/health.py` | operatör ekranında "Genel asistan" kalır | — |
| `chat-surface.tsx`, `target-picker.tsx`, `target-chat.tsx` ("yazıyor…"), `chat-home.tsx` (karşılama), sesli görüşme başlığı | ad ve simge `/tenants/me`'den | 4 |
| `calls-page.tsx`, `lib/builtin-assistants.ts` ve kullananları (`analytics-page`, `calls-list-page`, `analytics_.calls.$callId`, `analytics_.runs.index`) | süzgeç ve ayrıntıda ad | 4 |
| `AppShell` başlığı | logo varsa logo ve kurum adı, altında Fabreon; yoksa bugünkü. Operatör konsolu aynı | 4 |
| Ayar kartı başlığı, `settings-index.ts`, `quick-actions.tsx`, `errors.ts` "kapalı" iletisi | özelliğin adı olarak kalır | — |
| `BUILTIN` simgesi (`avatar.py`, `avatar-presets.json`) | varsayılan olarak kalır | — |
| `harness/domain/assistant.py` `name` | değişmez; ortak bellek kaydındaki asistan adı "Genel asistan" kalır | — |
| `security-section.tsx`, `security-orbit.css`, `landing-sections.test.tsx` | küre ortak bileşenden | 3 |
| `overview-page.tsx`, `_app.tsx`, `upload-area.tsx` | hatırlatma, yönlendirme, ortak yükleme hook'u | 5 |
| `tests/fixtures/db.py` `TENANT_TABLES`, `test_ro_grants.py`, `test_general_assistant.py`, `test_access_map.py` | yeni tablo, sütun ve uçlar | 1 |
| `frontend/e2e/journey.setup.ts` | onaydan sonra Panel yerine kurulum gelir | 7 |
| Asistan altın seti, `evals/` | kurulumu okumaz, değişmez | — |

### Adımlar
| # | Sahip | İş | Test (§9) |
|---|---|---|---|
| 1 | platform-engineer (danışılan `security`, `test-engineer`; `limits.toml` devops) | 0138, 0139, sözleşmeler, servisler, uçlar, erişim haritası, `gen:api`; docs/02, 03, 11 | Göç: dört kurum hâli ve geri alma. Sözleşme ve API: izin, kiracı ayrımı, 409 yarışı, `reminder` → `done`, görsel redleri (SVG, bozuk, büyük, bomba) |
| 2 | platform-engineer | Adın sohbet geçmişi ve analitikte görünmesi | API: adlı ve adsız kurum |
| 3 | frontend-engineer | Küre taşınır (davranışsız, ayrı commit) | Karşılama testi; önce / sonra ekran görüntüsü 390, 1280, 1440 px ve azaltılmış hareket |
| 4 | frontend-engineer | Ad, simge, logo tüketicileri; hata metinleri | Vitest: adlı ve adsız, logolu ve logosuz |
| 5 | frontend-engineer | `/setup` (`routes/-setup/`), kilit, bekleme, hatırlatma, yükleme hook'u; tr / en; docs/10 | Rota testi: yönetici, üye, eksik izin, var olan kurum, 409, yenileme, geçilen adımlar, yükleme hatası; klavye ve hareketi azalt; ekran görüntüsü makete karşı |
| 6 | frontend-engineer | Ayarlar'da ad, simge, logo (Soru 1'e bağlı) | Vitest: kaydetme, izin, kaldırma |
| 7 | test-engineer | `journey.setup.ts` kurulumdan geçer | Yalnız derleme; koşu TL isterse |

Ara commit'lerde kilit yoktur (adım 5'e kadar yalnız ekleme). Hepsi aynı push'ta gider. Hedefli testler adımda, tek tam koşu sonda. Yeni kısıt anahtarı yüzünden sunucuda bütün uygulama servisleri yeniden kurulur.

**Belgeler:** docs/10'daki "Onboarding sihirbazı" bölümü yeni akışla ayrılır; `docs/mimari-harita.md` platform ve studio satırları (adım 1).

### Anayasa ve ADR taslağı (TL onayıyla, ayrı commit)
- ANAYASA §2 platform satırı: sorumluluğa "kurum logosu", tablolara `tenant_logos`.
- ADR-037'nin sonuna:
```text
**Ek düzeltmesi (IKK, 2026-12-29).** Genel asistanın adını ve simgesini kurum verir (`name`, `avatar`); verilmemişse ekranda
"Genel asistan" ve varsayılan simge görünür. Yeni kurumda portal, ad ve kimlik yazılana kadar kurulum ekranındadır
(`setup_state`). Bu bir ekran akışıdır, yetki sınırı değildir; API, gömülü sohbet ve sesli görüşme etkilenmez. Kimlik ve
üslup önerileri formda durur; talimata yalnız kurumun kaydettiği metin yazılır, kod modele ad ya da kimlik eklemez.
```

### İzleme
| İstek | Madde |
|---|---|
| Karar 1: yalnız ad ve kimlik zorunlu | Kabul 1, setup ucu |
| Karar 2: yönetici doldurur, üye bekler | Kabul 2, Kilit, Kim doldurur |
| Karar 3: var olan kurumda hatırlatma | Kabul 3, göç, Hatırlatma |
| Karar 4: küre, karşılama değişmez | Kabul 7, adım 3 |
| Karar 5: koda kimlik girmez | Kabul 5, Öneri cümleleri, ADR taslağı |
