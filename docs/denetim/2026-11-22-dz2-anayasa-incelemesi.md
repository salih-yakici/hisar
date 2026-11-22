# Anayasa incelemesi — DZ2 adım 1 (6bb5b442)

Tarih: 2026-11-22

PLAN SÜRÜMÜ: `docs/planlar/DZ2.md` @ e85e17c7bf8f6c1606a6a90deb3877aa4104da76 (tasarım kapısı UYGUN: `docs/denetim/2026-11-22-dz2-v3-tasarim.md`). İncelenen commit: `6bb5b4424e3f9d297b30935aaf00f7529182e9c0`. Değişen dosyalar: `docs/ANAYASA.md`, `docs/adr/README.md` (ADR-094), `CLAUDE.md`. Commit iletisinde `TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."` satırı var. `git diff e85e17c7 6bb5b442 -- docs/planlar/DZ2.md` boş, yani plan değişmemiş. Metni `git show 6bb5b442` ile kendim okudum.

KARAR: **ŞARTLI UYGUN**

ÖZET: Değişiklik planın 0.1–0.9 maddelerini kapsıyor. TL'nin üç kararı (pyright `tools/pyright/`, sahip rolü, form kuralı) metne yazılmış, §8 satırı ve ADR biçimi tamam. Kod adımlarına (2–8) geçmeden önce düzeltilmesi gereken yedi sorun var:
- Kalıcı gerekçeli istisna ("izin listesi") tanımlanmamış. Bu yüzden §15.32'deki "boşalınca kural tam yasaktır" cümlesi, onaylı DZ4 §E ve DZ5 planlarıyla çelişiyor.
- İki yetenek iddiası birincil kaynakla uyuşmuyor: harness pydantic gerekçesi ve `pyright[nodejs]` gerekçesi.
- §15.32'de bazı tabanların boşaltan adımı yok.
- §7.18 sahip rolü cümlesinin kapsamı belirsiz.
- Açık listelerin bağlayıcı kaynağı belirsiz.
- §4.2 tablosunda iki ön yüz kuralı eksik.

ŞARTLI UYGUN kod izni değildir. Şartlar TL onaylı bir düzeltme commit'iyle işlendikten sonra yeniden çağrılırım (§10).

## BULGULAR (önem sırasıyla)

