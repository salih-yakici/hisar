PLAN SÜRÜMÜ: `deb3540622d74c64b513b57e8036f69d884d85d4` — `docs/planlar/CIH.md` (sürüm 5)
KARAR: UYGUN
ÖZET: Kapsam plan sürüm 5 ile aynı: A0, adım 1–2, A1 ve adım 4 yapıldı. Adım 3 (ölçüm) push'a bağlı. A0 ve A1 metinleri plandakiyle harfiyen aynı; tek fark aşağıdaki öneride. Trailer'lar tam, `tl_approval.py` 0 sorunlu. Hat sonu incelemesinin üç bulgusu da kodda karşılanmış. Sürüm 4–5 kodunu ben inceledim, sorun yok.

BULGULAR (önem sırasıyla):
Yok.

Ölçümler (kendim koştum, worktree HEAD 6ce112f0):
- `git diff deb35406 -- docs/planlar/CIH.md`: boş. Tasarım kaydı `2026-12-04-cih-tasarim-5.md`: `KARAR: UYGUN`, `TESLİM NOTLARI: yok`.
- `python3 .github/scripts/tl_approval.py origin/main HEAD`: "15 commit denetlendi, 0 sorunlu", çıkış 0.
- Denetim satırları: A0, adım 1 ve adım 2 `cih-tasarim-3.md @ 09dd385a`'ya bağlı; A1 ve adım 4 `cih-tasarim-5.md @ deb35406`'ya bağlı. Her biri o anki UYGUN plan sürümüne denk geliyor.
- Hedefli testler: `uv run --frozen pytest -q tests/test_ci_parts.py tests/test_english_code.py tests/test_agent_docs.py tests/test_pip_audit_ignore.py tests/test_tl_approval_check.py tests/test_modules.py` → 65 passed, çıkış 0.
- Ruff: `ruff check . ../.github/scripts/ci_parts.py` → çıkış 0.
- Tam koşu yöneticinin kanıtı (pytest 4163 passed, çıkış 0); tekrar koşmadım.
- `ci_parts.py docs-tests` çıktısında `tests/test_english_code.py` var.
- `ci_parts.py scope origin/main HEAD` → `docs_only=false`. Bu doğru, çünkü dal ci.yml, ci_parts.py ve test değiştiriyor; bu PR tam koşu olacak.

Kapsam ve metin:
- `git diff --stat origin/main..HEAD` dokuz yola dokunuyor; hepsi planda: ci_parts.py, ci.yml, test_ci_parts.py, docs/08, ANAYASA §9, ADR-103, devops.md:181, plan ve kayıtlar. Fazlası ya da eksiği yok.
- §9 cümlesi, devops.md iş listesi, ADR-103 Bağlam'dan Geri dönüş'e kadar, A1'deki madde 3 satırı ve Ek 1 paragrafı plan metniyle aynı.
- docs/08'de `test_english_code` geçmiyor; etki haritasının istediği bu.
- `DOCS_TESTS` ADR-103 madde 3 sırasıyla aynı; eşitlik testi yeşil.

Hat sonu bulgularının durumu (`2026-12-04-cih-inceleme-hat.md`):
- ORTA 1 (`test_english_code.py` belge testlerinde yok): karşılandı. TL kararı var; A1'de ADR-103 madde 3 ve Ek 1 güncellendi (36e978df), `DOCS_TESTS` adım 4'te (6ce112f0).
- ORTA 2 (matrix `part:` ile `PARTS` eşitliği denetlenmiyor): karşılandı. `test_ci_backend_matrix_matches_parts` ci.yml'i `yaml.safe_load` ile okuyor.
- DÜŞÜK (`scope` hata yolunun testi yok): karşılandı. `test_scope_git_error_is_full_run` depoda olmayan SHA ile `docs_only=false` alıyor.
- Sürüm 4–5 kod incelemesi (reviewer'dan geçmemişti): değişiklik bir satır `DOCS_TESTS` ve iki test. Testler davranışı ölçüyor, mock yok, `.env`'e bağımlılık yok, yeni bağımlılık yok (`yaml` zaten kullanılıyor). §4.2 ihlali yok.
- Sahiplik: `backend/tests/test_ci_parts.py`'yi devops yazdı. Bu, team-workflow › "Testi kim yazar" kuralına uygun (değişikliği yapan sahip yazar).

Kabul ölçütü PR'da nasıl ölçülür (plan adım 3, TL push onayıyla):
1. Bu PR kod PR'ı (`docs_only=false`). Aynı repodan açılan `pull_request` olayı PR'daki ci.yml'i koşar, yani ölçüm birleşmeden önce yapılabilir.
   - Ölçülecek: `gh run view <id> --json jobs`; duvar süresi (ilk işin başından "CI sonucu"nun bitişine) ≤ 4 dk.
   - Ölçüt "ardışık üç koşu" diyor; adım 3 metni ise "bir kod PR'ı" diyor. Tek koşu yetmez, üç koşu ölçülmeli (ör. yeniden koşturma ya da sonraki commit'ler).
   - Aynı koşularda `backend-check` › "Parçalar eksiksiz ve ayrık" yeşil olmalı ve toplanan sayı aynı commit'in tam listesine eşit olmalı. Ayrıca "CI sonucu" yeşil olmalı.
2. Ayrı bir belge PR'ı (yalnızca `docs/**` ya da `.claude/**`): `docs_only=true` olmalı. Ağır işler "skipped" ama Success görünmeli; `approval`, `security` ve `docs` koşmalı; duvar süresi ≤ 1 dk olmalı.
3. Birleşmeden sonra `main` push koşusu: `scope` `false` vermeli ve tam takım koşmalı.
4. actionlint ve shellcheck yerelde yok. ci.yml'in sözdizimi ve ifade doğrulaması yalnızca bu ilk koşuda yapılabiliyor. Kırmızı çıkarsa düzeltme yeni bir adım olur; türünü yönetici ADR-102 madde 2'ye göre belirler.

TESLİM NOTLARI: yok

ÖNERİLER (karar etkilemez):
- ADR-103 başlığındaki `**Durum:** kabul (TL …; sürüm 3 …). Plan … @ 09dd385a; tasarım ve anayasa incelemesi …` satırı plandaki A0 alıntısında yok; alıntı Bağlam'dan başlıyor. Satır yalnızca ADR şablonunun durum başlığı, içeriği doğru ve davranışsız. Yine de iş sonundaki TL tablosunda "plan metni farkı" olarak anılması iyi olur.
- Adım 3 ölçümüne süre değerlerini kaydederken parça başına süreleri de alın: backend 1/2/3 ve frontend-test 1/2. Ölçüt karşılanmazsa `PARTS` yeniden dengelenmesi bu verilerle yapılır.

Dosyalar (worktree /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-cih):
.github/scripts/ci_parts.py, .github/workflows/ci.yml, backend/tests/test_ci_parts.py, docs/adr/README.md (ADR-103), docs/ANAYASA.md (§9), docs/08-dagitim.md, .claude/agents/devops.md
