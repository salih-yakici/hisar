# BGD sürüm 6 hat sonu inceleme — 2026-12-04 / Reviewer. Kod 4d9bf503, plan e70a86f5. Ajanın raporu aynen:

Sonuç: GEÇER. KRİTİK ya da YÜKSEK bulgu yok. İki ORTA bulgu var: ikisi de küçük, test ve belge düzeyinde; teslim kapısından önce kapatılmasını öneririm.

İncelenen: HEAD 4d9bf503 (BGD sürüm 6 kodu), worktree /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd. Plan e70a86f5, kayıtlar docs/denetim/2026-12-04-bgd-inceleme-hat-3.md ve docs/denetim/2026-12-04-bgd-tasarim-6.md.

## Bulgular

[ORTA] Gerçek koşu testindeki `artifact` assert'i hiçbir şey ölçmüyor (None == None); hat-3 ORTA 2 ve teslim notu 4b kısmen karşılandı
Dosya: backend/tests/modules/harness/test_tool_results.py:484
Sorun: Teslim notu 4b gerçek koşuda "artifact'lı çıktı" istiyordu. Testteki `_agent` yalnızca `hisar_tool` kullanıyor. Ürünün artifact'ı `tool_middleware.py:237` (`run_trail.pack`) yazıyor, bu testte o katman yok. Bu yüzden `original.artifact` None. Ölçtüm: "ARTIFACT None". Mutasyonla da doğruladım: `token_budget.py:93` `model_copy`'ye `"artifact": None` eklenince gerçek koşu testi yine geçiyor, yalnızca saf fonksiyon testi (`test_clearing_is_oldest_first…`) düşüyor. Yani `restore_trail` ve `task_transcript`'in okuduğu artifact, hat-3'ün istediği gibi grafik yolunda ölçülmüyor (§9). Commit iletisindeki "artifact'ı … aynı" iddiası bu testte boş geçiyor. Kimlik (`kept[0].id == original.id`) ve "tek kez" (`len(kept) == 1`) assert'leri gerçek.
Çözüm: Gerçek koşuda c1 çıktısına artifact verilmeli. İki yol var: araç `response_format="content_and_artifact"` ile `(metin, {"adım": 1})` dönsün, ya da `_agent`'a artifact yazan bir sarmalayıcı eklensin. Ardından `original.artifact is not None` ve `kept[0].artifact == original.artifact` assert edilmeli. Kırmızı örnek: artifact'ı düşüren mutasyonda bu test de düşmeli.

[ORTA] docs/07'deki eşik cümlesi kendi içinde çelişiyor; teslim notu 3 kısmen karşılandı
Dosya: docs/07-ajan-katmani.md:175-176
Sorun: Cümle hâlâ "durum özetin etkin eşiğini **aşınca** bu koşunun son turdan önceki araç iletileri" diyor, hemen ardından parantezle "(durum özetin eşiğine **ulaşınca**, özetle aynı sınır)" ekliyor. Teslim notu 3, `<` sınırının docs/07:175'teki "aşınca" ile çelişmemesini istiyordu; eski ifade silinmemiş, yenisi yanına eklenmiş. Eklenen satır ayrıca dosyanın satır kırma düzeninin (~120 karakter) dışında. Aynı eski ifade gerçek koşu testinin açıklamasında da duruyor (test_tool_results.py, `test_clearing_runs_before_summary…`: "durum eşiği aşınca").
Çözüm: "aşınca" yerine "durum özetin etkin eşiğine ulaşınca (özetle aynı sınır)" yazılmalı, parantez kaldırılmalı, satırlar yeniden kırılmalı. Test açıklamasında da "ulaşınca" olmalı.

## Teslim notlarının ve hat-3 bulgularının durumu

