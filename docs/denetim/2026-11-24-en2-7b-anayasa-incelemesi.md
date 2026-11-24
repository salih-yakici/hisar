PLAN SÜRÜMÜ: `4124d27720d1a5d6af69b5649c04c852ee83100c` — `docs/planlar/EN2-anayasa-7b.md` (taslak, sürüm 6 notlu; EN2 sürüm 6 @ `ff679b3a` adım 7b)
KARAR: ŞARTLI UYGUN
ÖZET: Taslak ADR-098 ek 1, ek 2 ve düzeltme 1–3 ile, ADR-094 ek 8 ile ve §10, §11 ile tutarlı. Kanıtı geçici kopyada yeniden ölçtüm ve ek 2 düzeltme 2'nin geri dönüş koşulunun sağlandığını gördüm. Süreç metinleri, şu anda kırmızı olan bir çapayı düzeltiyor ve yeni çapa kırmıyor. Ek 3 metninde üç düzeltme gerekli: biri yanlış bir yetenek iddiası, biri birbiriyle çelişen ve uygulanabilirliği eksik bir iş listesi tarifi, biri de B1'in eksik tanımı.

BULGULAR (önem sırasıyla):
1. [ANAYASA §12, §7.9; ADR-094 ek 8] `docs/planlar/EN2-anayasa-7b.md` § 2, ek 3 "§7.9 ile uyum" cümlesi — Metin "harita satırı en son silinir (eski değer veride kalmış olabilir)" diyor. Bu yanlış bir yetenek iddiası. Bekleyen satır çalışma anında haritaya girmediği için veride kalan eski değere karşı koruma sağlamaz. Kanıt: `frontend/src/lib/enum-map.ts:8-12` yalnızca `known.has(key)` olan satırları döndürüyor (`Object.entries(rows).filter(([key]) => known.has(key))`). Belge yorumu da aynısını söylüyor: "Kümede olmayan (bekleyen) satır derlenir ama dönen haritaya girmez". Sonuç olarak kaldırma adımı 2'den sonra `STATUS["processing"]` çalışma anında `undefined` olur. Satırın en son silinmesinin gerçek sebebi tür denetimi: değer kümede durdukça satır zorunlu. Eski değerin veride kalması kaynak tarafının göç / veri dönüşümü işidir (§7.9). Düzeltme: parantezi kaldırın ve şunu yazın: "harita satırı en son silinir, çünkü değer kümede durdukça satır zorunludur; bekleyen satır çalışma anında haritaya girmez, eski değerin veride kalması kaynağın göç / veri dönüşümü işidir (§7.9)".
2. [ADR-094 ek 8 "Test dosyasındaki bekleyen satır"; §10 uygulanabilirlik] Taslak § 2 madde 3, § 4.2 ve § 4.3 — Test dosyalarındaki `enumMap` satırlarının yeri üç ayrı biçimde yazılmış:
   - ek 3 madde 3: "adım 1'in listesinde yazılır";
   - planner metni: "adım 3'ün listesine adıyla girer";
   - ADR-094 ek 8: "kaldırma denemesinin iş listesine … (kaldırma adımı 3)".

   "Adım 1'in listesi" ifadesi bu satırın adım 1'de silineceği gibi okunabilir. Değer o sırada hâlâ kümede olduğu için bu silme eksik anahtar demektir ve adım 1 commit'i kırmızı olur. Üstelik plan iş listesini `enum-trial --remove` ile çıkarıyor, ama araç bu satırları hiç bildirmiyor. Kanıt: HEAD 2265b183 kopyasında `npm run enum-trial -- --remove Role=member` 9 yer listeledi, `features/users/components/users-panel.test.tsx:42` `PERMS.member` aralarında yok. Taslak § 0 da bunu söylüyor ("`enumMap` satırlarında … tanı yok"). S18b de test dosyalarını hariç tutuyor (`frontend/src/test/rules/enum-trial.ts:28` `EXCLUDED`). Yani satırı hiçbir araç bulmuyor ve planlayıcının yöntemi yazılı değil. Bugün bu durumda tek çağrı var: `git grep "enumMap(" -- '*.test.*'` → `users-panel.test.tsx:42` (artı `lib/enum-map.test.ts`'in yerel `modeValues`'u). Düzeltme: ek 3 madde 3, planner ve auditor metninde aynı ifadeyi kullanın: "test dosyalarındaki `enumMap(<ad>Values)` satırları plan zamanında `git grep -n "enumMap(<ad>Values" -- 'frontend/src/**/*.test.*'` ile bulunur, kaldırma iş listesine adım 3 kalemi olarak yazılır". ek 8'deki "kaldırma adımı 3" ile de hizalı olsun.
3. [ANAYASA §12 (doğru kayıt); EN2 `docs/planlar/EN2.md:85`] Taslak § 2 madde 5 — B1'i "enum değeri kaldırmanın kurala uygun yolu yok" diye tanımlıyor. Oysa EN2'de B1 genişletilmiş: "ekleme yönünde de kural yolu yok … Kaldırmada kaynak önce davranırsa …". Düzeltme: "enum değeri eklemenin ve kaldırmanın kurala uygun yolu yok" boşluğu madde 2 ve 3 ile kapanır.

Doğrulananlar:
- **§10 TL onayı:** commit 4124d277 iletisinde `TL onayı: 2026-11-24 — "Onaylıyorum (Önerilen)"` var. `git diff 4124d277 -- docs/planlar/EN2-anayasa-7b.md` boş.
- **ADR-098 ek 1, ek 2, düzeltme 1–3:**
  - Madde 1'den sonra kalan liste ek 1'in "yalnızca … §15 madde 32'ye göre taşıma" aralığıyla birebir aynı. Taslak § 4.1'deki `team-workflow` metniyle karşılaştırdım.
  - Ek 2'nin genel ilkesi (önce tüketici) enum için yeniden uygulanabilir oluyor. Düzeltme 2'nin TS2353 / TS2741 çıkmazını `enumMap`'in `Record<E,V> & Record<string,V>` imzası kaldırıyor.
  - Daralma işaretleri eski metni silmiyor (`docs/adr/README.md:4-5`).
  - Geriye kalan eski metin sadece dört dosyada: `auditor.md:72-73`, `planner.md:91-97`, `backend-gates/SKILL.md:40`, `team-workflow/SKILL.md:125-130`. Dördü de taslakta. `devops.md`, `platform-engineer.md`, `frontend-engineer.md` ve CLAUDE.md'de kalem yok.
- **ADR-094 ek 8:** S18a / S18b tanımı, test dosyası kapsamı ve K4 ile çelişki yok (2. bulgudaki ifade farkı dışında). 7a 2. tur önerisi 1 auditor teslim maddesi 11'de karşılanmış.
- **§11 madde 1:** liste atıfla anılıyor, ek 3 yeni istisna eklemiyor. Metnin değişmemesi doğru.
- **Kanıt (Soru 2), kendim ölçtüm.** HEAD 2265b183 `frontend` dizinini `git archive` ile oturum geçici dizinine açtım. `node_modules` girdilerini tek tek bağladım, `.tmp` kopyada yerel kaldı. Kaynak değişikliğini JSON'daki enum'u değiştirip `npm run gen:types` koşarak taklit ettim. Değişmemiş JSON'dan üretilen dosya depodakiyle aynı çıktı (`diff -q`). Kapı komutu: taslak § 0'daki `tsc -b` ve vitest (6 yol). Sonuçlar:

  | Durum | tsc -b | vitest |
  |---|---|---|
  | Taban | 0 | 0, 31 dosya, 102 geçti |
  | (B) önce ön yüz: `ROLE_LABEL.auditor`, `PERMS.auditor`, `hybrid` rank 4, `locales/en` | 0 | 0, 102 geçti, 2 todo |
  | (C) ardından kaynak | 0 | 0, 102 geçti, 0 todo |
  | (C)'de tam `npx vitest run` | — | 152/153 dosya geçti; tek kırmızı `lib/errors.test.ts`, kopyada `docs/03` olmadığı için (ENOENT), enum ile ilgisiz |
  | `enum-trial --remove DocumentStatus=processing` | — | çıkış 0; 2 yer (`api.ts:37`, `status.ts:26`, TS2367) |
  | Kaldırma adım 1 | 0 | 0, 102 geçti |
  | Kaldırma adım 2 | 0 | 0, 102 geçti, 1 todo |
  | Kaldırma adım 3 | 0 | 0, 102 geçti, 0 todo |
  | `enum-trial --remove Role=member` | — | 9 yer, taslaktaki listeyle birebir aynı |

  Geri dönüş koşulunun iki şartı da tutuyor:
  - "Tek desen": S18a, `enum-maps.test.ts` tabansız ve yeşil.
  - "Yeni değer derlemeyi kırmadan eklenebilir": (B) ve (C).

  Ana ağaç ve git durumu değişmedi, kopya silindi.
- **Çapalı satırlar ve eskime testi (Soru 3):**
  - `cd backend && uv run pytest tests/test_agent_docs.py -q` bugün HEAD'de **kırmızı** (çıkış 1). Sebep: `test_example_anchors_resolve` — `frontend-gates/SKILL.md:109` "status.ts içinde 0 kez: export const STATUS: Record<DocumentStatus, …>".
  - Kırılma 09b946a7'den (EN2 3e, push edilmedi) beri var. EN2 planı (`docs/planlar/EN2.md:722`) bu örneği 7b'ye bırakmıştı.
  - Taslak § 4.6'nın iki yeni çitinin ilk satırları HEAD'de tam bir kez geçiyor: `export const STATUS = enumMap(documentStatusValues)<…>({` `status.ts:8`'de, `const roleField = z.enum(roleValues)` `schemas.ts:10`'da. Çapaları (çitten önceki son yol) doğru dosyaları gösteriyor.
  - Yeni yol span'ları var: `frontend/src/lib/enum-map.ts::enumMap` / `::nonNullValues` dışa aktarılmış, `frontend/src/enum-maps.test.ts` mevcut. `*` / `<…>` içerenler kural gereği atlanıyor.
  - `npm run gen:types` ve `npm run enum-trial` `package.json`'da var (kural 5).
  - CI'daki `npm run gen:types` adımı `GATE_TOOL` kapsamında değil, kural 5 etkilenmiyor. `.github/workflows/ci.yml:126` ile aynı.
  - Bugünkü `frontend-gates` kapı bloğu `--enum-values` olmadan üretiyor ve CI ile ayrışmış durumda. Taslak bunu da düzeltiyor.
  - Öteki metinlerde (team-workflow, planner, auditor, reviewer, backend-gates) çit yok, çapa riski yok.
- **Uygulanabilirlik (Soru 4):** adım 1'in iş listesi harita dışı değişmez başvurular için `enum-trial` ile eksiksiz çıkıyor (ölçüldü). Eksik kalan yalnızca test dosyası `enumMap` satırları (2. bulgu).

Şartların durumu (önceki kayıtlar): 7a 2. tur önerisi 1 (auditor teslim maddesine test dosyası bekleyenleri) → karşılandı, taslak § 4.3 teslim madde 11. EN2 v6 önerisi 4 (7b kanıtı 3h commit'inden sonraki koşuya bağlansın, çıkış kodları istenecek) → karşılandı, § 0 ve yukarıdaki kendi ölçümüm.

Önceki kararımın düzeltilmesi (§12): `docs/denetim/2026-11-24-en2-v6-tasarim.md` öneri 1 ("sıra somut diziyle yazılmalı: `["routed","auto","always"]`") yanlıştı. Bu biçim yeni değer eklenince (C) senaryosunu kırar; 2be668dd'deki kırmızı tam olarak buydu. Öneriyi geri çekiyorum. 2265b183'teki biçim (küme eşitliği, bilinen üç kipin göreli sırası, farklı ve artan rank) doğru.

ÖNERİLER (karar etkilemez):
1. Kaynak commit ölçütü (`tsc -b` + `i18n-keys` + `enum-maps`) test düzeyindeki kırılmayı görmüyor. `retrieval.test.ts` olayı bu sınıftandı ve S18a da görmüyor. Bugün tam vitest (C)'de yeşil (ölçüldü). Yine de enum değeri ekleyen / kaldıran kaynak adımında `backend-gates` tüketici özelliğin vitest dizinini de koşturabilir.
2. Bugün `test_agent_docs` kırmızı. 7b, EN2 push'undan önce yürürlüğe girmeli; tasarım kaydı da bunu not etsin.
3. §11 madde 1 atfı "(ADR-098 ek 1, ek 3, …)" olabilir. Ek 3 başlığına bu anayasa incelemesinin kayıt yolu eklenebilir (ek 1 ve düzeltmelerdeki emsal).
4. `auditor.md` tasarım kapısı madde 10'daki kural dosyası listesinde `frontend/src/enum-maps.test.ts` yok (ADR-094 ek 8 onu kod standardı kuralı sayıyor). Ayrı anayasa değişikliğinde eklenebilir. `docs/10-portal-tasarim.md:901`'deki "ADR-098 ek 2" atfı frontend-engineer'ın bir sonraki belge değişikliğinde "ek 3" yapılabilir.
5. Taslak § 4.2'deki "yeni alan → (mevcut metin aynen kalır)" bir yer tutucu. Yönetici aktarırken `planner.md:93-95`'teki metni harfiyen korumalı.
