# EN2-anayasa-7b — ADR-098 ek 3 ve süreç metinleri (taslak)

**Durum:** taslak (2026-11-24), planner. `docs/planlar/EN2.md` sürüm 6 @ ff679b3a (denetmen UYGUN,
`docs/denetim/2026-11-24-en2-v6-tasarim.md`) adım 7b'nin eki. Kanıt HEAD 2265b183: 3a–3h bitti, S18 tabanı silindi,
`enum-maps.test.ts` 0 ihlal / 0 todo. Yürürlük: TL onaylı commit ve anayasa değişikliği incelemesi (§10). Bu dosya bir
metin önerisidir; hedef dosyalara yönetici TL onayıyla aktarır.

**Sürüm 6 notu (2026-11-24) — kanıt denemesi yeniden koşuldu:**
- **İlk koşu, HEAD 8002faa8 (3g sonrası):** ekleme (C)'de `retrieval.test.ts` kırmızı (§ 1). TL kararı "Adım 3h ekle
  (Önerilen)", EN2 sürüm 6.
- **İkinci koşu, HEAD 2be668dd (adım 3h):** ekleme (C) yine kırmızı. Sebep: 3h'de commit'lenen
  `retrieval.test.ts:20`'nin listenin tamamını sabit yazması
  (`expect(RETRIEVAL_MODES.map((m) => m.value)).toEqual(["routed", "auto", "always"])`). Yeni değer eklenince liste dört
  eleman oluyor; testi (B)'de dört elemana çevirmek de mümkün değil, çünkü değer henüz kümede yok. Plan 3h metni
  ("seçenekler `retrievalModeValues` ile aynı, sıra `rank`'tan") bundan farklıydı.
- **Düzeltme @ 2265b183:** test plan metnine uyduruldu:
  - küme eşitliği `retrievalModeValues` ile;
  - bilinen üç kipin göreli sırası;
  - `rank`'lar farklı ve artan.

  `RETRIEVAL_MODES` `Object.freeze` ile donduruldu.
- **Üçüncü koşu, HEAD 2265b183:** bütün senaryolar beklendiği gibi (§ 0). Ek 3 gerekçesindeki kanıt satırı bu koşuya
  dayanır.

## 0. Kanıt denemesi (ölçüldü, HEAD 2265b183)

**Yöntem.**
- HEAD 2265b183'ün `git archive` kopyası, oturum geçici dizininde. `node_modules` bağlantılı, `tsBuildInfoFile` kopyaya
  yönlendirildi; ana çalışma ağacına ve git durumuna dokunulmadı.
- "Kaynak değişikliği" gerçek akışla taklit edildi: `openapi.json` ve `ops-openapi.json`'da enum değiştirildi, iki
  `*.gen.ts` kurulu openapi-typescript 7.13.0 `--enum-values` ile yeniden üretildi. Değişmemiş JSON'dan üretim depodaki
  dosyalarla bayt bayt aynı çıktı (`diff -q` boş).
- Her senaryoda kapı:

```bash
npx tsc -b --noEmit
npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts src/features/assistants src/features/users src/features/auth src/features/collections
```

Değişmemiş HEAD: `tsc -b` 0; vitest 0 (`31 passed (31)`, `102 passed`).

### Ekleme — `Role` += `auditor`, `RetrievalMode` += `hybrid`

`Role`: `as const` haritası B1 (`ROLE_LABEL`) ve test fikstürü A21 (`PERMS`). `RetrievalMode`: form C ve adım 3h
`RETRIEVAL_MODE_ROWS`.

| Senaryo | `tsc -b` | vitest | Ayrıntı |
|---|---|---|---|
| (A) önce kaynak, ön yüz satırı yok | 2 | 0 | `tsc` yalnızca üç `enumMap` `rows` argümanında `TS2345`: `features/assistants/retrieval.ts(23,105)`, `features/auth/components/user-menu.tsx(20,48)`, `features/users/components/users-panel.test.tsx(42,45)`. Beklenen: sıra "önce ön yüz". Harita dışında tanı yok |
| (B) önce ön yüz (kaynak değişmeden): `auditor` satırları (`ROLE_LABEL`, `PERMS`), `hybrid` satırı (`RETRIEVAL_MODE_ROWS`, `rank: 4`), `locales/en/{auth,assistants}.json` çevirileri | **0** | **0** | `102 passed`, **2 todo**: S18b bekleyen `ROLE_LABEL.auditor`, `RETRIEVAL_MODE_ROWS.hybrid`. `PERMS.auditor` test dosyasında olduğu için S18b kapsamı dışında (ADR-094 ek 8) |
| (C) ardından kaynak | **0** | **0** | `102 passed`, 0 todo |

