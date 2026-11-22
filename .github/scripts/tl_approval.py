"""Kapı kaydı denetimi (ANAYASA §10, TB5.5, ADR-093): itilen her commit'in iletisinde TL onay satırı ve denetmen kaydı.

    python .github/scripts/tl_approval.py <taban> <uç>      # taban..uç aralığındaki commit'ler (birleştirmeler hariç)

1. **TL onayı:** her commit'te `TL onayı: <tarih> — "<söz>"` satırı. Muaf olan yalnızca belgedeki yazım hatası ve
   kırık bağlantı: commit yalnızca `docs/` altındaki (anayasa, ADR, plan ve kayıt dışı) Markdown dosyalarını
   değiştiriyorsa `Kapı muafı: yazım` satırı yeter.
2. **Denetmen kaydı (ADR-093):** kod alanlarından (`backend/`, `frontend/`, `infra/`, `catalog/`, `evals/`, `.github/`)
   ya da alan belgelerinden (`docs/` altında; anayasa, ADR, plan ve kayıt dışı) birini değiştiren commit ayrıca
   `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>` satırı taşır. Kayıt eklendiği commit'ten beri değişmemiş olmalı;
   `KARAR:` satırı UYGUN olmalı (ŞARTLI UYGUN ve UYGUN DEĞİL reddedilir); SHA (en az 7 hex) kaydın `PLAN SÜRÜMÜ`
   satırındaki ilk SHA olmalı, commit'in atası olmalı ve kayıttaki plan dosyası o SHA'dan bu commit'e değişmemiş
   olmalı. Muaf: `Acil:` satırlı commit (kapılar 24 saatte
   sonradan) ve `Kapı muafı: yazım`; yalnızca anayasa / ADR / `CLAUDE.md` / `.claude/` / plan / kayıt değiştiren
   commit kapsam dışıdır (§10: TL onaylı commit'le yürürlük, inceleme sonra).
   Yalnızca `RECORD_CHECK_AFTER`'ın torunları denetlenir (geçmiş yeniden yazılmaz). Sabit, bu denetimi ekleyen
   commit'in atasıdır: bir commit kendi SHA'sını içeremez, atası ise sabittir; böylece denetimi ekleyen commit de
   denetlenir. Commit iletisindeki bir işarete dayanmaz (işaret unutulabilir ya da sonraki commit'e kopyalanabilir).

Taban sıfırsa (ilk itme) yalnızca uç denetlenir. Yalnızca standart kütüphane.
"""
import re
import subprocess
import sys

APPROVAL = re.compile(r'^TL onayı: \d{4}-\d{2}-\d{2} — ".+"( .*)?$', re.M)    # sözden sonra kısa not olabilir
EXEMPT = re.compile(r"^Kapı muafı: yazım$", re.M)
URGENT = re.compile(r"^Acil: .+$", re.M)
RECORD = re.compile(r"^Denetim: (\S+) @ (\S+)$", re.M)
DECISION = re.compile(r"^KARAR: \**UYGUN(?!\**\s*DEĞİL)\b", re.M)     # ŞARTLI UYGUN ve UYGUN DEĞİL eşleşmez
PLAN_VERSION = re.compile(r"^PLAN SÜRÜMÜ:.*$", re.M)
HEX = re.compile(r"\b[0-9a-f]{7,40}\b")
PLAN_PATH = re.compile(r"docs/planlar/[\w.-]+\.md")
RECORD_PATH = re.compile(r"docs/denetim/[\w.-]+\.md")
# Yazım muafiyeti bu belgelerde geçmez: anayasa, ADR, plan ve kayıtlar her zaman TL onayı ister (§10)
NEVER_EXEMPT = ("docs/ANAYASA.md", "docs/adr/", "docs/planlar/", "docs/denetim/")
# Denetmen kaydı isteyen yollar (§10 › Kapsam); docs/ altında anayasa, ADR, plan ve kayıt hariç
CODE_AREAS = ("backend/", "frontend/", "infra/", "catalog/", "evals/", ".github/")
NOT_DOMAIN_DOCS = ("docs/ANAYASA.md", "docs/adr/", "docs/planlar/", "docs/denetim/")
# Denetimi ekleyen commit'in atası (DZ1 adım 1); yalnızca bunun torunları denetlenir
RECORD_CHECK_AFTER = "5e4adba5d54041d141bb9bbe77cbb29f4553ee0f"


def needs_record(files: list[str]) -> bool:
    """Commit kod alanına ya da alan belgesine dokunuyor mu (§10 › Kapsam)."""
    return any(f.startswith(CODE_AREAS) or (f.startswith("docs/") and not f.startswith(NOT_DOMAIN_DOCS))
               for f in files)


