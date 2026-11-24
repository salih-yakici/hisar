PLAN SÜRÜMÜ: `e81a0f040d815bf137ac44e76e0cbe4c4800503f` — `docs/planlar/EN2.md` (sürüm 8) › "Adım 7c" (ADR-098 ek 3 ve ADR-094 ek 8 kapsam notları)
KARAR: ŞARTLI UYGUN
ÖZET: İki not da ek 3'ün kararını değiştirmeden "tek desen" iddiasının kapsamını yazıyor. docs/10'un b565e7a4'te daraltılmış S18a satırıyla ve "İleride" listesiyle örtüşüyorlar. Notlarda iki sorun var. Birincisi, ek 8 notu S18a'nın yapmadığı bir zorlamayı iddia ediyor. İkincisi, ek 3 notu ek 3'ün geri dönüş koşulunun harfiyle çelişiyor.
BULGULAR (önem sırasıyla):
1. [ANAYASA §12 (yetenek iddiası doğrulanır); ADR-094 ek 8] `docs/planlar/EN2.md` @ e81a0f04, Adım 7c, ek 8 notu: "S18a, denemenin değer eklemediği `enumMap` çağrısını da ihlal sayar (değer dizisi üretilen `<ad>Values` olmalı)". Ba729d60'ın kodu bunu yalnızca **üretilen dosyadaki bir ada başvuran** çağrılar için yapıyor. Parantez ise S18a'nın değer dizisinin üretilen dizi olmasını zorladığı gibi okunuyor.
   Kanıt:
   - `frontend/src/test/rules/enum-trial.ts`, `diagnose` çağrıyı sayıya yalnızca `usesGenerated(n, checker, texts)` doğruysa ekliyor. `usesGenerated` değer argümanında üretilen dosyada tanımlı bir tanıtıcı arıyor (yayma dahil).
   - `silent` yalnızca bu kümeden hesaplanıyor (`enumAdditionTrial`).
   - Tamamen elle yazılmış dizi (`enumMap(["a","b"] as const)`) sayılmıyor, ihlal de olmuyor.
   - Üretilen ve yerel değerleri karıştıran çağrı geçiyor. Örnek: `components/shared/chat/action-approval.tsx:193` `[...actionOutcomeValues, ...LOCAL_STATES]`.
   - Bugün uygulama kodunda elle diziyle kurulmuş çağrı yok (`git grep "enumMap("`). Yerel `modeValues` yalnızca `lib/enum-map.test.ts`'te.

   Düzeltme: parantezi şöyle değiştirin: "üretilen `<ad>Values`'a başvuran (yayma dahil) her `enumMap` çağrısının `rows`'unda deneme tanı üretmelidir, üretmeyen çağrı ihlaldir; tamamen elle değer dizisiyle kurulan çağrıyı S18a görmez (`enum-map.ts` belge yorumundaki 'elle liste değil' koşulu inceleme maddesidir)".
2. [ADR-098 ek 3 › Geri dönüş; ANAYASA §12 (ADR metninin iç tutarlılığı)] Adım 7c, ek 3 notu. Ek 3'ün geri dönüş koşulu `docs/adr/README.md:4638-4640`'ta: "ya da üretilen enum'a bağlı bir tüketici deseni S18a dışına çıkarsa, kalem ek 2 düzeltme 2 biçimiyle listeye geri döner". Not ise "Yeni değerde derlemeyi kırmayan elle kopya değer listeleri … S18a'nın dışındadır" diyor. Harfiyen okununca not geri dönüş koşulunu tetikliyor. Plan gerekçesi ("geri dönüş koşulu hâlâ sağlanıyor") bunu ADR metnine taşımıyor. Notun "Ek 3'ün kararı … değişmez" cümlesi de geri dönüşü kapsamıyor.

   Düzeltme: ek 3 notuna bir cümle ekleyin: "Geri dönüş koşulundaki 'S18a dışına çıkan tüketici deseni' yeni değerde derlemeyi kıran desendir; derlemeyi kırmayan elle kopya kaynak commit'ini kırmadığı için kalemin geri dönüşünü gerektirmez."

