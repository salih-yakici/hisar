PLAN SÜRÜMÜ: `5d64ba5367c87726a52f279053722aee0d808a0f` — `docs/planlar/BK-anayasa-A1.md` (taslak sürüm 1)
KARAR: UYGUN
ÖZET: Taslak kapı daraltmıyor ve yoruma açık muafiyet eklemiyor. ADR-098 ek 4 (b) kalemi dört koşulla sınırlı; kuralı değiştirme yetkisi vermiyor, yalnızca zaten onaylı bir kural değişikliğinin taban sonucunu sahiplik açısından düzenliyor. Metin anayasa, ADR'ler, team-workflow ve `test_agent_docs` ile tutarlı. Karar bu taslak metnine verilir. A1 commit'i metni atıf güncellemeleri dışında değiştirirse karar düşer.

BULGULAR (önem sırasıyla):
Yok.

İnceleme maddeleri:
1. **Kapı daraltma, muafiyet, yoruma açık ifade:**
   - **ADR-098 ek 4 (b):**
     - Koşul (i): kural düzeltmesinin ayrı bir ADR ekiyle ve TL onayıyla kabul edilmiş olması. Kalem yeni bir kural gevşetme yolu açmıyor, çünkü kural kapsamı değişikliği zaten anayasa değişikliği (§4.2 › Kod standardı).
     - Koşul (ii): kodu değişen satır kaleme giremez.
     - Koşul (iii): kırmızı örnek aynı commit'te gerçek ihlali yakalamaya devam eder.
     - Koşul (iv): silinen öğe iletide adıyla yazılır ve teslim kapısında tek tek denetlenir.
     - Geri dönüş koşulu da yazılı.
   - **ADR-098 ek 4 (a):** strict listesinden çıkarmayı (gevşetmeyi) açıkça kapsam dışı bırakıyor.
   - **ADR-094 ek 9 madde 2:** bastırma dosyasına sonradan girdi eklemeyi yasaklıyor. Mekanik koruma olmadığını açıkça yazıyor ve diff denetimini reviewer ile denetmene veriyor.
   - **§13 › Ekran eki:** yerel test operatörüyle doğrulamayı kural yapıyor. Vazgeçme yolunu TL'nin yazılı kararına ve kayda bağlıyor (EN2 emsali). Yeni bir yetki doğmuyor; mevcut uygulama yazılı hâle geliyor.
2. **Çelişki:**
   - §4 (a)(b)(c) ADR-069 ek 1 ile aynı kuralları yazıyor. `apps/shared/<alt>` mevcut `APPS_LAYERS` tablosuna bağlanıyor; tabloda `wiring/` "hepsi" satırı zaten var (`docs/ANAYASA.md:229–235`).
   - Ölü `ops_main` / `ops_dependencies` adlarının kalkması BK adım 2 ile eşleşiyor.
   - §15 (a), (c), (d) ADR-094 ek 9 ile tutarlı. §15.9 kapanış metninin A1'de değil, BK adım 5'ten sonra ayrı TL commit'iyle yürürlüğe girmesi doğru: "taban boş" cümlesi o ana kadar yanlış olurdu.
   - team-workflow kapalı listesi ADR-098 ek 4 ile aynı. `frontend/eslint-suppressions.json` yolunun `.claude/` altında adıyla anılmaması `test_paths_exist` gereği; ADR'de ve anayasada yol açık.
   - `backend/tests/contracts/{conftest,world,deletion_support}.py` satırı `test_agent_docs` `owner_of` (`:699–702`) gereği `backend/tests/contracts/*` desenini geçiyor: eşit bölüm sayısında daha az joker kazanır. İki sahip hatası doğmuyor; taslağın iddiası doğru.
   - `CLAUDE.md` ile çelişki yok.
3. **§8 tablosu:** yeni teknoloji yok. Kullanılan kurallar eslint 10 ve kurulu typescript-eslint'te (`frontend/package.json`; §8 satırı `docs/ANAYASA.md:571` "eslint").
4. **Yetenek iddiaları:** ESLint toplu bastırma davranışı 1. turda kurulu paketin kaynağından doğrulanmıştı:
   - `node_modules/eslint/lib/cli.js:497–507`: artık oluşmayan bastırmada çıkış 2;
   - `lib/services/suppressions-service.js:172–182`: bildirim sayısı aşılırsa bütün iletiler raporlanır.
   `!` sayısı (17 bildirim, 15 satır, 10 dosya) benim ölçümümle aynı.
5. **ADR kalemleri:** üç ekte de karar, gerekçe, reddedilenler ve geri dönüş koşulu var. Ek numaraları doğru: ADR-069'da ek yok; ADR-094'ün son eki ek 8; ADR-098'in son eki ek 3 ve ADR-098 dosyanın son ADR'si. Çapalar mevcut: ADR-069 "**Kalan.**" (`docs/adr/README.md` ADR-069 bölümü, satır 31 göreli) ve "**Önceki ADR'lere ek.**".
6. **§17:** BS / ops-api ortak kodu §17'de açık konu olarak yer almıyor; taşınacak madde yok.

ÖNERİLER (karar etkilemez):
- **Atıf güncellemesi:** atıf notu ADR başlıklarını ve § 7'yi sayıyor. § 3'teki docs/18 notunda da `Denetim: docs/denetim/2026-11-25-bk-v4-tasarim.md @ 25a04139` geçiyor. A1 commit'inin `Denetim:` satırı bu 5. tur kaydına ve `5d64ba53`'e bağlanmalı. Sürüm 4 kaydına bağlanırsa `tl_approval.py` reddeder, çünkü plan o SHA'dan beri değişti.
- **Bastırma dosyası için mekanik koruma:** ADR-094 ek 9 madde 2'deki "yalnızca küçülür" kuralı bugün yalnızca inceleme maddesi. İleride bir CI adımı (devops) taban dalına göre dosya sayılarının artmadığını ölçebilir. Ayrı iş.

Koşulan testler: koşulmadı (anayasa taslağı incelemesi). Ölçümler:
- `git show 5d64ba53:docs/planlar/BK-anayasa-A1.md` tamamı okundu;
- `docs/ANAYASA.md:176–240,313,571,937–943` okundu;
- `docs/adr/README.md` ADR-069 / 094 / 098 başlıkları ve ek numaraları sayıldı;
- `backend/tests/test_agent_docs.py:680–750` okundu;
- `.github/scripts/tl_approval.py` içinde `Bağlı dosya` ayrıştırması aranıp bulunmadı.

Ana ağaçta değişiklik yok.

Doğrulanamayan risk: Keycloak `partialImport`'un `otp` kimlik bilgisini kabul edip etmediği. BK adım 21'in ilk işi bunu denemek; kabul etmezse adım durur.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/BK.md
- /Users/salihyakici/Documents/hisar/docs/planlar/BK-anayasa-A1.md
- /Users/salihyakici/Documents/hisar/docs/ANAYASA.md
- /Users/salihyakici/Documents/hisar/docs/adr/README.md
- /Users/salihyakici/Documents/hisar/backend/tests/test_agent_docs.py
- /Users/salihyakici/Documents/hisar/backend/tests/test_architecture.py
- /Users/salihyakici/Documents/hisar/backend/tests/test_modules.py
