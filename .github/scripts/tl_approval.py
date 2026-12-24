"""Kapı kaydı denetimi (ANAYASA §10, TB5.5, ADR-093, ADR-105 madde 7): commit iletisinde TL onay satırı ve denetmen
kaydı.

    python .github/scripts/tl_approval.py <taban> <uç>              # taban..uç aralığı (birleştirmeler hariç)
    python .github/scripts/tl_approval.py --pending <ileti> [--include] [yol…]  # atılacak commit (hook, ADR-105 m. 8)

1. **TL onayı:** her commit'te `TL onayı: <tarih> — "<söz>"` satırı. Muaf olan yalnızca belgedeki yazım hatası ve
   kırık bağlantı: commit yalnızca `docs/` altındaki (anayasa, ADR, plan ve kayıt dışı) Markdown dosyalarını
   değiştiriyorsa `Kapı muafı: yazım` satırı yeter.
2. **Denetmen kaydı (ADR-093, ADR-105 madde 7):** kod alanlarından (`backend/`, `frontend/`, `infra/`, `catalog/`,
   `evals/`, `.github/`) ya da alan belgelerinden (`docs/` altında; anayasa, ADR, plan ve kayıt dışı) birini
   değiştiren commit ayrıca `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>` satırı taşır.
   - Kayda yalnızca sona eklenir: eklendiği commit'ten atıf yapan commit'e kadar her sürüm bir öncekini önek olarak
     içerir; önceki bölüm değiştiyse karar düşer.
   - Bölümlü kayıtta (`## <n>. <başlık> — <tarih>`) karar son `Tasarım kapısı` bölümünden okunur; o bölümün ilk iki
     (boş olmayan) satırı `PLAN SÜRÜMÜ` ile `KARAR: UYGUN`'dur. Teslim ya da TL kararı bölümündeki `KARAR:` sayılmaz;
     kararı düşürme aynı `PLAN SÜRÜMÜ` ile yeni bir `Tasarım kapısı` bölümüdür.
   - Bölümsüz kayıt tek tasarım bölümüdür ve yalnızca ADR-105 yürürlüğünden önce eklenmişse geçer; bölümsüz kayıt
     eklendikten sonra değişmez (sona yalnızca `## <n>.` başlıklı bölüm eklenebilir). Yürürlük ölçütü:
     kaydı ekleyen commit'te `docs/adr/README.md` `## ADR-105 ` başlığını içeriyor mu (SHA sabitlenmez).
   - `KARAR:` UYGUN olmalı (ŞARTLI UYGUN ve UYGUN DEĞİL reddedilir); SHA (en az 7 hex) `PLAN SÜRÜMÜ` satırındaki ilk
     SHA olmalı, commit'in atası olmalı ve satırdaki plan dosyası o SHA'dan bu commit'e değişmemiş olmalı.
   Muaf: `Acil:` satırlı commit (kapılar 24 saatte sonradan) ve `Kapı muafı: yazım`; yalnızca anayasa / ADR /
   `CLAUDE.md` / `.claude/` / plan / kayıt değiştiren commit kapsam dışıdır (§10: TL onaylı commit'le yürürlük,
   inceleme sonra).
   Yalnızca `RECORD_CHECK_AFTER`'ın torunları denetlenir (geçmiş yeniden yazılmaz). Sabit, bu denetimi ekleyen
   commit'in atasıdır: bir commit kendi SHA'sını içeremez, atası ise sabittir; böylece denetimi ekleyen commit de
   denetlenir. Commit iletisindeki bir işarete dayanmaz (işaret unutulabilir ya da sonraki commit'e kopyalanabilir).
3. **`--pending`:** ileti `git commit -F` dosyasından; commit'in atası HEAD'dir. Yol verilmezse dosya listesi
   `git diff --cached --name-only` (index). Yol verilirse (`git commit -- <yollar>`, çalışma ağacı) şunların
   birleşimi: `git diff --name-only HEAD -- <yollar>`, `git ls-files --others --exclude-standard -- <yollar>` ve
   `--include` (`git commit -i`) ile `git diff --cached --name-only` (yolların dışındakiler index'ten okunur).

Denetim yolları (kayıt, plan) depo köküne göredir, `--pending` yolları cwd'ye göre. Git çağrıları (`GIT` öneki)
pathspec ortamından ve `diff.relative` ayarından bağımsızdır: `--no-literal-pathspecs` (git(1)'de belgelenmez;
`GIT_LITERAL_PATHSPECS=0` eşdeğeri, `:(top)` büyüsü korunur) ve `-c diff.relative=false` (fark çıktısı kök göreli,
cwd'yle süzülmez). Taban sıfırsa (ilk itme) yalnızca uç denetlenir. Yalnızca standart kütüphane.
"""
import re
import subprocess
import sys
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