def _typo_only(files: list[str]) -> bool:
    return bool(files) and all(f.startswith("docs/") and f.endswith(".md") and not f.startswith(NEVER_EXEMPT)
                               for f in files)


def problem(message: str, files: list[str], commit: str | None = None) -> str | None:
    """Commit uygunsa None, değilse nedeni. `commit` verilirse denetmen kaydı da denetlenir (ADR-093)."""
    if not APPROVAL.search(message):
        if EXEMPT.search(message):
            return None if _typo_only(files) else "'Kapı muafı: yazım' yalnızca docs/ Markdown düzeltmesinde geçer"
        return 'iletide `TL onayı: <YYYY-AA-GG> — "<TL\'nin sözü>"` satırı yok'
    if commit is None or not needs_record(files) or URGENT.search(message):
        return None
    if EXEMPT.search(message) and _typo_only(files):
        return None
    return record_problem(message, commit)


def record_problem(message: str, commit: str) -> str | None:
    """`Denetim:` satırlarının her biri UYGUN bir kayda ve değişmemiş plan sürümüne bağlı mı."""
    refs = RECORD.findall(message)
    if not refs:
        return "iletide `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>` satırı yok (§10, ADR-093)"
    for path, sha in refs:
        if reason := _one_record(path, sha, commit):
            return f"{path}: {reason}"
    return None


def _one_record(path: str, sha: str, commit: str) -> str | None:
    if not RECORD_PATH.fullmatch(path):
        return "kayıt yolu docs/denetim/<kayıt>.md biçiminde değil"
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha):
        return f"plan SHA'sı '{sha}' en az 7 hex karakter olmalı"
    record = _git_ok("show", f"{commit}:{path}")
    if record is None:
        return "kayıt bu commit'te yok"
    if len(_git("log", "--format=%H", commit, "--", path).split()) != 1:
        return "kayıt eklendiği commit'ten sonra değişmiş; karar düştü (yeniden denetim yeni dosyadır)"
    if not DECISION.search(record):
        return "kayıtta `KARAR: UYGUN` yok (ŞARTLI UYGUN ve UYGUN DEĞİL kod izni değildir)"
    version = PLAN_VERSION.search(record)
    if version is None:
        return "kayıtta `PLAN SÜRÜMÜ` satırı yok"
    full = (_git_ok("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}") or "").strip()
    if not full:
        return f"plan SHA'sı {sha} depoda bir commit değil"
    first = HEX.search(version.group())               # yalnızca ilk SHA (docs/denetim/README.md biçimi)
    if first is None or not (full.startswith(first.group()) and full.startswith(sha)):
        return f"plan SHA'sı {sha} kaydın PLAN SÜRÜMÜ satırındaki ilk SHA değil"
    plan = PLAN_PATH.search(version.group())
    if plan is None:
        return "kaydın PLAN SÜRÜMÜ satırında plan yolu (docs/planlar/<ad>.md) yok"
    if not _succeeds("merge-base", "--is-ancestor", full, commit):
        return f"plan SHA'sı {sha} bu commit'in atası değil"
    if not _succeeds("diff", "--quiet", full, commit, "--", plan.group()):
        return f"{plan.group()} {sha}'dan sonra değişmiş; karar düştü (§10)"
    return None


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def _git_ok(*args: str) -> str | None:
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else None


def _succeeds(*args: str) -> bool:
    return subprocess.run(["git", *args], capture_output=True).returncode == 0


def checks_record(sha: str, start: str) -> bool:
    """Commit denetimin başladığı noktanın torunu mu (başlangıç noktası depoda yoksa hata: sessiz atlama olmasın)."""
    _git("cat-file", "-e", f"{start}^{{commit}}")
    return sha != start and _succeeds("merge-base", "--is-ancestor", start, sha)


def main(base: str, head: str, start: str = RECORD_CHECK_AFTER) -> int:
    span = head if set(base) == {"0"} else f"{base}..{head}"
    commits = _git("rev-list", "--no-merges", *(["-n", "1"] if span == head else []), span).split()
    failures = 0
    for sha in commits:
        files = _git("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", sha).split()
        commit = sha if checks_record(sha, start) else None
        if reason := problem(_git("log", "-1", "--format=%B", sha), files, commit):
            failures += 1
            print(f"{sha[:10]} {_git('log', '-1', '--format=%s', sha).strip()[:70]}\n  → {reason}")
    print(f"{len(commits)} commit denetlendi, {failures} sorunlu")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