1. **[ANAYASA §15, §1.1 madde 5; inceleme maddesi 1 — yoruma açık ifade]** `docs/ANAYASA.md` §15 giriş paragrafı ve madde 32 — kalıcı istisna ile taban birbirinden ayrılmıyor.
   - **Sorun:**
     - Madde 32 "boşalınca kural tam yasaktır" diyor. Giriş paragrafı da `DZ2 taban (ADR-094)` etiketli her ruff `noqa`'sını taban sayıyor.
     - Oysa onaylı planlar boşalmayacak kalıcı istisnalar öngörüyor. `docs/planlar/DZ4.md` §E:
       - FBT001 / FBT002: "gerekçeli `noqa`, en çok 10";
       - C901 / PLR0915: "gerekçeli, en çok 4" (tek geçişli tarayıcılar);
       - S7: "en çok 5 dosya".
     - `docs/planlar/DZ5.md` adım 8'de form tabanı "14 → 3" iniyor ve kalan 3 dosya kapsam dışı. Adım 3'te `unsaved-guard` "S5 izin listesinde kalır".
     - DZ2'nin kendisi de izin listeleri kuruyor: S9 (`config.py`, `vault.py`, `scripts/`), §7.18 "izinli tek dosya", form kuralındaki "tek alanlı arama ayrımı".
   - **Sonuç:**
     - Anayasada "izin listesi" kavramı, tavanı ve değiştirme yolu yok.
     - Bu hâliyle FBT ve C901 tabanı hiç boşalmaz. Kalıcı istisna `noqa`'ları mekanik olarak taban `noqa`'larından ayırt edilemez.
     - Bir taban girdisinin "izin listesine" taşınması, kapı açısından tabana satır eklemekten farksız bir atlatma yolu olur.
     - Anayasadaki tek emsal §1.1 madde 5'teki "dinamik SQL listesi taban listesi değildir; kuralın kendisidir" cümlesi; bu dalga için genel kural yazılmamış.
   - **Kanıt:** DZ4.md satır 686–708 (§E tablosu), DZ5.md satır 151 ve 314, ANAYASA.md §15 madde 32 ("boşalınca kural tam yasaktır").
   - **Düzeltme:** §15 girişine (ya da §4.2 › Kod standardı'na) bir paragraf eklensin:
     - **İzin listesi** kuralın parçasıdır, taban değildir. Her girdi gerekçesiyle adıyla yazılır. Kural başına tavanı ADR-094'te (ya da ekinde) yazılıdır.
     - İzin listesine girdi eklemek ya da tavanı büyütmek ADR eki ve TL onayıyla yapılır. Tabandan izin listesine taşımak §1.1 madde 5 sayılır.
     - Ruff'ta izin listesi farklı bir etiket taşır (ör. `izin (ADR-094): <gerekçe>`). `test_ruff_baseline.py` taban ile izin listesini ayrı sayar ve tavanı denetler.
     - Madde 32'deki cümle de buna göre değişsin: "boşalınca kural, izin listesi dışında tam yasaktır".
     - ADR-094'e DZ4 §E'deki tavanlar (FBT ≤10, C901 / PLR0915 ≤4, S7 ≤5) ve DZ5'teki izin listeleri (form 3, `ActionNote`, `unsaved-guard`) kalem olarak yazılsın.

2. **[ANAYASA §6 "Yetenek iddiası kanıt ister", §12]** `docs/ANAYASA.md` §4 katman tablosunun altındaki paragraf ("Harness istisnasının gerekçesi §6 madde 1: LangChain araç şeması (`args_schema`) Pydantic modeli ister") ve ADR-094 madde 3 — yanlış yetenek iddiası.
   - **Kanıt:** `langchain_core/tools/base.py` şöyle:
     - `ArgsSchema = TypeBaseModel | dict[str, Any]`;
     - docstring: "Args schema should be either: A subclass of pydantic.BaseModel … or A JSON schema dict".
   - **Depodaki karşı kanıt:** `backend/modules/harness/services/harness.py:52` zaten sözlük kullanıyor: `args_schema=fn.get("parameters") or {"type": "object", ...}`.
   - **Pydantic'in asıl kullanım yerleri:**
     - `gateway_model.py:29` `from pydantic import ConfigDict`. LangChain'in `BaseChatModel`'i bir Pydantic modeli, alt sınıf yapılandırması bu yüzden Pydantic ister.
     - `harness.py:33,80` `BaseModel` ile tipli araç argümanları (`_SubTaskArgs`, `_DelegateArgs`).
   - **Karar etkisi:** pydantic istisnası hâlâ gerekçeli, ama yazılı gerekçe yanlış.
   - **§12 notu:** Bu iddiayı v1–v3 tasarım kapılarında birincil kaynaktan doğrulamadım. Önceki UYGUN kararım bu noktada eksikti.
   - **Düzeltme:** §4 paragrafında ve ADR-094 madde 3'te gerekçe şöyle olsun: "LangChain `BaseChatModel` Pydantic modelidir (alt sınıf yapılandırması `ConfigDict`, `gateway_model.py`); tipli doğrulanan araç şeması Pydantic modelidir (`args_schema` JSON şema sözlüğünü de kabul eder; `harness.py`)". Kaynak bağlantısı ve sürüm yazılsın.

3. **[ANAYASA §6, §10 ADR biçimi]** ADR-094 madde 1, Reddedilenler — `pyright[nodejs]` için verilen gerekçe yanlış.
   - **Sorun:** ADR "`pyright[nodejs]` (nodeenv ile Node indirir; aynı sorun)" diyor.
   - **Kanıt:** pyright-python README'si:
     - Node `PATH`'te yoksa "we download node at runtime using nodeenv": bu, ek **olmadan** çalışan varsayılan yol.
     - `[nodejs]` eki "uses nodejs-wheel to download Node.js binaries".
     - Her iki durumda da "install the pyright npm package using `npm`" çalışma anında olur.
   - **Karar etkisi:** ret sonucu doğru, çünkü npm paketi her durumda kilit dışında indiriliyor. Mekanizma ise yanlış anlatılmış.
   - **Düzeltme:** "PyPI `pyright` (ekli ya da eksiz) pyright npm paketini çalışma anında `npm` ile önbelleğe indirir, kilit dışıdır (§7.14); Node'u eksiz kurulumda nodeenv, `[nodejs]` ekiyle nodejs-wheel getirir" diye yazılsın, kaynak bağlantısıyla.

4. **[ANAYASA §15; plan 0.7 "her taban dosyası, onu boşaltacak adım (DZ4 / DZ5 adım numarası)"]** `docs/ANAYASA.md` §15 madde 32 — boşaltan adım eksik ya da belirsiz.
   - **(a) Adımı hiç yazılmamış tabanlar:**
     - ruff `N` (N818 / N806 / N803) ve `BLE001`;
     - `evals/` (18) ve `infra/` (43) `noqa` tabanının tamamı; buna infra'nın E501 / E741 / B006 / B904 girdileri de dahil;
     - `tests/` altındaki C901 / PLR0915 / BLE001 girdileri (DZ2 B1 tablosu).
     - DZ4 §E'de bunların satırı yok (`grep N818|BLE001|evals|infra` DZ4.md'de sonuç vermiyor). Madde 32'nin "Her taban, onu boşaltacak adımla aşağıdadır" cümlesi bu yüzden doğru değil.
   - **(b) Belirsiz atıf:** ön yüz için "S1–S16 ve veri girişi formu → DZ5'in ilgili adımları" deniyor, ama DZ5 adım numaralarını veriyor:

     | Kural | DZ5 adımı |
     |---|---|
     | S1–S3 | 2 |
     | S4 / S5 | 3 |
     | S6 | 4 |
     | S9 / S10 (S15 belgesi) | 5 |
     | S11 | 1, 6 |
     | S7 / S8 | 6 |
     | S14 | 7 |
     | form | 8 |
     | S12 / S13 / S16 | 11 |

   - **(c) Eksik numaralar:** DZ4 §E'ye göre S9'un boşaltanı "6, 11", S5'inki "6 (ve 4: `PAGE`)". Metinde yalnızca 6 yazıyor.
   - **Düzeltme:**
     - Numaralar DZ5 ve DZ4 §E'deki gibi yazılsın.
     - Boşaltan planı olmayan tabanlar adıyla sayılıp şu not düşülsün: "boşaltan plan yok — DZ2 teslim raporunda TL'ye; karar verilene kadar açık". Böylece sessizce kalıcılaşmaz.