APPROVAL = re.compile(r'^TL onayı: \d{4}-\d{2}-\d{2} — ".+"( .*)?$', re.M)    # sözden sonra kısa not olabilir
EXEMPT = re.compile(r"^Kapı muafı: yazım$", re.M)
URGENT = re.compile(r"^Acil: .+$", re.M)
RECORD = re.compile(r"^Denetim: (\S+) @ (\S+)$", re.M)
DECISION = re.compile(r"^KARAR: \**UYGUN(?!\**\s*DEĞİL)\b", re.M)     # ŞARTLI UYGUN ve UYGUN DEĞİL eşleşmez
PLAN_VERSION = re.compile(r"^PLAN SÜRÜMÜ:.*$", re.M)
SECTION = re.compile(r"^## \d+\. .*$", re.M)                         # kayıt bölümü (docs/denetim/README.md)
DESIGN_SECTION = re.compile(r"^## \d+\. Tasarım kapısı\b")
IN_FORCE = re.compile(r"^## ADR-105 ", re.M)                         # ADR-105 yürürlükte mi (madde 7)
ADR_FILE = "docs/adr/README.md"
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
GIT = ("git", "--no-literal-pathspecs", "-c", "diff.relative=false")   # ortamdan bağımsız git (modül belgesi)
DROPPED = "kayıt eklendiği commit'ten sonra değişmiş; karar düştü (kayda yalnızca sona eklenir, ADR-105 madde 7)"


@dataclass(frozen=True)
class Pending:
    """Henüz atılmamış commit: değişen yollar ve içerikleri (`worktree`'dekiler çalışma ağacından, öbürleri
    index'ten); atası HEAD."""
    files: frozenset[str]
    root: Path
    worktree: frozenset[str] = frozenset()

    def read(self, path: str) -> str | None:
        """Yolun commit'e girecek içeriği; yol commit'te değilse HEAD'deki, silinmişse None."""
        if path not in self.files:
            return _git_ok("show", f"HEAD:{path}")
        if path in self.worktree:
            target = self.root / path
            return target.read_text(encoding="utf-8") if target.is_file() else None
        return _git_ok("show", f":{path}")


def needs_record(files: list[str]) -> bool:
    """Commit kod alanına ya da alan belgesine dokunuyor mu (§10 › Kapsam)."""
    return any(f.startswith(CODE_AREAS) or (f.startswith("docs/") and not f.startswith(NOT_DOMAIN_DOCS))
               for f in files)


def _typo_only(files: list[str]) -> bool:
    return bool(files) and all(f.startswith("docs/") and f.endswith(".md") and not f.startswith(NEVER_EXEMPT)
                               for f in files)


def problem(message: str, files: list[str], commit: str | None = None, pending: Pending | None = None) -> str | None:
    """Commit uygunsa None, değilse nedeni. `commit` verilirse denetmen kaydı da denetlenir (ADR-093); `pending`
    verilirse `commit` atılacak commit'in atasıdır (HEAD) ve değişen yollar onun içeriğiyle okunur."""
    if not APPROVAL.search(message):
        if EXEMPT.search(message):
            return None if _typo_only(files) else "'Kapı muafı: yazım' yalnızca docs/ Markdown düzeltmesinde geçer"
        return 'iletide `TL onayı: <YYYY-AA-GG> — "<TL\'nin sözü>"` satırı yok'
    if commit is None or not needs_record(files) or URGENT.search(message):
        return None
    if EXEMPT.search(message) and _typo_only(files):
        return None
    return record_problem(message, commit, pending)


