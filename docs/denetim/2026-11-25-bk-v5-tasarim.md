PLAN SÜRÜMÜ: `5d64ba5367c87726a52f279053722aee0d808a0f` — `docs/planlar/BK.md` (sürüm 5)
KARAR: UYGUN
ÖZET: Sürüm 4 → 5 farkındaki üç bulgu (B1–B3) ölçüldü ve doğru. Plana gerekli yerlerde, kırmızı örnekleriyle işlenmiş. Sürüm 4'ün kalan içeriği değişmemiş; 4. tur kaydındaki ölçümler geçerli.

BULGULAR (önem sırasıyla):
Yok.

Doğrulanan noktalar:
- **B1, süreç config'inin `apps.shared.config`'i içe aktarması:**
  - `backend/tests/test_architecture.py:191–197` izinli listesi bugün `("hisar_core.config", "pydantic", "pydantic_settings")`. Kural değişmeseydi adım 3'teki `apps/{portal_api,ops_api}/config.py` kırmızı olurdu.
  - Adım 2 izinli listeye yalnızca `apps.shared.config`'i ekliyor. Kırmızı örnek başka sürecin config'ini ve `apps.shared.wiring`'i yakalıyor; dar ve doğru.
  - Kural kapsamı değişikliği olduğu için A1 §4 (c)'ye bağlı (madde 10 karşılanıyor).
- **B2, `apps/shared/` SQL taşımaz:**
  - `backend/tests/test_modules.py:40` `TABLE_PROCESSES = processes(BACKEND)` ve `:165` tablo erişimini yalnızca süreç dizinlerinde tarıyor. `apps/shared` bu denetimin dışında kalırdı.
  - Yasak kuralı ve kırmızı örneği adım 2'de; ADR-069 ek 1 madde 2'ye bağlı.
- **B3, matris satırının zamanlaması:**
  - `backend/tests/test_agent_docs.py:78` (`REQUIRED` içinde `backend/apps/*`) ve `:717–720`, `:732–747` (`matrix_problems`, `uncovered`) `backend/apps/` altındaki her dizinin sahipli olmasını istiyor.
  - `test_paths_exist` (`:206`) ise yolun izlenen dosyalarda var olmasını istiyor. Bu yüzden satır ile dizin aynı commit'te olmak zorunda.
  - TL kararı K17 ve commit iletisindeki `Anayasa metni:` satırı bu dar istisnayı kayda bağlıyor.
  - Adım 3'te `.claude/` farkı tek satır ve paragraf başlığıyla sınırlı; teslim kapısında `git diff --stat` ile bakılacak.
  - Joker yolun reddi doğru (§1.1 madde 5).

Şartların durumu (önceki kayıt `docs/denetim/2026-11-25-bk-v4-tasarim.md`, UYGUN): plan değiştiği için o karar düştü (§10). Bu kayıt sürüm 5'in yerine geçer; 4. turdaki doğrulamalar sürüm 5'te değişmeyen kısımlar için geçerli.

ÖNERİLER (karar etkilemez):
- **B2 testinin yöntemi:** `text(` / `SELECT ` dize araması ikinci bir algılayıcı. Aynı amaca `test_modules.py`'deki `tables_in(f, owners)` işlevini `apps/shared/**` üzerinde koşturup boş küme istemek de ulaşır. Bu yol tek algılayıcı kullanır; dize aramasından kaynaklanan yanlış pozitif (yorumdaki `SELECT `) ve yanlış negatif (ORM `select()`) riskini taşımaz.

Koşulan testler: koşulmadı (tasarım kapısı). Ölçümler:
- `git diff 25a04139 5d64ba53 -- docs/planlar/BK.md` okundu;
- `tests/test_architecture.py:191–197`, `tests/test_modules.py:40,140–175`, `tests/test_agent_docs.py:78,206,680–750` okundu.

Doğrulanamayan risk: yok.