5. **[ANAYASA §7.18; inceleme maddesi 1, 2]** `docs/ANAYASA.md` §7.18 "Sahip rolü" paragrafı — kapsam belirsiz ve şimdiki zamanla yazılmış iddia doğru değil.
   - **(a) Kapsam:** Cümle "hedef kaydın rol değeri … yalnızca `features/users/roles.ts`'te" diye genel kural koyuyor. Arka uçta ise hedef ya da kayıt rolü şu yerlerde karşılaştırılıyor ya da sorgulanıyor:
     - `modules/platform/domain/users.py:11,17` (`Role.OWNER in (target_role, current_role)`, son sahip denetimi);
     - `modules/platform/services/notification.py:43`, `provisioning.py:101` (`with_role(Role.OWNER)`);
     - `realm_members.py:77`.
     
     "Backend aynası" ifadesi `users.py`'yi kapsıyor gibi okunuyor, servisleri kapsamıyor. Lafzen okunduğunda bunlar ihlal sayılır. TL kararının bağlamı ise ön yüzdü (plan C1).
   - **(b) Denetim iddiası:** "Rol adı değişmezine her karşılaştırmayı CI yakalar" bugün doğru değil. `backend/tests/test_permissions.py:101` yalnızca `role\s*[!=]==\s*"…"` biçimini yakalıyor; `roles.ts:24,28`'deki `r.value !== "owner"` ve `target !== "owner"` geçiyor. Denetleyen test de adlandırılmamış; §4.2 tablosunda da bu kural yok.
   - **Düzeltme:**
     - Cümle "**Ön yüzde** hedef kaydın rol değeri yalnızca `features/users/roles.ts`'te karşılaştırılır" diye sınırlansın.
     - Arka uç için ayrı cümle yazılsın: hedef kaydın rolü `Role` enum'uyla veri olarak kullanılabilir (sahip koruması `modules/platform/domain/users.py`, rol sorgusu `with_role`). Aktörün rolüyle karar yasağını `test_permissions.py` `ROLE_DATA` / `ROLE_AUTH` denetler. TL bu kapsamı onaylasın.
     - Denetleyen test adıyla yazılsın; DZ2 adım 6 / 7'de kurulacağı belirtilsin (ör. "DZ2 adım 6 ile CI yakalar").
     - §4.2 › Kod standardı tablosuna satırı eklensin.