def record_problem(message: str, commit: str, pending: Pending | None = None) -> str | None:
    """`Denetim:` satırlarının her biri UYGUN bir kayda ve değişmemiş plan sürümüne bağlı mı."""
    refs = RECORD.findall(message)
    if not refs:
        return "iletide `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>` satırı yok (§10, ADR-093)"
    for path, sha in refs:
        if reason := _one_record(path, sha, commit, pending):
            return f"{path}: {reason}"
    return None


def _versions(path: str, commit: str, pending: Pending | None) -> list[tuple[str | None, str | None]]:
    """Kaydın eklendiği commit'ten `commit`'e (ve varsa atılacak commit'e) kadar sürümleri: (commit, içerik)."""
    shas = _git("log", "--reverse", "--format=%H", commit, "--", f":(top){path}").split()
    versions: list[tuple[str | None, str | None]] = [(sha, _git_ok("show", f"{sha}:{path}")) for sha in shas]
    if pending is not None and path in pending.files:
        versions.append((None, pending.read(path)))
    return versions


def _appended_only(versions: list[tuple[str | None, str | None]]) -> bool:
    texts = [text for _, text in versions]
    return all(old is not None and new is not None and new.startswith(old) for old, new in pairwise(texts))


def _in_force_when_added(adder: str | None, pending: Pending | None) -> bool:
    """Kaydı ekleyen commit'te ADR-105 başlığı var mı (ekleyen atılacak commit ise onun içeriği)."""
    if adder is None:
        adr = pending.read(ADR_FILE) if pending is not None else None
    else:
        adr = _git_ok("show", f"{adder}:{ADR_FILE}")
    return bool(adr and IN_FORCE.search(adr))


def _design_head(record: str, *, sectioned_required: bool) -> tuple[str, str] | str:
    """Karar bölümünün `PLAN SÜRÜMÜ` ve `KARAR` satırları; bulunamazsa neden."""
    headings = list(SECTION.finditer(record))
    if not headings:
        if sectioned_required:
            return "ADR-105 yürürlüğünden sonra eklenen kayıt bölümlü olmalı (`## <n>. Tasarım kapısı — <tarih>`)"
        version, decision = PLAN_VERSION.search(record), DECISION.search(record)
        return (version.group() if version else "", decision.group() if decision else "")
    designs = [(i, h) for i, h in enumerate(headings) if DESIGN_SECTION.match(h.group())]
    if not designs:
        return "kayıtta `Tasarım kapısı` bölümü yok (karar yalnızca tasarım bölümünden okunur)"
    i, last = designs[-1]
    end = headings[i + 1].start() if i + 1 < len(headings) else len(record)
    lines = [line.strip() for line in record[last.end():end].splitlines() if line.strip()]
    lines += ["", ""]
    version = lines[0] if PLAN_VERSION.match(lines[0]) else ""
    decision = lines[1] if DECISION.match(lines[1]) else ""
    return version, decision


def _one_record(path: str, sha: str, commit: str, pending: Pending | None = None) -> str | None:
    if not RECORD_PATH.fullmatch(path):
        return "kayıt yolu docs/denetim/<kayıt>.md biçiminde değil"
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha):
        return f"plan SHA'sı '{sha}' en az 7 hex karakter olmalı"
    versions = _versions(path, commit, pending)
    if not versions or versions[-1][1] is None:
        return "kayıt bu commit'te yok"
    if not _appended_only(versions):
        return DROPPED
    if not SECTION.search(versions[-1][1]) and any(text != versions[0][1] for _, text in versions):
        return DROPPED                                  # bölümsüz kayıt tek tasarım bölümüdür; değişemez
    head = _design_head(versions[-1][1], sectioned_required=_in_force_when_added(versions[0][0], pending))
    if isinstance(head, str):
        return head
    version_line, decision = head
    if not decision:
        return "son tasarım kararında `KARAR: UYGUN` yok (ŞARTLI UYGUN ve UYGUN DEĞİL kod izni değildir)"
    if not version_line:
        return "son tasarım kararında `PLAN SÜRÜMÜ` satırı yok"
    return _plan_problem(version_line, sha, commit, pending)


