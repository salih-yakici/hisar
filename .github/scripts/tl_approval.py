"""Kapı kaydı denetimi (ANAYASA §10, TB5.5): itilen her commit'in iletisinde TL onay satırı var mı.

    python .github/scripts/tl_approval.py <taban> <uç>      # taban..uç aralığındaki commit'ler (birleştirmeler hariç)

Kapı kapsamı deponun tamamıdır (§10 › Kapsam); muaf olan yalnızca belgedeki yazım hatası ve kırık bağlantı: commit
yalnızca `docs/` altındaki alan dışı olmayan Markdown dosyalarını değiştiriyorsa `Kapı muafı: yazım` satırı yeter.
Taban sıfırsa (ilk itme) yalnızca uç denetlenir. Yalnızca standart kütüphane.
"""
import re
import subprocess
import sys

APPROVAL = re.compile(r'^TL onayı: \d{4}-\d{2}-\d{2} — ".+"( .*)?$', re.M)    # sözden sonra kısa not olabilir
EXEMPT = re.compile(r"^Kapı muafı: yazım$", re.M)
# Yazım muafiyeti bu belgelerde geçmez: anayasa ve planlar her zaman TL onayı ister (§10)
NEVER_EXEMPT = ("docs/ANAYASA.md", "docs/planlar/")


def problem(message: str, files: list[str]) -> str | None:
    """Commit uygunsa None, değilse nedeni."""
    if APPROVAL.search(message):
        return None
    if EXEMPT.search(message):
        typo_only = files and all(f.startswith("docs/") and f.endswith(".md") and not f.startswith(NEVER_EXEMPT)
                                  for f in files)
        return None if typo_only else "'Kapı muafı: yazım' yalnızca docs/ Markdown düzeltmesinde geçer"
    return 'iletide `TL onayı: <YYYY-AA-GG> — "<TL\'nin sözü>"` satırı yok'


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def main(base: str, head: str) -> int:
    span = head if set(base) == {"0"} else f"{base}..{head}"
    commits = _git("rev-list", "--no-merges", *(["-n", "1"] if span == head else []), span).split()
    failures = 0
    for sha in commits:
        files = _git("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", sha).split()
        if reason := problem(_git("log", "-1", "--format=%B", sha), files):
            failures += 1
            print(f"{sha[:10]} {_git('log', '-1', '--format=%s', sha).strip()[:70]}\n  → {reason}")
    print(f"{len(commits)} commit denetlendi, {failures} sorunlu")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