6. **[ANAYASA §4, §10; inceleme maddesi 1 — kapı atlatma yolu]** `docs/ANAYASA.md` §4 katman tablosu ve altındaki paragraf — bağlayıcı kaynak belirsiz.
   - **Sorun:** Paragraf "Açık listeler `tests/arch_rules.py`'de tek kaynaktır … bu tablo onlara atıf verir" diyor. Aynı satırlar ise `DOMAIN_CORE` ve `SERVICES_DENIED_CORE` girdilerini tek tek sayıyor; yani iki kaynak var.
   - **Sonuç:** Uyuşmazlıkta hangisinin geçerli olduğu yazılı değil. `arch_rules.py`'ye girdi eklemek sıradan bir kod değişikliği gibi görünüyor, oysa ADR-094 madde 2 ve 3'ün geri dönüş yolu "ADR eki". Domain listesini genişletmek (ya da `SERVICES_DENIED_CORE`'u daraltmak) anayasa değişikliği yapılmadan kodda yapılabilir hâle geliyor.
   - **Düzeltme:** Şöyle yazılsın: "Bağlayıcı liste bu tablodadır; `tests/arch_rules.py` onun makine kopyasıdır. Listeyi değiştirmek (DOMAIN_CORE'a ekleme, SERVICES_DENIED_CORE'dan çıkarma, SERVICES_EXTRA, APPS_LAYERS) anayasa değişikliğidir (ADR-094 eki)."

7. **[ANAYASA §4.2; plan 0.6 "her kural, gerekçe, denetleyen test"]** `docs/ANAYASA.md` §4.2 › Kod standardı, ön yüz satırları — iki kural eksik.
   - **Sorun:** "S1–S17" diye özetlenen satır iki kuralı içermiyor:
     - S11'in otomatik kısmı (`t("…")` ve zod mesajlarında rakam yasak, `schemas.ts`'te `.max(<sayı>)` taban listeli). Tabloda yalnızca anlamsal kısmı var.
     - S13 (`features/<x>/` kök adları).
   - **Düzeltme:** Bu iki kural kısa adlarıyla satıra eklensin. Ayrıntının docs/10'da (adım 8) olması yeterli.

## Uygulayıcının bildirdiği belirsizlikler

1. §8 durum sütunundaki "karar (DZ2 adım 5'te kurulur)" uygun. §8 sözlüğüne göre *karar* "seçildi, yeni kod bununla yazılır, geçiş aşaması belirtilir". Emsal: OpenBao / hvac satırları. CI ve kilit henüz yok; satır bununla tutarlı.
2. §15.32 ve §15.33 numaraları uygun. 31 numarası ADR-093 ekiyle silinmiş (`docs/adr/README.md` ~4011), yeniden kullanılmaması doğru. §15.33 "Elle izlenen" bölümünde ve açık konu olarak duruyor. Plan B3'ün istediği yer burası; §17'ye taşınması gerekmez, çünkü anayasa hüküm vermiş (testler dışarıda), yalnızca genişletme kararı ertelenmiş.
3. Gerilim gerçek: bulgu 1 ve 4.
4. ADR-094 madde 5'in reddedileni plan §E'den geliyor ("400 satır sınırı testlere: hayır"). Madde 8'in reddedileni türetilmiş ama gerçek bir alternatif. İkisi de uygun. Madde 5'in iddiası koda uyuyor: `test_modules.py:126` `code_roots()` zaten `tests/`'i taramıyor, yani metin gevşetme değil, mevcut uygulamanın yazılması.
5. Kısa adlar ve ayrıntının docs/10'a bırakılması uygun; eksik iki kural bulgu 7'de.
6. `tests/arch_rules.py` zaten var (`FRAMEWORKS`; `test_architecture.py:15`, `test_modules.py:12`). Öteki dosyaların adım 2–7'de gelmesi, onaylı plan sırasına (önce anayasa) uygun. İstisna §7.18'in şimdiki zamanla yazılmış CI iddiası (bulgu 5b).

