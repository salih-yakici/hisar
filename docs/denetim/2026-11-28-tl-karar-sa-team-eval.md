# TL kararı — SA: team_eval.py konumu (kural çakışması)

Tarih: 2026-11-28

Bağlam: SA tam koşusu (04666339 + test commit'i): 3992 geçti, 1 kaldı — `tests/test_logging.py::test_no_print_outside_cli`
`evals/patterns/team_eval.py:261` (set denetimi `main()`'i). `tests/test_evals_import.py` `evals/` alt dizinlerindeki her
betikte `main` ister; `test_logging` `print`'i yalnızca `evals/**/run_*.py`'de serbest bırakır.

TL'ye soru: "SA tam koşusu: 3992 test geçti, 1 kaldı. tests/test_logging.py 'print yalnızca CLI dosyalarında' kuralı
evals/patterns/team_eval.py'deki set denetimi main()'ine takıldı. İki kural çakışıyor: evals/patterns altındaki her
dosya main ister, print ise yalnızca run_*.py adlı betiklerde serbest. Nasıl kapatalım? (İkisi de plan sürüm 6 +
denetmen kısa turu.)" (seçenekler: "team_eval.py kök dizine (Önerilen)", "run_team.py adıyla tut").

TL'nin sözü (aynen): "team_eval.py kök dizine (Önerilen)".

Karar: `evals/patterns/team_eval.py` → `evals/team_eval.py` (kütüphane, `team_bench.py` emsali); set denetimi `main()`'i
kalkar (plan dışı eklenmişti), `check_set` fonksiyonu kalabilir.
