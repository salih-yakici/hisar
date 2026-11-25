# BK — A1 anayasa adımı taslağı (ADR-069 ek 1, ADR-094 ek 9, ADR-098 ek 4; ANAYASA §4, §4.2, §13, §15; team-workflow; docs/18)

**Durum: taslak sürüm 1 (2026-11-25), planner. Plan kaynağı BK sürüm 5 (§ 0 bulguları işlendi).**
- Kaynak: `docs/planlar/BK.md` sürüm 4 @ `25a04139` (denetmen UYGUN: `docs/denetim/2026-11-25-bk-v4-tasarim.md`),
  § "D5 — Anayasa adımı" madde 1–4.
- **Atıf notu (sürüm 5):** ADR eklerinin başlığındaki ve § 7'deki `sürüm 4 @ 25a04139` ile
  `2026-11-25-bk-v4-tasarim.md` atıfları, BK sürüm 5'in TL onaylı commit SHA'sı ve 5. tur tasarım kaydıyla değiştirilir.
  Kayıt UYGUN olmadan A1 commit'i atılmaz.
- Yürürlük: TL onaylı commit, ardından anayasa değişikliği incelemesi (§10). Taslağı uygulayan TL'nin commit'idir;
  planner hedef dosyalara yazmaz.
- Bu taslak yazılırken plan dışı üç bulgu çıktı (§ 0). Üçü de **plan sürüm 5'e işlendi** (TL kararı K17, 2026-11-25: "Hepsi onay, tek tur (Önerilen)").

Biçim:
- Her kalemde hedef dosya, konum ve tam yeni metin var.
- Silinen metin `~~…~~` ile, eklenen metin **EKLE** başlığıyla gösterilir.
- Satır numaraları HEAD `8ef9f243` sonrası ölçümdür. Uygulayan metni çapa cümleyle bulur, satır numarasına güvenmez.

---

## 0. Taslak yazılırken bulunanlar — plan sürüm 5'e işlendi (TL kararı K17, 2026-11-25: "Hepsi onay, tek tur (Önerilen)")

