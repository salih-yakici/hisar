PLAN SÜRÜMÜ: `a068ebe44d5a328d024daea06a5105018c5c5465` — `docs/planlar/CIH.md` (sürüm 4)
KARAR: ŞARTLI UYGUN
ÖZET: Belge testi listesi bu sürümde tam; bu kez git tarayan testleri de taradım. Yeni testler doğru yerde. Ama A1'in harfiyen metni, adım 4'ün "değişmeden yeşil" dediği eşitlik testini kırar. Kalem parantezindeki ters tırnaklı `.claude` test listesine öğe olarak girer. Adım 4 bu yüzden plan metniyle uygulanamaz.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 › Anayasa değişikliği incelemesi md. 2 (ADR metni ile test çelişkisi); ADR-102 md. 2 (C): TL onaylı anayasa metni] CIH.md › "ADR-103 ek 1 (A1 metni, harfiyen)", madde 3 satırı. Sorun: `` `backend/tests/test_english_code.py` (`.claude` altındaki dosya adlarını denetler; ek 1) `` satırı eşitlik testini kırar. `backend/tests/test_ci_parts.py::_adr103_lists` (wt-cih HEAD, satır 57–63) madde gövdesindeki bütün ters tırnaklı öğeleri `re.findall(r"`([^`]+)`", body)` ile topluyor. Kanıt: A1 metnini bu ayrıştırıcıdan geçirdim; "Belge testleri" listesi `[..., 'backend/tests/test_english_code.py', '.claude']` çıkıyor. `DOCS_TESTS` ile eşitlik bozulur ve `test_docs_lists_equal_adr103` kırmızı olur. Plan ise adım 4'te bu testin "değişmeden yeni listeyle yeşil" kalacağını yazıyor. A1 metni harfiyen işlenecek, testi değiştirmek de planda yok; yani adım 4 yazıldığı gibi tamamlanamaz. Düzeltme (sürüm 5, tek satır): madde 3 satırında `.claude` ters tırnaksız yazılsın ("(.claude altındaki dosya adlarını denetler; ek 1)"). Ek 1 paragrafı madde (`- Belge…`) olmadığı için ayrıştırıcıya girmez; o paragraf olduğu gibi kalabilir.

Ölçülenler (bulgu değil):
- Belge okuyan testler, HEAD a068ebe4 (wt-cih) üzerinde. Arama yöntemi: `git ls-files`, `"git"` alt süreci, `rglob` ve `glob` kökleri, `ROOT`/`REPO` ile dosya okuma, ön yüz `readFileSync` ve `.claude`/`CLAUDE.md` başvuruları.
  - `docs`, `.claude`, `CLAUDE.md` ve `README.md` yollarına dokunan testler yalnızca şunlar: `test_agent_docs.py` (`ls-files -z`, `.claude` glob, ANAYASA), `test_english_code.py:44` (`_tracked(..., ".claude", ...)`), `test_modules.py:19`, `test_update_plan.py:343`, `test_tl_approval_check.py` ve `test_ci_parts.py:59`.
  - `git` kullanan öteki testler yalnızca geçici depo kuruyor.
  - `test_ruff_baseline.py` (`SCAN_ROOTS = backend, evals, infra`, `nested_ruff_configs(BACKEND)`) ve `test_type_checking.py:138` (`BACKEND`) `docs` ya da `.claude` altını taramıyor.
  - `docs` ve `.claude` altında izlenen `.py` ya da `.toml` dosyası yok (`.claude/launch.json`, `docs/demo/*.txt`, `docs/vendor/*.txt`).
  - Ön yüzde yalnızca docs/03 okunuyor; o dosya belge sayılmıyor, liste dışında.
  - Sonuç: sürüm 4'teki altı test tam liste. 1. turda `test_english_code.py`'yi yalnızca satır 26–38'e bakarak "belge okumuyor" saydım, satır 44'ü kaçırdım; o ölçümüm yanlıştı. Hat sonu incelemesi doğru.
- matrix = PARTS testi: `ci.yml:68` `part: [1, 2, 3]` (tamsayı), `sorted(ci_parts.PARTS)` → `[1, 2, 3]`. Karşılaştırma tutarlı ve test YAML'ı `test_pip_audit_ignore.py:40` desenini izliyor.
- `scope` hata yolu testi: `changed_files` sonucu `None` → `docs_only=false` (`ci_parts.py:101–104`). Sığ ve tam klonda aynı sonucu verir.
- Yeni testlerin yeri `backend/tests/test_ci_parts.py`: kök test dizini, 3. parça; ayrıca belge testi listesinde olduğu için `docs` işinde de koşar. Sahiplik devops, "testi değişikliği yapan yazar" kuralıyla. Uygun.
- Ek 1 metni: kalemi, gerekçesi ve kaynağı (hat sonu incelemesi, TL sözü) var. ADR-069 ek 1 ve ADR-089 Ek 2 deseniyle uyumlu; madde 3'ün yerinde güncellenmesinin nedeni de yazılı. Bulgu 1 dışında çelişki yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-12-04-cih-tasarim-3.md`, UYGUN): şart yoktu. Sürüm 1–3 şartları ve "CI sonucu" işi değişmedi.
TESLİM NOTLARI: — (karar UYGUN değil)
ÖNERİLER (karar etkilemez):
- Bu tur ADR-102 madde 5 sayımına girer. Düzeltme tek karakter düzeyinde (iki ters tırnak); TL için "devam" en ucuz yol.