- Hat-3 YÜKSEK (tür sınıflaması): sürüm 6 planı ve tasarım-6 UYGUN ile karşılandı. Commit'te `Denetim: …tasarim-6.md @ e70a86f5` satırı var; tl_approval yeşil.
- Teslim notu 1: karşılandı. `trigger=total + 1` dokunmuyor, `trigger=total` temizliyor. `Tüketici:` satırı iletide var. Assert sayısı azalmadı; `count == 0` eklendi.
- Teslim notu 2 (savunma testi): karşılandı. `test_cleared_message_without_copy_is_not_copied_and_fails_openly` testi c1'in kopyaya girmediğini, `UNKNOWN_REF` döndüğünü ve listede olmadığını assert ediyor. Mutasyon: `tool_results.py:104`'teki `not cleared(m)` kaldırılınca test düşüyor.
- Teslim notu 3: modül açıklaması (`tool_results.py:6-7`) ve docs/07:188 güncel. Eşik cümlesi kısmen karşılandı (ORTA 2).
- Teslim notu 4a: karşılandı. Çıktılar 300000 karakter, `count == 0` ve yeniden temizlemede None. Mutasyon: `token_budget.py:68` koruması kaldırılınca test düşüyor, `:91` koruması kaldırılınca da düşüyor. `<` → `<=` geri alınınca da düşüyor.
- Teslim notu 4b: kimlik ve "tek kez" karşılandı, `aget_tuple` checkpoint'inden okunuyor. Artifact karşılanmadı (ORTA 1).
- Teslim notu 4c: karşılandı. Tarayıcı iletisi temizlenince `PAGE_CLEARED` oluyor, okununca `(BROWSER_REF, False)` dönüyor. Ek mutasyon: `tool_results.py:124`'teki `not cleared(message)` kaldırılınca 2 test düşüyor.
- Teslim notu 5: Denetim satırı var. Hat-3 DÜŞÜK gerekçe satırları ("dış yüzey değişmez", "dependencies.py değişmez") bu commit iletisinde. İş sonu TL tablosu yöneticinin işi; bu commit'te doğrulanamaz.
- Kapsam: değişiklik dört dosyada (token_budget.py, tool_results.py, test_tool_results.py, docs/07) ve tamamı planın içinde. Kapsam dışı değişiklik yok, sahip dışı dosya yok, yeni bağımlılık yok. İçerik loglanmıyor (§7.7).

## Denetmene
Mimari şüphe yok. Teslim notu 4b'nin artifact kısmının boş geçtiğini teslim kapısında dikkate alın.

Sapmalar: yok.

Koşulan testler:
- `uv run --frozen ruff check .` → 0
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0
- `uv run --frozen pytest -q tests/modules/harness tests/test_eval_compaction.py tests/test_architecture.py tests/test_modules.py tests/test_type_checking.py tests/agent_service tests/test_agent_docs.py tests/test_code_standard.py` → 0, 831 passed, 10 skipped (pyright dahil)
- `uv run --frozen pytest -q tests/modules/harness/test_tool_results.py` → 0, 26 passed
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0, "31 commit denetlendi, 0 sorunlu"
- Mutasyonlar, worktree'ye dokunmadan scratchpad kopyasında koşuldu (/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/mut/backend). Altı mutasyonun beşi bir testi düşürdü:
  - `:68` koruması kaldırıldı → 1 failed
  - `:91` koruması kaldırıldı → 1 failed
  - `<` yerine `<=` → 1 failed
  - store korumasında `not cleared(m)` kaldırıldı → 1 failed
  - read `:124` koruması kaldırıldı → 2 failed
  - clearing artifact'ı düşürüyor → yalnızca saf fonksiyon testi düştü, gerçek koşu testi geçti
- Koşulmadı: tam takım (teslim kapısından önce), ön yüz kapıları (ön yüz değişmedi), E2E (TL istemedi).

Doğrulanamayan risk: Gerçek kullanıcı iletisi içermeyen thread girdisi bütün dış giriş noktalarında taranmadı; tasarım-6'daki not aynen duruyor. Savunma o yolu zaten açık hataya çeviriyor. Kabul ölçütü sunucu ölçümüne bağlı (adım 11).


## Yönetici kararı (ADR-102 A)
İki ORTA bu hatta düzeltildi: gerçek koşu testinde artifact taşıyan araç (content_and_artifact) ve artifact assert'i (artifact düşüren mutasyonda test düştü); docs/07 ve test açıklamasında eşik "ulaşınca". Davranış değişmez.