| # | Bulgu (ölçüldü) | Etkisi | Öneri |
|---|---|---|---|
| B1 | `backend/tests/test_architecture.py::test_config_imports_only_settings` her sürecin `config.py`'sinin yalnızca `hisar_core.config`, `pydantic`, `pydantic_settings` ve stdlib içe aktarmasına izin veriyor. ANAYASA §4 aynı kuralı yazıyor ("`config.py` yalnızca ayar kütüphanesini ve `hisar_core.config`'i import eder") | Plan adım 3'te `apps/portal_api/config.py` ve `apps/ops_api/config.py`, `apps.shared.config`'i içe aktarıyor. Kural değişmezse adım 3'ün tam takımı kırmızı olur | A1 metnine kural genişlemesi (§ 2.1 c). Plan adım 2'nin işine ve kabulüne "`test_config_imports_only_settings` izinli listesine `apps.shared.config`; kırmızı örnek: süreç config'i başka süreç paketini içe aktaramaz" eklenir → **plan sürüm 5** |
| B2 | `backend/tests/test_modules.py` tablo erişimini yalnızca süreç dizinlerinde denetliyor (`TABLE_PROCESSES = processes(BACKEND)`, `apps/*/main.py`). `apps/shared/` süreç değil | `apps/shared/` altına ileride yazılacak SQL tablo sahipliği denetiminin dışında kalır; sessiz kapsam kaybı olur. Bugün taşınacak dosyalarda SQL yok (`grep "text(\|SELECT\|FROM "`: 0) | A1 kuralı: `apps/shared/` SQL taşımaz, test eder (§ 2.1 a, son madde). Plan adım 2'nin dosya ve kabul sütununa `tests/test_architecture.py`'de "`apps/shared/**` içinde `text(` / `SELECT ` yok" testi ve kırmızı örneği eklenir → **plan sürüm 5** |
| B3 | `backend/tests/test_agent_docs.py::test_paths_exist`, `.claude/agents/*.md` ve `.claude/skills/*/SKILL.md` içindeki her yolun izlenen dosyalarda var olmasını istiyor. `test_ownership_matrix` ise `backend/apps/*` altındaki her dizinin matriste sahibi olmasını istiyor (`REQUIRED`) | Matrise `backend/apps/shared` satırı A1'de eklenirse dizin henüz yok, A1 commit'i kırmızı olur. Satır eklenmezse adım 3'te dizin sahipsiz kalır, adım 3 kırmızı olur. Satır ile dizin aynı commit'te olmak zorunda. Aynı durum yolu adıyla anılırsa `frontend/eslint-suppressions.json` için de geçerli (adım 19'da doğar) | Matris satırının metni A1'de onaylanır ama dosyaya **adım 3'ün commit'inde** girer (§ 4.1, "ertelenmiş satır"). Adım 3 commit'i `.claude/` dosyasına dokunduğu için iletisinde TL onay satırı (zaten zorunlu) ve `Anayasa metni: docs/planlar/BK-anayasa-A1.md § 4.1 (A1 incelemesi <kayıt>)` satırı taşır. `.claude/` dosyalarında `frontend/eslint-suppressions.json` yolu anılmaz; yol yalnızca ANAYASA'da geçer, onu `test_agent_docs` taramaz. Joker ya da `<…>` ile yolu denetim dışına almak (`backend/apps/shared*`) yama sayılır (§1.1 madde 5), önerilmez. Plan adım 3'ün dosya listesine bu satır eklenir → **plan sürüm 5** (B1, B2 ile birlikte) |

**Durum: plan sürüm 5'e işlendi.**
- B1, B2: `docs/planlar/BK.md` adım 2 (config izin genişletmesi, "apps/shared SQL taşımaz" testi, kırmızı örnekleri).
- B3: adım 3 (matris satırı kod commit'inde, `Anayasa metni:` ek satırı).
- Ayrıntı: BK § "Sürüm 4 → 5".
- Tasarım kapısı tek turda yeniden yapılır (§10, plan değişince karar düşer).

---

## 1. ADR'ler (`docs/adr/README.md`)

Yeni bölüm açılmaz, ekler ilgili ADR'nin sonuna eklenir. Ek numaraları ölçüldü:
- ADR-069'un eki yok → **ek 1**.
- ADR-094'ün son eki ek 8 → **ek 9**.
- ADR-098'in son eki ek 3 → **ek 4**.

### 1.1 ADR-069 ek 1

**Konum:** ADR-069 bölümünün sonu, `**Önceki ADR'lere ek.** ADR-013 / ADR-029 …` paragrafından sonra, `---` ayıracından
önce.

**EKLE:**

```markdown
**ADR-069 ek 1 (2026-11-25, BK A1 — `docs/planlar/BK.md` sürüm 4 @ `25a04139`, denetmen UYGUN:
`docs/denetim/2026-11-25-bk-v4-tasarim.md`; taslak `docs/planlar/BK-anayasa-A1.md`).** TL kararı (2026-11-25): K1
"Hepsi kabul (Önerilen)". **Kalan** paragrafındaki "ops-api portal bileşiminin ortak parçalarını kullanıyor … ortak
bileşim paketine ayırmak ayrı iş" kapanır (BS bu planla kapanır). **Karar:**
1. **`apps/shared/` — ortak bileşim paketi.** Süreç değildir (`main.py` yok; `tests/arch_rules.py` `processes()` onu
   saymaz). İki ya da daha çok bileşimin (bugün portal-api ve ops-api) ortak kodunu taşır: ayar sınıfı
   (`config.py`), HTTP yardımcıları (`http.py`), ortak şemalar ve dönüştürücüler (`api/`), görünümler (`views/`),
   adaptörler (`adapters/`), bağlama (`wiring/`: kiracı işlemi, model kataloğu, uzlaştırıcılar).
2. **Kurallar (test):**
   - süreçler `apps.shared`'i içe aktarabilir;
   - `apps.shared` hiçbir süreç paketini içe aktarmaz;
   - `apps/shared/<alt>` aynı alt katman tablosuna tabidir (§4, `APPS_LAYERS`);
   - kökte yalnızca `__init__`, `config`, `http`;
   - süreç `config.py`'si `apps.shared.config`'i içe aktarabilir;
   - `apps/shared/` SQL taşımaz.
3. **Yerleşim:** operatöre özgü olan `apps/ops_api`'de kalır (`OpsSettings`, değerlendirme kurulumu); ortak olmayan
   kod `apps/shared`'e girmez. Bir parça yalnızca tek süreçte kullanılıyorsa o sürecin paketindedir.
4. **Kapanış:** `backend/tests/baselines/cross_service.json` boşalınca (BK adım 5) §15.9 "Kalan taban" satırı kalkar;
   süreçler arası içe aktarma tam yasaktır (taban yok).
Gerekçe: BS K1 a (TL 2026-10-15'te ertelemişti); ops-api ayrı imaja / ağ bölgesine alınabilmeli; müşteri portalı
operatör kodunu yüklememeli (`test_customer_portal_does_not_import_operator_modules`).
Reddedilenler: `hisar_core`'a taşımak (B6: ayar, şema, sağlık görünümü iş kavramı taşır); ops-api'yi portal paketinin
ikinci giriş noktası yapmak (güvenlik ayrımı geri alınır); kopyalamak (§4.2.7).
Geri dönüş: `apps/shared` bir sürecin iç kodunu toplamaya başlarsa (yalnızca tek süreçte kullanılan dosya) o dosya sürecine
döner; ortak kod kalmazsa paket silinir.
```

### 1.2 ADR-094 ek 9

**Konum:** ADR-094 ek 8 paragrafının (Reddedilenler'iyle birlikte) sonu.

**EKLE:**

```markdown
**ADR-094 ek 9 (2026-11-25, BK A1 — `docs/planlar/BK.md` sürüm 4 @ `25a04139`, denetmen UYGUN:
`docs/denetim/2026-11-25-bk-v4-tasarim.md`; taslak `docs/planlar/BK-anayasa-A1.md`).** TL kararları (2026-11-25): K4,
K5 "Hepsi kabul (Önerilen)" (EN2 K10 "Lint kuralı, ayrı iş"). **Karar:**
1. **`!` ve güvensiz tip dönüşümü (ön yüz, ürün kodu):** `@typescript-eslint/no-non-null-assertion` ve tip bilgili
   (`parserOptions.projectService`) `@typescript-eslint/no-unsafe-type-assertion` `error`. Kapsam ürün kodudur; test
   dosyaları (`*.test.*`, `src/test/**`, `e2e/**`) dışarıda (K5).
   - Bugünkü `!` yerleri (17 bildirim, 15 satır, 10 dosya) BK adım 19'da düzeltilir, tabana girmez.
   - Güvensiz tip dönüşümü (ölçüm 109; `lib/sso.ts` düzeltilince 108) ESLint'in kendi toplu bastırma dosyasına yazılır:
     `frontend/eslint-suppressions.json`.
   - Kuralın kendisi `calculateConfigForFile` ile ölçülür: ürün dosyasında `error`, test dosyasında kapalı.
2. **Bastırma dosyası tabandır (§15):** tam eşitliklidir. ESLint 10, artık oluşmayan bastırmada çıkış 2 verir
   (`lib/cli.js`). Sayıyı aşan dosyada bütün iletileri raporlar (`suppressions-service.js`).
   - Dosyaya **yalnızca kuralın açıldığı commit'te** `--suppress-rule` ile yazılır. Sonra yalnızca `--prune-suppressions`
     ile ya da kod düzeltilerek küçülür.
   - Sonradan `--suppress-rule` / `--suppress-all` ile girdi ya da sayı eklemek §15'e göre yeni ihlaldir ve yasaktır.
   - ESLint eklemeyi kendisi engellemez. Bu yüzden dosyanın diff'i yalnızca silme / azaltma olmalıdır; reviewer her
     incelemede, denetmen teslim kapısında `git diff <taban> -- frontend/eslint-suppressions.json` ile bakar.
3. **S17 (kopya blok):** içe aktarma bildirimlerinin (`ts.ImportDeclaration`) satırları pencereye girmez.
   - Bugünkü 4 taban girdisinin hepsi 7 üyeli `@/components/ui/dialog` içe aktarma listesidir; gerçek kopya değil,
     yanlış pozitiftir.
   - Kırmızı örnek iki şeyi ölçer: aynı içe aktarma listesi 3 dosyada → 0 ihlal; gerçek 8 satırlık kopya hâlâ 3 ihlal.
   - Taban girdileri kuralı düzelten commit'te silinir (ADR-098 ek 4 madde 2 b).
Gerekçe: EN2 null kuralının kalan riski: `MAP[alan!]` / `MAP[alan as A]` TS2538'i susturur, alan boşsa `undefined`
döner. Kural bunu derleme yerine lint'te yakalar. S17'de kodu yeniden biçimleyerek atlatmak kuralı görünmez kılardı
(§1.1 madde 5); düzeltme kuraldadır.
Reddedilenler: yalnızca `!` kuralı (`as` inceleme maddesi kalırdı); `consistent-type-assertions: never` (132 taban,
güvenli dönüşümü de yasaklar); kendi sayım kodumuzla `frontend/src/baselines/` tabanı (ESLint'in kendi cırcırı var,
§6); testleri kapsama (37 + 90 yer; testte boş değer testi zaten kırar).
Geri dönüş: typescript-eslint tip bilgili kuralı kaldırır ya da lint süresi CI'da ölçülen bütçeyi (bugün tip bilgisiz
9,8 sn, tip bilgili 12,8 sn) iki katından fazla aşarsa `no-unsafe-type-assertion` inceleme maddesine döner (yeni ek);
ESLint toplu bastırmayı kaldırırsa taban `frontend/src/baselines/`'e taşınır.
```

### 1.3 ADR-098 ek 4

**Konum:** ADR-098 ek 3 paragrafının (Geri dönüş'üyle birlikte) sonu, dosya sonu.

**EKLE:**

```markdown
**ADR-098 ek 4 (2026-11-25, BK A1 — `docs/planlar/BK.md` sürüm 4 @ `25a04139`, denetmen UYGUN:
`docs/denetim/2026-11-25-bk-v4-tasarim.md`; taslak `docs/planlar/BK-anayasa-A1.md`).** TL kararları (2026-11-25):
K1 "Hepsi kabul (Önerilen)", K16 "test-engineer (Önerilen)". **Karar:**
1. **Sahiplik matrisi:**
   - (a) `backend/apps/shared` → platform-engineer, danışılan ilgili modül sahibi. Satır, dizinin doğduğu commit'te
     (BK adım 3) matrise girer: `test_agent_docs` hem yolun var olmasını hem `backend/apps/*`'in sahipli olmasını
     ister.
   - (b) `backend/pyproject.toml` → platform-engineer. Bağımlılık değişikliği TL onayıyla (§6, §8);
     `[tool.pyright] strict` yol satırı madde 2 a'ya göre.
   - (c) `backend/tests/contracts/{conftest,world,deletion_support}.py` → test-engineer (ortak sözleşme fikstürü ve
     desen; `backend/tests/contracts/<m>` modül sahibinde kalır).
2. **Kaynağa bağlı dosyalar kapalı listesine iki kalem:**
   - (a) **`backend/pyproject.toml` `[tool.pyright] strict` listesinde, strict listesine alınan, taşınan ya da
     bölünen dosyanın yol satırı.** Bu kalem yalnızca listeye ekleme ya da yolun yeni adına değiştirilmesi içindir.
     Listeden çıkarma (bir yolu standart kipe düşürme) gevşetmedir ve bu kaleme girmez; ADR eki ister (§15). Gerekçe:
     yeni ya da taşınan dosya strict listede yolu olmadan standart kipe düşer ve
     `tests/test_type_checking.py::test_every_file_is_standard_baseline_or_strict` kırılır. Satır kaynağın commit'inde
     olmak zorundadır.
   - (b) **Taban dosyalarında (`backend/tests/baselines/*`, `frontend/src/baselines/*`, `frontend/eslint-suppressions.json`,
     ruff `noqa` tabanı) kural düzeltmesiyle kalkan (yanlış pozitif) taban satırının silinmesi.** Kuralı düzelten
     sahibin commit'ine girer; tabanın tam eşitlik denetimi aynı commit'i zorunlu kılar. Dört koşulun hepsi aranır:
     - (i) kural düzeltmesi önceden ADR ekiyle ve TL onayıyla kabul edilmiştir (kural kapsamı değişikliği anayasa
       değişikliğidir; §4.2 › Kod standardı);
     - (ii) silinen her satırın kodu o commit'te değişmez, satırı yalnızca kural değişikliği düşürür;
     - (iii) aynı commit'te kuralın kırmızı örneği gerçek ihlali hâlâ yakalar;
     - (iv) commit iletisinde her satır için `Bağlı dosya: <yol> (sahip: <rol>, danışıldı; kural düzeltmesi: ADR-<n>
       ek <m>) <öğe>` yazılır. Denetmen teslim kapısında her silinen öğenin bu dört koşulu sağladığına bakar.
3. Mevcut kalemler (ek 1, ek 3) değişmez.
Gerekçe: (a) dosya taşıyan ve bölen her adım pyproject satırına dokunmak zorunda; kapalı listede olmayan yol "yalnızca
kendi yolların" kuralına takılırdı (BK tasarım kaydı bulgu 4). (b) yanlış pozitif satır kod düzeltilmeden kalkar;
mevcut kalem yalnızca "kodu düzeltilen ihlal"i kapsar (BK tasarım kaydı bulgu 6). Satırın ayrı adımda dosya sahibince
silinmesi mümkün değil: tam eşitlik denetimi kural commit'inde kırılır.
**Kapı atlatma riski ve sınırı (b):** Kalem, bir kuralı körleştirip tabanı "yanlış pozitif" diye boşaltmaya yol
açabilir (§1.1 madde 5). Sınırlar:
- kuralın kendisi bu kalemden önce ayrı bir ADR ekiyle onaylanmış olmalı; kalem kural değişikliğini yetkilendirmez,
  yalnızca onun zorunlu sonucunu sahiplik açısından düzenler;
- kodu değişen satır bu kaleme giremez (eski kalem, kodu düzeltilen ihlal);
- kırmızı örnek gerçek ihlali yakalamaya devam etmeli;
- silinen öğeler iletide adıyla yazılır ve teslim kapısında tek tek denetlenir.
Reddedilenler: (a) için her pyproject satırında platform-engineer'a ayrı adım (taşıyan adım kendi commit'inde kırmızı
kalır); (b) için silmeyi dosya sahibine ayrı adım olarak vermek (tam eşitlik yüzünden kural commit'i kırmızı); (b) için
kalemi geniş yazmak ("tabandan satır silme serbest", koşulsuz) — kural körleştirme riski.
Geri dönüş: kalem (b)'nin koşul (i)–(iv) dışında kullanıldığı bir teslim kapısı bulgusu çıkarsa kalem listeden çıkar,
yanlış pozitif silmeleri yeniden ayrı TL onaylı commit'e döner.
```

---

## 2. ANAYASA (`docs/ANAYASA.md`)

### 2.1 §4 — Modül iç yapısı ve katmanlar

**(a) Dizin ağacı.** Konum: §4 başındaki kod bloğu, `apps/<süreç>/` satırları (`:176–177`).

Eski (değişmez, bırakılır):
```text
  apps/<süreç>/                 yalnızca bileşim: hangi modüllerin router'ı / işçisi bu süreçte; `api/<modül>/`
                                (router + şema), `wiring/` (bağlama, kiracı işlemi, olay abonelikleri), `views/`
```
**EKLE** (hemen altına):
```text
  apps/shared/                  süreç değil: iki ya da daha çok bileşimin ortak kodu (`config.py`, `http.py`, `api/`,
                                `views/`, `adapters/`, `wiring/`); süreç paketini import etmez, SQL taşımaz (ADR-069 ek 1)
```

**(b) Süreç kökü paragrafı.** Konum: `- **Süreç kökü ve `apps/` alt katmanları (ADR-094):**` (`:222–226`).

Silinecek ifadeler:
- ~~`(`cli`, `ops_main`, `ops_dependencies`, `runs_worker`, `webhook_worker`, `worker`, `egress`)`~~
- ~~`yalnızca `dependencies`, `ops_dependencies`, giriş noktaları (`main`, `cli`, `ops_main`, `runs_worker`, `webhook_worker`, `worker`)`~~

Yeni paragraf (ilk iki cümle; tablo ve devamı aynı):
```markdown
- **Süreç kökü ve `apps/` alt katmanları (ADR-094):** süreç paketinin kökünde yalnızca `__init__`, `main`, `config`,
  `dependencies`, `ports` ve adıyla listelenmiş giriş noktaları (`cli`, `runs_worker`, `webhook_worker`, `worker`,
  `egress`) bulunur. **Bağlama** (katman tablosundaki "hepsi") yalnızca `dependencies`, giriş noktaları (`main`, `cli`,
  `runs_worker`, `webhook_worker`, `worker`) ve `wiring/` paketidir. Öteki alt paketler modül iç paketlerini şu tabloya
  göre import eder (`tests/arch_rules.py` `APPS_LAYERS`):
```
Gerekçe: `ops_main` ve `ops_dependencies` adlı dosya depoda yok (`git ls-files | grep ops_main` 0). M6 öncesinden
kalma ölü izin adlarıdır. İzin listesi daralır; kural kapsamı değişikliği olduğu için anayasada yazılır. Kod karşılığı
BK adım 2'dir (`ENTRY_POINTS`, `WIRING`).

**(c) Tablonun altındaki paragraf.** Konum: `Gerekçe: §2 "router modülün servisini çağırır" der; …` (`:237–239`).

Silinecek ifade: ~~`` `config.py` yalnızca ayar kütüphanesini ve `hisar_core.config`'i import eder ``~~

Yeni paragraf:
```markdown
  Tablo `apps/shared/<alt>` için de geçerlidir. Gerekçe: §2 "router modülün servisini çağırır" der; `api/` satırı bunu
  yazar. Bugünkü ihlaller taban listesindedir (§15). `ports.py` yalnızca stdlib, kendi `domain`'i, `hisar_core` ve
  sözleşmeleri; `config.py` yalnızca ayar kütüphanesini, `hisar_core.config`'i ve `apps.shared.config`'i import eder
  (`tests/test_architecture.py`).
- **Ortak bileşim paketi `apps/shared/` (ADR-069 ek 1):** süreç değildir (`main.py` yok). İki ya da daha çok sürecin
  ortak bileşim kodunu taşır; yalnızca tek süreçte kullanılan kod o sürecin paketindedir. Süreçler `apps.shared`'i import
  edebilir; `apps.shared` hiçbir süreç paketini import etmez. Kökte yalnızca `__init__`, `config`, `http`. Alt
  paketleri yukarıdaki tabloya tabidir. SQL taşımaz: tablo sahipliği süreç dizinlerinde denetlenir (`tests/test_modules.py`),
  `apps/shared` bu denetimin dışında kalmasın diye SQL yasaktır (`tests/test_architecture.py`).
```
Not: (c)'nin son iki kuralı (config ve SQL) plan sürüm 4'te yoktu. § 0 B1 ve B2'ye bakın; plan sürüm 5 ister.

### 2.2 §4.2 — Kod standardı tablosu

**Konum:** `| Ön yüz | Katman (`components/shared` → …` satırı (`:313`).

Eski satır silinir ve yerine yeni satır yazılır:

~~`| Ön yüz | Katman (…), ince rota, ham `fetch` yalnızca `api-client`, tek tuş kısayolu yok, satır içi `queryKey` yok, izin denetimi `can()` ile, elle API tipi yok, gerekçesiz `exhaustive-deps` bastırması yok, `cn` tek yoldan | §4.1 | `frontend/src/architecture.test.ts`, eslint |`~~

**Yeni satır:**
```markdown
| Ön yüz | Katman (`components/shared` → `features` / `routes` yasak), ince rota, ham `fetch` yalnızca `api-client`, tek tuş kısayolu yok, satır içi `queryKey` yok, izin denetimi `can()` ile, elle API tipi yok, gerekçesiz `exhaustive-deps` bastırması yok, `cn` tek yoldan; ürün kodunda `!` yok (`no-non-null-assertion`) ve güvensiz tip dönüşümü yok (`no-unsafe-type-assertion`, tip bilgili; test dosyaları hariç, taban ESLint toplu bastırma dosyası — ADR-094 ek 9) | §4.1, §4.2.10 | `frontend/src/architecture.test.ts`, eslint (`frontend/eslint.config.js`; yapılandırma `src/code-standard.test.ts`'te `calculateConfigForFile` ile ölçülür) |
```

**Konum:** aynı tablonun `| Ön yüz | Tasarım değişmezleri, …` satırındaki "kopya blok" ifadesi (`:314`).

Değişiklik: `kopya blok` → `kopya blok (içe aktarma bildirimleri sayılmaz, ADR-094 ek 9)`. Satırın geri kalanı aynı.

### 2.3 §13 — Bitti tanımı › Ekran

**Konum:** `**Ekran:**` paragrafı (`:822–823`).

Eski (bırakılır):
```markdown
**Ekran:** dört durum (yükleniyor, boş, hata, dolu); tarayıcıda 1440×900 ve 390×844 görüldü; klavyeyle gezilebilir;
`docs/design-dna.md` ve Vercel kontrol listesi.
```
**EKLE** (paragrafın sonuna, aynı paragrafta):
```markdown
Erişimi yalnızca TL'de olan bir hesabın arkasındaki ekran (ör. operatör konsolu: parola + TOTP) da tarayıcıda görülür:
yerel yığında açılan, yalnızca yerelde geçerli test operatörüyle (docs/18 › Yerel test operatörü; komut
`HISAR_ENV=local` ve yerel Keycloak adresi dışında çalışmaz). Sunucuda test hesabı açılmaz; bu ekranlar için §13 şartından
vazgeçmek TL'nin yazılı kararıyla olur ve kayda geçer.
```
Gerekçe: K10 "Hepsi kabul (Önerilen)". EN2 teslim kapısının 2. turunda TL operatör konsolu için §13 şartından vazgeçmek
zorunda kaldı (`docs/denetim/2026-11-25-en2-teslim-2.md`). Kural bu boşluğu kapatır. Atlatma riski: test hesabının
sunucuda açılması. Sınır: komut iki koşuldan biri sağlanmazsa reddeder (BK adım 21). `security` adımda danışılır.

### 2.4 §15 — Geçiş durumu

**(a) Giriş paragrafı.** Konum: `Mevcut kod bu anayasadan önce yazıldı. Bilinen ihlaller **taban listesi** olarak durur:` (`:862`).

Değişiklik: `` `frontend/src/baselines/*.json`, `` ifadesinden sonra
`` `frontend/eslint-suppressions.json` (ESLint toplu bastırma; yalnızca kuralın açıldığı commit'te yazılır, sonra yalnızca küçülür — ADR-094 ek 9), `` eklenir.
Cümlenin geri kalanı aynı.

**(b) Madde 9.** Konum: `9. **Kapandı (M1–M7, ADR-069, ADR-070):**` (`:937–943`).

Silinecek ifadeler:
- ~~`Kalan taban: `ops-api` portal bileşiminin ortak parçalarını kullanıyor (ertelendi, `docs/planlar/BS.md`).`~~
- ~~`**Kaldırma aşaması (ADR-094):** … o planın her adımı tabanı küçültür.`~~

Yeni madde metni:
```markdown
9. **Kapandı (M1–M7, ADR-069, ADR-070; BK, ADR-069 ek 1):** iş kodu `backend/modules/`'te; bütün süreçler bileşimde
   (`apps/`), kökte süreç paketi yok. M6'daki kapanış eksikti: harness'in iş kodu `agent_service`'te kalmıştı (M7'de
   `modules/harness`'a). ops-api'nin portal bileşimine bağı BK ile kalktı: iki bileşimin ortak kodu `apps/shared/`'te
   (süreç değil), operatöre özgü olan `apps/ops_api`'de; `backend/tests/baselines/cross_service.json` boş, süreçler
   arası içe aktarma tam yasak.
```
**Yürürlük notu:** (b) metni "boş" diyor; taban BK adım 5'te boşalır. Bu yüzden (b) A1 commit'ine girmez, BK adım 5'ten
sonra TL'nin ayrı kapanış commit'iyle girer. Kapanış commit'i yalnızca bu maddeyi değiştirir; metin burada onaylanır.
A1 commit'inde madde 9'a geçiş cümlesi eklenir:
```markdown
   Kalan taban: `ops-api` portal bileşiminin ortak parçalarını kullanıyor; kaldırma `docs/planlar/BK.md` adım 3–5 ile
   (ADR-069 ek 1; BS bu planla kapanır).
```
Bu cümle eski "Kalan taban … (ertelendi, `docs/planlar/BS.md`)" cümlesinin ve "Kaldırma aşaması" paragrafının yerine
geçer.

**(c) Madde 32 › Ön yüz.** Konum: `    - **Ön yüz** (`frontend/src/baselines/*.json`; `docs/planlar/DZ5.md`):` (`:902–905`).

**EKLE** (maddenin sonuna, aynı alt maddede):
```markdown
      S17 içe aktarma yanlış pozitifleri (4) → BK adım 20 (kural düzeltmesi, ADR-094 ek 9). `!` ve güvensiz tip
      dönüşümü (ADR-094 ek 9): `!` tabana girmez, BK adım 19'da düzeltilir; güvensiz tip dönüşümü tabanı
      `frontend/eslint-suppressions.json` (108) yalnızca küçülür, boşaltma planı yok (dokunulan dosyada düzeltilir).
```

**(d) Madde 32 › Backend mimari.** Konum: `    - **Backend mimari** (`tests/arch_rules.py`):` (`:896–897`).

Değişiklik: `süreçler arası `apps/ops_api → apps/portal_api` → madde 9.` →
`süreçler arası `apps/ops_api → apps/portal_api` → madde 9 (BK adım 3–5).`

---

## 3. docs/18 (`docs/18-hesaplar-ve-parolalar.md`) — alan belgesi

**Not:** docs/18 alan belgesidir. A1 commit'ine girerse commit `Denetim: docs/denetim/2026-11-25-bk-v4-tasarim.md @
25a04139` satırı taşır (§10; plan UYGUN). Komut adı ve kullanımı BK adım 21'de devops'un commit'inde eklenir; A1 yalnızca
kuralı yazar.

**Konum:** `### Operatör hesabı açma` bölümünün sonu, `**Katalog editörü (SK):** …` paragrafından sonra, `### Kurum
(müşteri) açma`'dan önce.

**EKLE:**
```markdown
### Yerel test operatörü (yalnızca yerel; ANAYASA §13 › Ekran)

Operatör konsolu gibi erişimi yalnızca TL'de olan bir hesabın arkasındaki ekranlar, tarayıcı doğrulaması için yerel
yığında açılan bir test operatörüyle görülür:
- Hesap yalnızca `HISAR_ENV=local` olan ve Keycloak yönetim adresi `localhost` / `127.0.0.1` olan yığında açılır. İki
  koşuldan biri sağlanmazsa komut reddeder. Sunucuda test operatörü yoktur.
- Parola ve TOTP tohumu yerelde üretilir ve `infra/.env`'e yazılır (taranmaz, yazdırılmaz). TOTP kodu yerel araçla
  üretilir; hesap Keycloak'un kendi içe aktarmasıyla `otp` kimlik bilgisiyle kurulur.
- Komut ve kullanım: BK adım 21 (devops) bu bölüme ekler.
```

---

## 4. `.claude/skills/team-workflow/SKILL.md` (anayasa değişikliği; `test_agent_docs` denetler)

`test_agent_docs` etkisi:
- Değişen satırlar örnek çiti ya da çapa değildir; çapalı alıntılara dokunulmaz.
- Matris satırları `test_ownership_matrix` (iki sahip yok, sahip §11'de) ve `test_paths_exist` (yol var) ile denetlenir.
- Aşağıdaki her yol bugün vardır; tek istisna § 4.1'deki ertelenmiş satırdır.

### 4.1 Sahiplik matrisi — ertelenmiş satır (BK adım 3'ün commit'inde girer; § 0 B3)

**Konum:** `**`apps/portal_api` ve `apps/ops_api` (dosya düzeyinde):**` tablosunun son satırından (`| `backend/apps/ops_api/{…}` |`)
sonra.

**EKLE** (adım 3'te):
```markdown
| Ortak bileşim paketi `backend/apps/shared` (süreç değil, ADR-069 ek 1) | platform-engineer | ilgili modül sahibi |
```
Paragraf başlığı da güncellenir:
`**`apps/portal_api` ve `apps/ops_api` (dosya düzeyinde):**` → `**`apps/portal_api`, `apps/ops_api` ve `apps/shared`:**`.

### 4.2 Sahiplik matrisi — A1'de girenler

**Konum:** ana tablo, `| `backend/hisar_core`, `backend/{modules,apps}/__init__.py` | platform-engineer | — |` satırından
sonra.

**EKLE:**
```markdown
| `backend/pyproject.toml` | platform-engineer | bağımlılık değişikliği TL onayıyla (§6, §8); `[tool.pyright] strict` yol satırı: Kaynağa bağlı dosyalar |
```

**Konum:** ana tablo, `| `backend/tests/{conftest,baseline,arch_rules,code_standard_rules,workflow_instances}.py`, … | test-engineer | korunan dosyanın sahibi |` satırından sonra.

**EKLE:**
```markdown
| `backend/tests/contracts/{conftest,world,deletion_support}.py` (ortak sözleşme fikstürü ve deseni) | test-engineer | sözleşmesi kullanılan modül sahibi |
```
Not: bugün bu üç dosya `**Kuralla belirlenen sahip:**` paragrafındaki `backend/tests/contracts/<m>` desenine
düşüyor; `<m>` `*`'a açıldığı için `conftest.py` de eşleşiyor. Yeni satır daha özgül olduğu için kazanır. "İki sahip"
hatası doğmaz, çünkü desenler farklıdır (`test_agent_docs` `matrix_problems`).

### 4.3 Kaynağa bağlı dosyalar (kapalı liste)

**Konum:** `## Paralel çalışma ve göç başı` altındaki `- **Kaynağa bağlı dosyalar (ADR-098 ek 1, ek 3) — kapalı liste:**`
maddesi.

Değişiklik 1, başlıktaki atıf: `(ADR-098 ek 1, ek 3)` → `(ADR-098 ek 1, ek 3, ek 4)`.

Değişiklik 2, liste cümlesi. Eski:

~~`… ve taban dosyalarında (`backend/tests/baselines/*`, `frontend/src/baselines/*`, ruff `noqa` tabanı) kodu düzeltilen ihlalin satırını silme ya da §15 madde 32'ye göre taşıma. Bunlar testler gereği`~~

Yeni:
```markdown
… taban dosyalarında (`backend/tests/baselines/*`, `frontend/src/baselines/*`, ESLint toplu bastırma dosyası, ruff `noqa`
tabanı) kodu düzeltilen ihlalin satırını silme ya da §15 madde 32'ye göre taşıma; taban dosyalarında kural
düzeltmesiyle kalkan (yanlış pozitif) satırı silme — kural düzeltmesi önceden ADR ekiyle onaylı, satırın kodu
değişmeden, kırmızı örnek gerçek ihlali yakalarken, iletide öğe adıyla (ADR-098 ek 4 madde 2 b); `backend/pyproject.toml`
`[tool.pyright] strict` listesinde strict'e alınan, taşınan ya da bölünen dosyanın yol satırı (listeden çıkarma hariç;
ADR-098 ek 4 madde 2 a). Bunlar testler gereği
```
Satırın geri kalanı (`kaynağı değiştiren sahibin commit'ine girer; …`) aynı. "ESLint toplu bastırma dosyası" yolu
adıyla yazılmaz (§ 0 B3).

---

## 5. `.claude/skills/frontend-gates/SKILL.md` (isteğe bağlı, aynı A1 commit'i)

**Konum:** `## Sık hatalar ve dersler` listesinin sonu.

**EKLE:**
```markdown
- **`!` ve güvensiz `as` yok** (ürün kodu; ADR-094 ek 9): boş alan daraltma, erken dönüş ya da `?.` ile ele alınır;
  değer kümesinde arama tip yüklemli denetimle (`lib/sso.ts` deseni). Güvensiz tip dönüşümü tabanı ESLint'in toplu
  bastırma dosyasıdır; dosyaya yeni girdi yazılmaz (`--suppress-rule` / `--suppress-all` yok), yalnızca küçülür.
```
`lib/sso.ts` `frontend/` önekiyle başlamadığı için `test_agent_docs` yol saymaz. Örnek çiti yoktur, çapa gerekmez.

---

## 6. `tests/arch_rules.py` ölü girdileri (kod karşılığı; A1'e girmez)

`ENTRY_POINTS`'tan ve `WIRING`'den `ops_main`, `ops_dependencies` kaldırılır. Bu, BK adım 2'dir (test-engineer, A1'den
sonra; `tests/arch_rules.py` kopyası anayasayla birlikte değişir, § 2.1 b). Kabul: `ROOT_FILES` ve `WIRING`'de iki ad
yok; `test_process_root_holds_only_wiring_and_entry_points` yeşil (hiçbir süreç kökünde bu adlı dosya yok).

---

## 7. Commit planı (TL)

| Commit | İçerik | Satırlar |
|---|---|---|
| A1 (TL) | § 1.1–1.3, § 2.1 (a)(b)(c), § 2.2, § 2.3, § 2.4 (a), (b)'nin geçiş cümlesi, (c), (d), § 3, § 4.2, § 4.3, § 5 | `TL onayı: …`; § 3 docs/18 içerdiği için `Denetim: docs/denetim/2026-11-25-bk-v4-tasarim.md @ 25a04139` |
| BK adım 3 (platform-engineer) | § 4.1 (matris satırı) | Kod commit'i; ayrıca `Anayasa metni: docs/planlar/BK-anayasa-A1.md § 4.1 (A1 incelemesi <kayıt>)` (plan sürüm 5, K17) |
| BK adım 5'ten sonra (TL) | § 2.4 (b) madde 9 kapanış metni | `TL onayı: …` |

## 8. İnceleme için bakılacaklar (denetmen)

- **D5-3 (b):** ADR-098 ek 4 madde 2 (b). Dört koşul ve kapı atlatma sınırı yazılı. Kalemin kullanılacağı tek yer BK adım 20
  (S17, 4 satır, `frontend/src/baselines/s17-duplicate-blocks.json`, sahip frontend-engineer). Koşul (i)'nin karşılığı
  ADR-094 ek 9 madde 3, aynı A1 commit'inde.
- **D5-3 (a):** listeden çıkarma kapsam dışı.
- **ESLint bastırma tabanı:** ekleme mekanik olarak engellenmiyor. Diff denetimi reviewer ve denetmen maddesi olarak
  yazılı (ADR-094 ek 9 madde 2).
- **§ 0 B1–B3:** plan sürüm 5'e işlendi (K17); plan tasarım kapısı ayrı (5. tur).