### Kaldırma — `DocumentStatus` −= `processing`

Harita `features/collections/status.ts` `STATUS`; iki değişmez karşılaştırma var.

Neden bu değer: `Role=member` ve `RetrievalMode=routed` kaldırmasının birinci adımı ürün kararı ister (rol tasarımı,
önerilen kip ve kart metni). Kanıt için hem harita satırı hem değişmez başvurusu olan, ürün kararı gerektirmeyen bir
değer seçildi. Aday taraması (`npm run enum-trial -- --remove`, HEAD 8002faa8):

| Aday | Kırılan yer |
|---|---|
| `WaitKind=memory` | 0 |
| `WaitKind=web` | 0 |
| `ChangeKind=resource_delete` | 0 |
| `DocumentStatus=processing` | 2 |
| `OperationKind=destructive` | 3 |

| Senaryo | `tsc -b` | vitest | Ayrıntı |
|---|---|---|---|
| Adım 1 atlanırsa (kaynak önce; negatif denetim) | 2 | 1 | `features/collections/api.ts(37,63)` ve `features/collections/status.ts(26,46)` `TS2367`; `enum-maps.test.ts` S18a kırmızı, 1 todo (`STATUS.processing`). `enumMap` satırı kırılmadı. Beklenen: adım 1 gerekli |
| 1) tüketici değişmez başvuruları kaldırır (iki `d.status === "processing"` karşılaştırması) | **0** | **0** | `102 passed` |
| 2) kaynak değeri kaldırır | **0** | **0** | `102 passed`, **1 todo** (`STATUS.processing` bekleyen) |
| 3) tüketici satırı siler | **0** | **0** | `102 passed`, 0 todo. `"İşleniyor"` çevirisi başka iki yerde kullanıldığı için kalır; `i18n-keys` "kullanılmayan çeviri yok" yeşil |

Kapı `src/features/collections`'ı da içerir; adım 1 / 2 / 3'te bu testler de yeşil.

### `npm run enum-trial -- --remove Role=member` (HEAD 2265b183, çıkış 0)

```text
Role kümesinden "member" kaldırılırsa kırılan yer: 9
  features/access/components/access-panels.test.tsx:29  USERS TS2322  Type '"member"' is not assignable to type '"owner" | "admin"'.
  features/auth/entry.test.ts:25  <module> TS2322  Type '"member"' is not assignable to type '"owner" | "admin" | null | undefined'.
  features/users/components/invite-user-dialog.tsx:49  form TS2322  Type '"member"' is not assignable to type '"owner" | "admin" | undefined'.
  features/users/components/user-access.test.tsx:13  AYSE TS2322  Type '"member"' is not assignable to type '"owner" | "admin"'.
  features/users/components/users-panel.test.tsx:23  USERS TS2322  Type '"member"' is not assignable to type '"owner" | "admin"'.
  features/users/components/users-panel.test.tsx:81  <module> TS2345  Argument of type '"member"' is not assignable to parameter of type '"owner" | "admin"'.
  features/users/roles.ts:10  ROLES TS2322  Type '"member"' is not assignable to type '"owner" | "admin"'.
  features/users/schemas.test.ts:41  <module> TS2345  Argument of type '"member"' is not assignable to parameter of type '"owner" | "admin"'.
  features/users/schemas.test.ts:42  <module> TS2345  Argument of type '"member"' is not assignable to parameter of type '"owner" | "admin"'.
```

- `enumMap` satırlarında (`ROLE_LABEL.member`, `PERMS.member`) tanı yok; harita satırı kaldırma adımı 3'ün işi.
- Plan sürüm 2'deki dosya başına ön ölçümden farkı:
  - `routes/ops/templates/$slug.tsx` api ve ops birlikte daraldığı için kırılmıyor;
  - `PERMS` ve `edit-user-dialog` desene taşındığı için listede yok (EN2 › Uygulamadaki sapmalar).

### Önceki koşular (kayıt)