## Doğrulanan iddialar (birincil kaynak)

- **npm `pyright` 1.1.414:** var. Lisans MIT. `time` 2026-09-09T20:42:01Z. Bağımlılık yalnızca `fsevents ~2.3.3` (isteğe bağlı). `engines.node >=14`. `latest` etiketi 1.1.414.
- **pyright `strict`:** "Paths of directories or files that should use “strict” analysis". `typeCheckingMode` varsayılanı "standard". `reportUnnecessaryTypeIgnoreComment` belgede var. Taban özelliği yok.
- **basedpyright:** taban özelliği var (`basedpyright --writebaseline`).
- **PyPI pyright sarmalayıcısı:** npm paketini çalışma anında indiriyor (doğru). `[nodejs]` mekanizması yanlış yazılmış (bulgu 3).
- **LangChain `args_schema`:** sözlük kabul ediyor (bulgu 2).
- **`platform.users.owner`:** `hisar_core/permissions.py:28` (`USERS_OWNER`). `roles.ts:24,28` kararı aktörün iznine bağlıyor (doğru).
- **Kapsam sapması:** yok. §4, §4.1, §4.2, §7.18, §8, §15.9, §15.32, §15.33, ADR-094 madde 1–9 ve CLAUDE.md `tools/` satırı, plan 0.1–0.9 ile birebir eşleşiyor. §6.1 ile çelişki yok: harness istisnası çerçeveyi sarmalamıyor, Ç1 ile uyumlu.

## ÖNERİLER (karar etkilemez)

- §4 süreç kökü listesindeki `egress`, `ops_main`, `ops_dependencies` adlarına karşılık gelen dosya depoda yok (`git ls-files backend/apps`). Metin yeniden yazılırken ölü adlar ayıklanabilirdi (§4.2.8 ruhu). Plan 0.4 metni böyle dikte ettiği için bulgu değil.
- Services açık listesi, `SERVICES_DENIED_CORE` dışında kalan `hisar_core.metrics` / `service_token` / `errors` (fastapi import ediyorlar) üzerinden dolaylı çerçeve bağımlılığına izin veriyor. Kural doğrudan import'u denetliyor (plan notu); DZ4 adım 2'de `AppError`'ın ayrılmasıyla birlikte ele alınması önerilir.
- Adım 2–8 bitene kadar anayasa henüz var olmayan testlere atıf veriyor. §15.32'ye "DZ2 adım 2–7 ile kurulur" diye tek bir cümle eklemek, ara dönemde okuyanı yanıltmaz.

## Kaynaklar

- `git show 6bb5b442`; `git show e85e17c7:docs/planlar/DZ2.md`; `docs/denetim/2026-11-22-dz2-{,v2-,v3-}tasarim.md`
- `docs/planlar/DZ4.md` §E (satır 686–708); `docs/planlar/DZ5.md` adım 2, 3, 8 (satır 142, 151, 283–318)
- `backend/modules/harness/services/harness.py:33,52,80`; `backend/modules/harness/services/gateway_model.py:29`
- `backend/modules/platform/domain/users.py:11,17`; `backend/modules/platform/services/{notification.py:43,provisioning.py:101,realm_members.py:77}`
- `backend/tests/test_permissions.py:12,14,101`; `frontend/src/features/users/roles.ts:24,28`; `backend/hisar_core/permissions.py:28`
- `backend/tests/test_modules.py:126,182`; `backend/tests/arch_rules.py`
- https://registry.npmjs.org/pyright (sürüm 1.1.414 üst verisi)
- https://github.com/microsoft/pyright/blob/main/docs/configuration.md
- https://github.com/RobertCraigie/pyright-python/blob/main/README.md
- https://docs.basedpyright.com/latest/benefits-over-pyright/baseline/
- https://github.com/langchain-ai/langchain/blob/master/libs/core/langchain_core/tools/base.py (`ArgsSchema`, `args_schema` docstring)
