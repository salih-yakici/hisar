Sonuç: GEÇER. KRİTİK ya da YÜKSEK bulgu yok. İki ORTA ve bir DÜŞÜK bulgu var. Birinci ORTA bulgu planın ve ADR-103'ün olgu hatasından geliyor, kararı TL verir.

[ORTA] Belge PR'ında `.claude` dosya adlarını denetleyen test koşmuyor; plan bu testi yanlışlıkla belge okumuyor sayıyor
Dosya: `backend/tests/test_english_code.py:43-46` (`test_file_names_are_english`), `docs/planlar/CIH.md:85-86`, `.github/scripts/ci_parts.py:29-35` (`DOCS_TESTS`)
Sorun: Testin `_tracked(...)` listesinde `".claude"` var. `.claude` altında `FORMER_NAMES` kalıbına uyan bir ad kırmızı olur (ör. `.claude/skills/rapor/...`, `ozet`, `ortak`). Plan ise "`test_english_code.py` belge okumuyor (yalnızca Python dosyaları), listede değil" diyor (§10 etki haritası). Bu yanlış: bu test `.claude/**` yollarını okuyor. Sonuç olarak böyle bir adı ekleyen, yalnızca belge değişen PR yeşil birleşir; kırmızı ancak `main` push'unda görülür. Bu ADR-103 madde 3'ün kapatmak istediği sessiz test düşmesi. Kod planla ve ADR ile birebir aynı, yani kusur uygulamada değil, plan ve ADR metninde. Başka belge okuyan test aradım: docs/03 ve `docs/demo` okuyanlar zaten belge sayılmayan listesinde, başka eksik bulmadım.
Çözüm: ADR-103 madde 3'teki belge testleri listesine ve `DOCS_TESTS`'e `backend/tests/test_english_code.py` eklenmeli. Liste anayasada sabitlendiği için bu (C) türü bir değişiklik: TL kararı ve anayasa değişikliği gerekiyor. Ya bu push'tan önce yapılır ya da ADR'nin geri dönüş koşuluna bilerek bırakılır. Testi daraltmak (`.claude`'u listeden çıkarmak) test zayıflatma olur, seçenek değildir.

[ORTA] Matrix `part: [1, 2, 3]` ile `PARTS` anahtarlarının eşitliğini hiçbir şey denetlemiyor
Dosya: `.github/workflows/ci.yml:68-69` (ve iş adındaki "/3"), `.github/scripts/ci_parts.py:21-25`
Sorun: `check` yalnızca `PARTS`'ın tam listeyi eksiksiz ve ayrık bölüp bölmediğine bakıyor; iş akışının bütün parçaları gerçekten koşup koşmadığına bakmıyor. Plan "`PARTS` yeniden dengelenir (uygulama kararı)" diyor. Bu yeniden dengelemede `PARTS`'a 4. parça eklenir ama matrix güncellenmezse 4. parçanın testleri hiç koşmaz. Son parça o yolları `--ignore=` ile çıkardığı için `backend-check` yine yeşil kalır. Bu §9 tam takım kuralının ve ADR-103 madde 1'in sessizce delinmesi demek. Bugün risk yok (anahtarlar 1, 2, 3), açık gelecekteki bir değişiklikte.
Çözüm: `test_ci_parts.py`'ye `ci.yml`'deki `part:` listesinin `sorted(ci_parts.PARTS)`'a eşit olduğunu okuyan bir test eklenmeli. Bu, `test_pip_audit_ignore.py` deseniyle ya da düzenli ifadeyle yapılabilir; aynı kontrol `check`'e de konabilir. Plan dışı bir test eklemesi olduğu için (B) türü: TL'ye tek soru.

[DÜŞÜK] `scope` için "git hatası ya da boş fark → `false`" kuralının testi yok
Dosya: `backend/tests/test_ci_parts.py`, `.github/scripts/ci_parts.py:95-104`
Sorun: ADR-103 madde 3'teki "hata ya da boş fark tam koşudur" kuralı yalnızca `is_docs_only([])` ile dolaylı olarak test ediliyor. `changed_files` git hatasında `None` döndürüyor, `scope` bunu `false`'a çeviriyor; bu yolun testi yok. Plan bunu istemiyordu. Elle doğruladım: geçersiz taban `docs_only=false` veriyor, `HEAD...HEAD` `false` veriyor, yalnızca kayıt değiştiren commit aralığı `true` veriyor.
Çözüm: Geçici bir depo kurup var olmayan bir SHA ile `scope` çağıran tek bir test eklenebilir. İsteğe bağlı.

Odak maddeleri (elle doğrulandı, sorun yok)
- **(1) Sessiz test düşmesi:** Parça 3 komutu `tests --ignore=` ile parça 1 ve 2'nin altı yolunu dışarıda bırakıyor. `testpaths = ["tests"]` ve `-m 'not live'` tam listede ve parçalarda aynı uygulanıyor. `partition_problems` şu üç durumu kimlik adıyla yakalıyor: eksik, fazla, iki parçada birden olan test. Toplama hatası ya da 5 (hiç test yok) çıkışı `SystemExit` ile kırmızı. Bir parça hiç test toplamazsa pytest 5 döndürür, o da kırmızı.
- **(2) Kapsam:** Fark `BASE...HEAD`; `fetch-depth: 0` var. PR'da `pull_request.base.sha` ve `head.sha` kullanılıyor. Push'ta değer sabit `false`; tetikleyici zaten yalnızca `main` push'u.
- **(3) İş koşulları:**
  - Ağır işler `!= 'true'` ile koşuyor, yani çıktı yoksa da koşar; `docs` işi `== 'true'` ile ters koşulda.
  - `scope` kırılırsa bağlı işler atlanır; `result` `scope=failure` görür ve kırmızı olur.
  - `approval` ve `security` koşulsuz.
  - `result` işinin `needs` listesi 10 işin hepsini içeriyor. Matrix sonucu toplu geliyor; `case " $RESULTS "` deseni `failure` ve `cancelled` durumunda 1 döndürüyor.
- **(4) Kabuk:** Varsayılan kabuk `bash -eo pipefail`. Bu kabukta `ARGS=$(...)` ataması başarısız olursa adım durur; bilinmeyen parça için betik traceback verip 1 ile çıkıyor. `ARGS` hiçbir parçada boş olamaz; olsaydı tam koşu yapılırdı.
- **(5) Ön yüz:** Eski işteki yedi adımın hepsi duruyor: `npm ci`, gen:types ve diff, `tsc -b`, lint ve `prettier src e2e` `frontend` işinde; `vitest run` `frontend-test` işinde `--shard`'lı. Backend'de ruff `backend-check`'e taşınmış, pyright `npm ci` her parçada var. `test_type_checking.py` parça 3'te koşuyor. Backend işinde `fetch-depth: 0` korunmuş.
- **(6) Test kalitesi:** Testler saf fonksiyonları sahte kimliklerle ölçüyor. Eşitlik testi ADR metnini okuyor. Mock yok, `.env`'e bağımlılık yok.

Denetmene
- Planın "belgeyi okuyan testler" listesi (`docs/planlar/CIH.md:82-86`) eksik. Tasarım kaydı bu listeyi "denetmen doğruladı" diye geçiriyor. Yukarıdaki birinci ORTA bulgu, teslim kapısında ADR-103 madde 3 açısından değerlendirilmeli.

Koşulan testler
- `uv run --frozen pytest -q tests/test_ci_parts.py`: çıkış 0, 7 passed.
- `pytest -q tests/test_agent_docs.py tests/test_pip_audit_ignore.py`: 23 passed (`gate_steps` dahil).
- `python3 ../.github/scripts/ci_parts.py check`: çıkış 0, "4172 test, 3 parça: sorun yok" (35 sn).
- `ci_parts.py args 3`, `docs-tests`, `scope`: geçersiz taban, boş fark, belge aralığı ve kod aralığı denendi, sonuçlar doğru. `args 9` çıkış 1.
- `ruff check` (iki dosya): çıkış 0.
- actionlint ve shellcheck yerelde yok; YAML ifadelerini elle okudum. Tam takım ve E2E koşulmadı.

Doğrulanamayan risk
- `_collect`, `"::"` içeren her satırı kimlik sayıyor. Toplama sırasında uyarı özeti kimlik biçiminde bir satır basarsa yanlış bir "fazla" ya da "eksik" çıkabilir. Bugün çıktıda böyle satır yok.
- Fork PR'ında `head.sha`'nın yerelde bulunması `actions/checkout`'un birleştirme ref'ine bağlı. Bulunamazsa sonuç güvenli tarafta kalır: `false`, yani tam koşu.
- Gerçek Actions koşusu ve süre ölçümü plan adım 3'te, push'tan sonra.

Dosyalar (worktree `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-cih`)
- `.github/scripts/ci_parts.py`
- `.github/workflows/ci.yml`
- `backend/tests/test_ci_parts.py`
- `backend/tests/test_english_code.py`
- `docs/planlar/CIH.md`
- `docs/adr/README.md` (ADR-103)