| Koşu | HEAD | (A) | (B) | (C) | Kaldırma 1 / 2 / 3 |
|---|---|---|---|---|---|
| 1 | 8002faa8 | tsc 2 (yalnızca `enumMap` satırları), vitest 1 (`retrieval.test.ts`) | tsc 0, vitest 0, 1 todo | tsc 0, **vitest 1** (`retrieval.test.ts`) | 0 / 0 / 0 |
| 2 | 2be668dd | tsc 2 (yalnızca `enumMap` satırları), vitest 1 | tsc 0, vitest 0, 2 todo | tsc 0, **vitest 1** (`retrieval.test.ts:20` sabit liste) | 0 / 0 / 0 |
| 3 | 2265b183 | tsc 2 (yalnızca `enumMap` satırları), vitest 0 | tsc 0, vitest 0, 2 todo | **tsc 0, vitest 0** | 0 / 0 / 0 |

## 1. Bulgu (kapandı): `retrieval.ts` elle kopyası ekleme senaryosu (C)'yi kırıyordu

- **Ölçüm (HEAD 8002faa8):** `RetrievalMode`'a değer eklenince kaynak commit'inde `tsc -b`, `i18n-keys` ve `enum-maps`
  yeşil, ama `features/assistants/retrieval.test.ts` kırmızıydı.
  - `RETRIEVAL_MODES: readonly { value: RetrievalMode; … }[]` elle yazılmış bir değer listesiydi; testi `openapi.json` ile
    küme eşitliği istiyordu.
  - Ön yüz önce davranamıyordu: yeni değeri listeye yazmak `TS2322`. Kaynak önce davranınca test kırmızıydı.
  - Bu, ek 2 düzeltme 2'nin `Record` için gösterdiği çıkmazın test düzeyindeki aynısı. S18a görmüyordu, çünkü kırılma
    derlemede değil testteydi.
- **Karar (TL, 2026-11-24: "Adım 3h ekle (Önerilen)"; EN2 sürüm 6):** adım 3h @ 2be668dd.
  - `RETRIEVAL_MODES` → `enumMap(retrievalModeValues)<{ rank; label; help }>`, değerlerden türeyen ve `rank`'a göre sıralı
    liste.
  - Düzeltme @ 2265b183: testteki sabit liste kaldırıldı, `Object.freeze` eklendi.
  - Üçüncü koşuda (C) yeşil (§ 0).
- **İleride:** aynı sınıftan `features/users/roles.ts` `ROLES` (`{ value: Role; … }[]`) yeni değerde testi kırmıyor
  ama rolü sessizce dışarıda bırakıyor. EN2 sürüm 6 › İleride listesinde; kapsam genişlemez.
- **Reddedilen alternatif:** ek 3 metninin bu dosyayı adıyla istisna sayması. Kapalı liste daralmazdı, tek istisna
  kalıcı olurdu.

## 2. ADR-098 ek 3 (tam metin, `docs/adr/README.md`'de ek 2 düzeltme 3'ün ardına)

```markdown
**ADR-098 ek 3 (2026-11-24, EN2 adım 7b — `docs/planlar/EN2.md` sürüm 6 @ `ff679b3a` (adım 3h dahil), denetmen
UYGUN; taslak `docs/planlar/EN2-anayasa-7b.md`; anayasa incelemesi ŞARTLI UYGUN
`docs/denetim/2026-11-24-en2-7b-anayasa-incelemesi.md`, şartları bu metinde).** TL kararları (2026-11-24): K1 desen `--enum-values` + `enumMap` +
`z.enum(xValues)`, K4 teslimde bekleyen 0, K5 "Kapsamı genişlet", K9 "Yardımcı null satırı istemesin", K10 "Lint kuralı,
ayrı iş". Ek 2 düzeltme 2'nin geri dönüş koşulu sağlandı; kapalı liste daralır ve enum değeri ekleme / kaldırma sırası
yazılır. **Karar:**
1. **Kapalı listeden kalem çıkar:** ek 1 listesindeki "mevcut değer kümesine (enum) yeni değer eklendiğinde ön yüzde o
   üretilen tipe anahtarlı eşlemelerin (`Record<Enum, …>`) yeni değer satırları ve bu satırların getirdiği çeviri
   anahtarlarının `frontend/src/locales/en/*.json` karşılıkları" kalemi (ek 2 düzeltme 2 ve 3) listeden çıkar. Kaynağa
   bağlı dosyalar yeniden yalnızca üretilen dosyalar, docs/03 üretilen bölümleri, yeni kısıt anahtarı satırı ve taban
   silme / taşımadır.
2. **Yeni enum değeri (iki adım, aynı aşama):** (1) frontend-engineer `enumMap` satırını ve `locales/en` karşılığını
   yazar (satır fazla sayılır, S18b'de bekleyen); (2) kaynağın sahibi değeri ekler, kaynak commit'inde ön yüz yalnızca
   üretilen dosyaları içerir. Ölçüt her iki commit'te ön yüz `npx tsc -b --noEmit` ve
   `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil.
3. **Enum değeri kaldırma (üç adım, aynı aşama):** (1) tüketici değerin harita dışı değişmez başvurularını kaldırır
   (karşılaştırma, `case`, varsayılan, test fikstürü, alt küme süzgecindeki ad; değer tipte durduğu için yeşil); iş
   listesi plan zamanında `npm run enum-trial -- --remove <Şema>=<değer>` ile çıkar ve plana yazılır; (2) kaynağın
   sahibi değeri kaldırır (harita satırı bekleyen olur; değer `<ad>Values`'tan düştüğü için form ve seçenek listelerinden
   kendiliğinden kalkar); (3) tüketici `enumMap` satırını ve kullanılmayan çevirisini siler (test dosyalarındaki
   `enumMap` satırları S18b ve `enum-trial` tarafından raporlanmaz; plan zamanında `git grep -n "enumMap(<ad>Values" -- 'frontend/src/**/*.test.*'` ile bulunur, kaldırma iş listesine adım 3 kalemi olarak yazılır). Aynı sunucu kümesi api ve ops üretilen
   dosyalarını birlikte besler; araç ikisini birlikte daraltır.