Doğrulananlar:
- **§10:**
  - e81a0f04 iletisinde `TL onayı: 2026-11-24 — "Onaylıyorum (Önerilen)"` satırı var.
  - Tasarım kaydı `docs/denetim/2026-11-24-en2-v8-tasarim.md` adef0075'te.
  - Notlar yeni karar eklemiyor ve eski metni silmiyor; köşeli parantezli işaret biçimi ek 3'ün daralma işaretleriyle aynı.
  - Çapa cümleleri ADR'de var: ek 8 "Biçimden bağımsızdır (…)" satır 4331'de, ek 3 Gerekçe "(a) S18a sonuç denemesi" satır 4628'de.
- **ba729d60 testleriyle örtüşme (`frontend/src/enum-maps.test.ts`):**
  - "değer eklenmeyen çağrı": `trial.silent` boş ve `rowDiagnostics >= enumMapCalls` beklentisi var (kapsamı bulgu 1'de).
  - "üretilen dosya eksikse hata": test "üretilen dosya eksikse deneme ve S18b hata fırlatır" (`enum-trial.ts:116`).
  - "aynı adlı dizi farklıysa hata": test "S18b aynı adlı dizi … hata fırlatır" (`enum-trial.ts:321`). Hatayı yalnızca S18b atıyor; "S18 hata verir" doğru, çünkü `pendingEnumRows(ROOT)` dosya toplanırken çağrılıyor.
- **Ölçüm:** HEAD b565e7a4'te ana ağaçta `npx vitest run src/enum-maps.test.ts` koştu: çıkış 0, 5 geçti, todo yok. Git durumu değişmedi.
- **docs/10 (b565e7a4, satır 901):** S18a satırı "yeni değerde derlemeyi kıran tüketici … biçimden bağımsız yakalanır. Yeni değerde derlemeyi kırmayan elle kopya değer listesini … S18a görmez" diyor. Ek 8 notuyla aynı daraltma.
- **Kalan elle kopyalar:**
  - `features/users/roles.ts` `ROLES` (`{ value: Role; … }[]`) ve `features/collections/types.ts:12` `CollectionAccess` hâlâ elle kopya.
  - İkisi de EN2 › İleride'de; `ROLES` için 3i dışı gerekçe yazılı.
- **Eskime:** `test_agent_docs` ADR'yi taramıyor, notlar çapa riski taşımıyor. `ROLES` ve `CollectionAccess` adları desene alındıklarında not tarihsel kalır. Bu eskime değil, kayıttır.

Şartların durumu (önceki kayıtlar): 7c için önceki anayasa incelemesi yok. Sürüm 7 tasarım kaydının şart 1'i notlara işlenmiş ("ba729d60'ın S18 koşulları; kalan elle kopyalar"). İçeriğinin kapsamı bulgu 1'de daraltılmalı.

ÖNERİLER (karar etkilemez):
1. Ek 3 Gerekçe'de (a) ve (b) tek cümlede. "(a) … cümlesinin ardına" ifadesi, notun (a) ile (b) arasına girmesi diye okunabilir. Aktarım yeri "Gerekçe'nin 'adım 1 atlanınca kırmızı (`TS2367`).' cümlesinin ardına" diye yazılabilir.
2. `docs/10-portal-tasarim.md:901` hâlâ "(ADR-094 ek 8, ADR-098 ek 2)" diyor. frontend-engineer'ın bir sonraki belge değişikliğinde "ek 3" yapılabilir; 1. turdaki öneri 4 de böyleydi.
3. İki notun sürüm etiketi farklı ("EN2 sürüm 7, adım 3i" ve "EN2 sürüm 7–8"). Tek biçime getirilebilir.