def _plan_problem(version_line: str, sha: str, commit: str, pending: Pending | None) -> str | None:
    full = (_git_ok("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}") or "").strip()
    if not full:
        return f"plan SHA'sı {sha} depoda bir commit değil"
    first = HEX.search(version_line)                  # yalnızca ilk SHA (docs/denetim/README.md biçimi)
    if first is None or not (full.startswith(first.group()) and full.startswith(sha)):
        return f"plan SHA'sı {sha} kaydın PLAN SÜRÜMÜ satırındaki ilk SHA değil"
    plan = PLAN_PATH.search(version_line)
    if plan is None:
        return "kaydın PLAN SÜRÜMÜ satırında plan yolu (docs/planlar/<ad>.md) yok"
    if not _succeeds("merge-base", "--is-ancestor", full, commit):
        return f"plan SHA'sı {sha} bu commit'in atası değil"
    changed = not _succeeds("diff", "--quiet", full, commit, "--", f":(top){plan.group()}")
    if pending is not None and plan.group() in pending.files:
        changed = changed or pending.read(plan.group()) != _git_ok("show", f"{full}:{plan.group()}")
    if changed:
        return f"{plan.group()} {sha}'dan sonra değişmiş; karar düştü (§10)"
    return None


def _git(*args: str) -> str:
    return subprocess.run([*GIT, *args], check=True, capture_output=True, text=True).stdout


def _git_ok(*args: str) -> str | None:
    result = subprocess.run([*GIT, *args], capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else None


def _succeeds(*args: str) -> bool:
    return subprocess.run([*GIT, *args], capture_output=True).returncode == 0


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


def _names(*args: str) -> set[str]:
    """`git <alt komut> -z …` çıktısındaki yollar (kök göreli)."""
    return {name for name in _git(args[0], "-z", *args[1:]).split("\0") if name}


def pending_files(paths: list[str], *, include: bool) -> tuple[set[str], set[str]]:
    """Atılacak commit'in yolları ve bunlardan çalışma ağacından okunanlar (madde 3)."""
    if not paths:
        return _names("diff", "--cached", "--name-only"), set()
    worktree = _names("diff", "--name-only", "HEAD", "--", *paths)
    worktree |= _names("ls-files", "--others", "--exclude-standard", "--full-name", "--", *paths)
    return worktree | (_names("diff", "--cached", "--name-only") if include else set()), worktree


def pending_main(message_file: str, paths: list[str], start: str = RECORD_CHECK_AFTER, *,
                 include: bool = False) -> int:
    """Atılacak commit'i denetler (`git commit -F <ileti> [-i] [-- <yollar>]`); atası HEAD."""
    message = Path(message_file).read_text(encoding="utf-8")
    files, worktree = pending_files(paths, include=include)
    root = Path(_git("rev-parse", "--show-toplevel").strip())
    pending = Pending(frozenset(files), root=root, worktree=frozenset(worktree))
    files = sorted(files)
    _git("cat-file", "-e", f"{start}^{{commit}}")
    commit = "HEAD" if _succeeds("merge-base", "--is-ancestor", start, "HEAD") else None
    if reason := problem(message, files, commit, pending):
        print(f"atılacak commit\n  → {reason}")
        return 1
    print("atılacak commit denetlendi, sorun yok")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--pending"]:
        include = sys.argv[3:4] == ["--include"]
        sys.exit(pending_main(sys.argv[2], sys.argv[3 + include:], include=include))
    sys.exit(main(sys.argv[1], sys.argv[2]))