4. **Teslim kapısı:** S18b bekleyen 0, ya da her bekleyen planda değer adıyla ve gerekçeyle yazılı (K4).
5. **B1 kapanır:** EN2'de bulunan "enum değeri eklemenin ve kaldırmanın kurala uygun yolu yok" boşluğu madde 2 ve 3 ile
   kapanır;
   EN2 süresince geçerli ara önlem (enum değeri ekleyen ya da kaldıran her plan TL'ye sorulur, K6) bu ekle kalkar.
Ek 2 düzeltmedeki "kaldırma / yeniden adlandırma / daraltma → önce tüketici, sonra sözleşme" ilkesi alan kaldırma, tip
daraltma ve yeniden adlandırma için geçerli kalır; enum değeri için madde 3'e daralır. §7.9 ile uyum: geriye uyum
tüketicinin üreticiden geniş olmasıdır — eklemede tüketici önce genişler, kaldırmada tüketici önce değişmez başvuruyu
bırakır, üretici sonra daralır. Harita satırı en son silinir, çünkü değer kümede durdukça satır zorunludur; kaynak
değeri kaldırınca satır bekleyen olur ve bekleyen satır çalışma anında haritaya girmez. Eski değerin veride kalması
kaynağın göç / veri dönüşümü işidir (§7.9).
**Gerekçe:** ek 2 düzeltme 2'nin geri dönüş koşulu ("ön yüzde üretilen enum'a anahtarlı eşlemeler tek bir desene
bağlanır ve yeni değer derlemeyi kırmadan eklenebilir hâle gelirse kalem listeden çıkar") sağlandı. Tek desen: `enumMap`
/ `z.enum(xValues)` / `nonNullValues` (ADR-094 ek 8, S18). Kanıt: (a) S18a sonuç denemesi — her üretilen kümeye bellekte
değer eklenince `tsconfig.app.json` ve `tsconfig.test.json` programlarında `enumMap` satırı dışında tanı yok; taban HEAD
8002faa8'de silindi; HEAD 2265b183'te 0 ihlal, 0 bekleyen; (b) kanıt denemesi (`docs/planlar/EN2-anayasa-7b.md` § 0; adım 3h
ve düzeltmesinden sonra HEAD `2265b183`'te yeniden koşuldu — (A) `tsc -b` 2 yalnızca `enumMap` satırlarında, vitest 0; (B) 0 / 0, 2 bekleyen; (C) 0 / 0; kaldırma 1 / 2 / 3 her biri 0 / 0): `Role`
(`as const` haritası ve test fikstürü) ve `RetrievalMode` (form) eklemesinde (B) önce ön yüz ve (C) ardından kaynak
commit'lerinde `tsc -b` 0 ve vitest 0; `DocumentStatus` kaldırmasında üç adımın her birinde `tsc -b` 0 ve vitest 0, adım 1
atlanınca kırmızı (`TS2367`).
**Reddedilenler:** kalemi tutmak (desen yerindeyken sahiplik istisnası gereksiz kalır, ek 1'in "dar liste" amacına
aykırı); eşlemeleri bilinmeyen değere dayanıklı yapmak (ek 2 düzeltme 2'de reddedildi, §4.2.6); `Partial` + testte
bekleyen (EN2 sürüm 1; sessiz yedek ya da kırmızı kaynak commit'i); kaldırmada "önce kaynak" iki adım (EN2 sürüm 1;
harita dışı değişmez başvurular kırılır, ölçüldü); her enum değişikliğinde TL'ye sormak (emsal birikir).
**Geri dönüş:** S18a kaldırılır ya da openapi-typescript `--enum-values` ile değer dizisi üretimi kalkarsa (ADR-094 ek 8
geri dönüşü), ya da üretilen enum'a bağlı bir tüketici deseni S18a dışına çıkarsa, kalem ek 2 düzeltme 2 biçimiyle listeye
geri döner (yeni ADR eki).
```

## 3. Daralma işaretleri (eski metin silinmez, işaretlenir; `docs/adr/README.md:4-5`)

Her paragrafın sonuna aynı biçimde eklenir:

- **Ek 1, Karar listesindeki kalemin hemen ardına** (`… karşılıkları (ADR-098 ek 2)` sonrasına):

  ```markdown
  [**ek 3 ile daraldı:** bu kalem ADR-098 ek 3 madde 1 ile listeden çıktı; geçerli liste ek 3'tedir.]
  ```

- **Ek 2 başlığı** — mevcut "(…; düzeltme 1–3 ile güncellendi, geçerli ölçüt düzeltmelerde)" yerine:

  ```markdown
  (…; düzeltme 1–3 ile güncellendi, ek 3 ile daraldı; geçerli ölçüt düzeltmelerde ve ek 3'te)
  ```

- **Ek 2 düzeltme (1)** — "mevcut alana yeni enum değeri → önce tüketici uyumu; kaldırma / yeniden adlandırma /
  daraltma → önce tüketici, sonra sözleşme (§7.9)." cümlesinin ardına:

  ```markdown
  [**ek 3 ile daraldı:** enum değeri için yeni değer iki adım (önce ön yüz satırı ve çeviri, sonra kaynak), kaldırma üç
  adım (değişmez başvurular → kaynak → satır ve çeviri); alan kaldırma, tip daraltma ve yeniden adlandırma için bu cümle
  geçerli.]
  ```

- **Ek 2 düzeltme 2** — paragraf sonuna:

  ```markdown
  [**ek 3 ile daraldı:** geri dönüş koşulu sağlandı (EN2, S18); "yeni değer satırları kaynak commit'ine" kararı ve kapalı
  liste kalemi ek 3 madde 1–2 ile geçersiz.]
  ```

- **Ek 2 düzeltme 3** — paragraf sonuna:

  ```markdown
  [**ek 3 ile daraldı:** kalemin çeviri kapsamı kalemle birlikte çıktı; ölçüt ek 3 madde 2'de `enum-maps.test.ts` ile
  genişledi.]
  ```

## 4. Süreç metinleri (tam satırlar)

### 4.1 `.claude/skills/team-workflow/SKILL.md` › Paralel çalışma ve göç başı

Özet madde — mevcut "**Kaynak adımı tüketicinin derlemesini kırmaz (ADR-098 ek 2):** …" maddesinin yerine:

```markdown
- **Kaynak adımı tüketicinin derlemesini kırmaz (ADR-098 ek 2, ek 3):** başka sahipli tüketicisi olan şema
  değişikliğinde kaynak adımın commit'inde ön yüz `npx tsc -b --noEmit` ve
  `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` de yeşil olmalı. Yeni alan varsayılan değersiz
  `T | None = None` (üretilen tipte `?:`); yeni enum değerinde önce frontend-engineer `enumMap` satırını ve
  `locales/en` karşılığını yazar, sonra kaynak değeri ekler; enum değeri kaldırmada üç adım: tüketici değişmez
  başvuruları kaldırır → kaynak değeri kaldırır → tüketici satırı ve çevirisini siler (iş listesi
  `npm run enum-trial -- --remove <Şema>=<değer>`); alan kaldırma / daraltmada önce tüketici; yeniden adlandırma ekle →
  geç → kaldır. Ayrıntı: `.claude/agents/planner.md` › İş bölümü.
```

Kapalı liste — mevcut "**Kaynağa bağlı dosyalar (ADR-098 ek 1, TL 2026-11-24) — kapalı liste:** …" maddesinin yerine:

```markdown
- **Kaynağa bağlı dosyalar (ADR-098 ek 1, ek 3) — kapalı liste:** yalnızca `frontend/src/lib/{openapi.json,ops-openapi.json,api-types.gen.ts,ops-api-types.gen.ts}`, docs/03'ün üretilen bölümleri, `infra/limits.toml`'da yeni kısıt anahtarı satırı ve taban dosyalarında (`backend/tests/baselines/*`, `frontend/src/baselines/*`, ruff `noqa` tabanı) kodu düzeltilen ihlalin satırını silme ya da §15 madde 32'ye göre taşıma. Bunlar testler gereği
  kaynağı değiştiren sahibin commit'ine girer; dosyanın sahibi danışılandır. Commit iletisinde her biri için satır:
  `Bağlı dosya: <yol> (sahip: <rol>, danışıldı)`. Listeye ekleme ADR ekidir; listede olmayan yol için "yalnızca
  kendi yolların" kuralı geçerlidir. Yeni enum değerinin ön yüz satırları listede değildir: frontend-engineer kendi
  adımında, kaynaktan önce yazar (ADR-098 ek 3).
```

### 4.2 `.claude/agents/planner.md` › İş bölümü

"Adım sırası" maddesinin yerine:

```markdown
- Adım sırası: ekleme ise sözleşme ve göç önce, tüketici sonra; kaldırma / daraltma ise tüketici önce (ekle → dağıt →
  kaldır, §7.9). İstisna: üretilen değer kümesine (enum) yeni değerde ön yüz satırı önce gelir, enum değeri kaldırmada
  üç adım (ayrıntı aşağıdaki madde, ADR-098 ek 3).
```

"**Kaynak adımı başka sahipli tüketicinin derlemesini kırmaz**" maddesinin ilk satırı ve enum / kaldırma alt maddeleri:

```markdown
- **Kaynak adımı başka sahipli tüketicinin derlemesini kırmaz (ADR-098 ek 2, ek 3):** ölçüt, kaynak adımın commit'inde
  ön yüz `npx tsc -b --noEmit` ve `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil. Durumlar:
  - yeni alan → ilk adımda **varsayılan değersiz** `T | None = None` (openapi-typescript 7 `defaultNonNullable` varsayılanı
    `true`: varsayılan değerli alan üretilen tipte zorunlu çıkar — RM `retrieval_mode` kırığı); yeniden üretilen
    `*.gen.ts`'te alan `?:` olmalı. Daraltma ayrı adım ya da planda "daraltılmayacak, çünkü …" notu (zorunlu);
  - mevcut değer kümesine yeni enum değeri → iki adım: önce frontend-engineer `enumMap` satırını ve `locales/en`
    karşılığını yazar (S18b'de bekleyen), sonra kaynağın sahibi değeri ekler; kaynak commit'inde ön yüz yalnızca
    üretilen dosyalar;
  - enum değeri kaldırma → üç adım: (1) tüketici harita dışı değişmez başvuruları kaldırır, (2) kaynak değeri kaldırır,
    (3) tüketici `enumMap` satırını ve kullanılmayan çevirisini siler. Adım 1'in iş listesi plan zamanında
    `cd frontend && npm run enum-trial -- --remove <Şema>=<değer>` ile ölçülür ve "Bugün (ölçüldü)"ye yazılır; test
    dosyalarındaki `enumMap` satırları (S18b ve `enum-trial` raporlamaz) plan zamanında `git grep -n "enumMap(<ad>Values" -- 'frontend/src/**/*.test.*'` ile bulunur, kaldırma iş listesine adım 3 kalemi olarak yazılır;
  - alan kaldırma / tip daraltma → önce tüketici, sonra sözleşme (§7.9 ekle → dağıt → kaldır);
  - yeniden adlandırma → yeni adı ekle (yeni alan kuralı) → tüketici geçer → eski adı kaldır.
  Dış şemada daraltma `public-api-engineer` onayı ve docs/03 › Hata kodu değişiklikleri duyurusu ister.
```

### 4.3 `.claude/agents/auditor.md`

Tasarım kapısı madde 11 — yerine:

```markdown
11. **Başka sahipli tüketicisi olan şema değişikliği** (üretilen tip, dış şema): adım sırası tüketici derlemesini
    kırmıyor mu (ADR-098 ek 2, ek 3: yeni alan varsayılan değersiz `T | None = None`; yeni enum değerinde önce ön yüz
    `enumMap` satırı ve çevirisi, sonra kaynak; enum değeri kaldırmada üç adım ve adım 1'in `enum-trial --remove`
    listesi planda; test dosyalarındaki `enumMap` satırları (S18b ve `enum-trial` raporlamaz) plan zamanında `git grep -n "enumMap(<ad>Values" -- 'frontend/src/**/*.test.*'` ile bulunur, kaldırma iş listesine adım 3 kalemi olarak yazılır; ölçüt ön yüz `tsc -b` + `i18n-keys` + `enum-maps` testleri; alan kaldırma / daraltmada önce tüketici;
    yeniden adlandırma ekle → geç → kaldır; daraltma adımı ya da "daraltılmayacak" notu)?
```

Teslim kapısı — "Bak:" listesine madde 11:

```markdown
11. **Üretilen değer kümesi (S18, ADR-094 ek 8, ADR-098 ek 3):** `npx vitest run src/enum-maps.test.ts` S18a 0 ihlal
    ve S18b bekleyen (todo) 0 mı; değilse her bekleyen planda değer adıyla ve gerekçeyle yazılı mı (K4)? Enum değeri
    kaldıran aşamada test dosyalarındaki `enumMap` satırları (S18b ve `enum-trial` raporlamaz; plan zamanında `git grep -n "enumMap(<ad>Values" -- 'frontend/src/**/*.test.*'` ile bulunur, kaldırma iş listesine adım 3 kalemi olarak yazılır) listede ve
    silinmiş mi? `enumMap` aramasında `!` ya da `as` var mı (boş alan denetimini atlatır; `no-non-null-assertion` lint
    planı yürürlüğe girene kadar inceleme maddesi, EN2 K10)?
```

### 4.4 `.claude/agents/reviewer.md` (K10 "reviewer ve teslim" der; tutarlılık için)

"Standartlar ve örnekler" madde 4'ün yerine:

```markdown
4. **Sessiz hata, tip tasarımı** — `review-format` dar listeleri; `enumMap` haritasında boş alan `!` ya da `as` ile
   atlatılarak aranıyor mu (EN2 K10; `no-non-null-assertion` lint planına kadar).
```

### 4.5 `.claude/skills/backend-gates/SKILL.md` › Kapı komutları

İkinci madde — yerine:

```markdown
- Uç ya da şema değişince ön yüz tiplerini üret (`frontend-gates` › `npm run gen:api`); yoksa
  `backend/tests/test_openapi_contract.py` kırılır. Üretilen tip değiştiyse commit'ten önce
  `cd frontend && npx tsc -b --noEmit && npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` da koş: kırılırsa
  başka sahipli tüketici bozulmuş demektir (ADR-098 ek 2, ek 3) — commit'leme, yöneticiye bildir. Enum değeri
  ekliyorsan ön yüz satırı senden önce gelmiş olmalı; kaldırıyorsan adım 1 (değişmez başvurular) bitmiş olmalı. Enum
  değeri ekleyen ya da kaldıran kaynak adımında tüketici özelliğin vitest dizinini de koş
  (`npx vitest run src/features/<özellik>`; özellikler plandaki `enumMap` / `xValues` kullanım yerlerinden): test düzeyindeki
  kırılmayı S18a görmez (EN2 3h, `retrieval.test.ts`).
```

### 4.6 `.claude/skills/frontend-gates/SKILL.md`

Kapı komutları bloğunda iki `npx -y openapi-typescript@7.13.0 …` satırının yerine:

```bash
npm run gen:types                    # iki *.gen.ts, openapi-typescript 7.13.0 --enum-values (CI ile aynı)
```

"Geliştirirken" maddesinin yerine:

```markdown
- **Geliştirirken:** `npx vitest run src/features/<özellik>` ve kural testleri
  `npx vitest run src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts`; üretilen değer kümesine
  dokunduysan `npx vitest run src/enum-maps.test.ts` (S18, ≈ 15 sn). Enum değeri kaldıran planın iş listesi:
  `npm run enum-trial -- --remove <Şema>=<değer>`.
```

Ortak yardımcılar tablosuna iki satır (`StatusTone` satırının ardına):

```markdown
| `frontend/src/lib/enum-map.ts::enumMap` | Üretilen değer kümesine anahtarlı harita: `enumMap(xValues)<V>({…})`; eksik satır derleme hatası, fazla (bekleyen) satır haritaya girmez (S18) |
| `frontend/src/lib/enum-map.ts::nonNullValues` | `*AnyOf0Values` dizisinden null'ı atar; form `z.enum(nonNullValues(x))`; boş alan kullanım yerinde denetlenir (K9) |
```

Örnek — `frontend/src/features/collections/status.ts` örneğinin başlığı ve kod bloğu yerine (HEAD'deki gerçek metin):

````markdown
`frontend/src/features/collections/status.ts` — üretilen değer kümesine anahtarlı harita `enumMap` ile, ton `StatusTone`:

```ts
export const STATUS = enumMap(documentStatusValues)<{ label: string; tone: StatusTone }>({
  pending: { label: k("Sırada"), tone: "neutral" },
  processing: { label: k("İşleniyor"), tone: "warning" },
  ready: { label: k("Hazır"), tone: "success" },
  failed: { label: k("İşlenemedi"), tone: "danger" },
})
```

Form listesi üretilen diziden (`frontend/src/features/users/schemas.ts`):

```ts
const roleField = z.enum(roleValues)
```
````

Giriş paragrafındaki denetleyen testler listesine `frontend/src/enum-maps.test.ts` eklenir:

```markdown
`docs/design-dna.md`; ayrıntılı ön yüz kod standardı `docs/10-portal-tasarim.md` › Kod standardı. Denetleyen testler
`frontend/src/architecture.test.ts`, `frontend/src/code-standard.test.ts`, `frontend/src/i18n-keys.test.ts`,
`frontend/src/enum-maps.test.ts`.
```

## 5. ANAYASA §11 madde 1

Anlamı değişmez: cümle listeyi adıyla değil atıfla anar ve ek 3 listeyi yalnızca kısaltır (yeni istisna eklemez). Yalnızca
atıf güncellenir (inceleme önerisi 3), `docs/ANAYASA.md:757`:

```markdown
  kaynağa bağlı dosyaların kapalı listesidir (ADR-098 ek 1, ek 3, `team-workflow` › Kaynağa bağlı dosyalar).
```

## 6. Eskime ve kayıt denetimi (yürürlük commit'inde)

- `cd backend && uv run pytest tests/test_agent_docs.py -q` (rol / skill metinleri eskime testi) → 0.
- Ek 1 listesi ile `team-workflow` listesinin birebir aynılığı (4. tur kaydındaki yöntem: "yalnızca … taşıma" aralığı
  karşılaştırılır) → `True`.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına → 0.

## İnceleme 1 → taslak değişiklikleri (`docs/denetim/2026-11-24-en2-7b-anayasa-incelemesi.md`, ŞARTLI UYGUN)

| Şart / öneri | Değişiklik |
|---|---|
| Şart 1 (bulgu 1): "§7.9 ile uyum" cümlesindeki "(eski değer veride kalmış olabilir)" yanlış yetenek iddiası | § 2 ek 3: parantez kalktı. Yeni gerekçe: değer kümede durdukça satır zorunlu; bekleyen satır çalışma anında haritaya girmez; eski değerin veride kalması kaynağın göç / veri dönüşümü işi (§7.9) |
| Şart 2 (bulgu 2): test dosyası `enumMap` satırları üç yerde farklı yazılmış | Ek 3 madde 3, § 4.2 planner, § 4.3 auditor tasarım madde 11 ve teslim madde 11 aynı ifadeyi kullanıyor: "plan zamanında `git grep -n "enumMap(<ad>Values" -- 'frontend/src/**/*.test.*'` ile bulunur, kaldırma iş listesine adım 3 kalemi olarak yazılır". `enum-trial`'ın bunları bildirmediği de yazıldı. ADR-094 ek 8 ("kaldırma denemesinin iş listesine … kaldırma adımı 3") ile hizalı. Komut depo kökünden denendi: `users-panel.test.tsx:42` `PERMS` bulundu |
| Şart 3 (bulgu 3): B1 tanımı eksik | Ek 3 madde 5: "enum değeri eklemenin ve kaldırmanın kurala uygun yolu yok"; madde 2 ve 3 ile kapanır |
| Öneri 1: test düzeyi kırılma | § 4.5 backend-gates: enum değeri ekleyen ya da kaldıran kaynak adımında tüketici özelliğin vitest dizini de koşulur |
| Öneri 3: §11 atfı ve kayıt yolu | § 5: §11 madde 1 atfı "(ADR-098 ek 1, ek 3, …)"; ek 3 başlığına bu inceleme kaydının yolu |
| Öneri 5: § 4.2 yer tutucusu | "yeni alan" alt maddesi `planner.md:93-95`'in harfiyen metniyle değiştirildi |
| Öneri 2 (`test_agent_docs` bugün kırmızı; 7b push'tan önce yürürlüğe girmeli) | Taslakta değişiklik yok; yöneticinin sıra notu. § 4.6 çapası `frontend-gates/SKILL.md:109` kırığını gideriyor |
| Öneri 4 (`auditor.md` madde 10 listesine `enum-maps.test.ts`; docs/10:901 atfı) | Bu taslağın kapsamı dışında (ayrı anayasa değişikliği / frontend-engineer belge değişikliği) |
