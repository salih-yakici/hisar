"""Kapı kaydı denetimi (.github/scripts/tl_approval.py, ANAYASA §10, TB5.5, ADR-093, ADR-105 madde 7): onay satırı
biçimi, yazım muafiyeti, denetmen kaydı (kayıt, karar, plan SHA'sı; tek kayıt dosyası: yalnızca sona ekleme, bölüm
okuma, yürürlük) ve `--pending` kipi; gerçek git deposu tmp_path'te."""
import importlib.util
import itertools
import subprocess

import pytest

from hisar_core.config import INFRA_DIR

spec = importlib.util.spec_from_file_location("tl_approval", INFRA_DIR.parent / ".github" / "scripts" / "tl_approval.py")
tl_approval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tl_approval)

CODE = ["backend/modules/platform/services/provisioning.py"]
OK = 'TB5.4: düzeltme\n\nTL onayı: 2026-10-24 — "bunları yapalım"\n\nCo-Authored-By: x'


def test_approval_line_required_for_code():
    assert tl_approval.problem(OK, CODE) is None
    assert tl_approval.problem(OK.replace('"bunları yapalım"', '"söz" (plan TB5.1)'), CODE) is None   # kısa not
    assert tl_approval.problem("TB5.4: düzeltme", CODE)
    assert tl_approval.problem('TL onayı: dün — "tamam"', CODE)                    # tarih biçimi
    assert tl_approval.problem('Metin TL onayı: 2026-10-24 — "tamam"', CODE)     # satır başında olmalı


def test_typo_exemption_only_for_domain_docs():
    typo = "docs: yazım\n\nKapı muafı: yazım"
    assert tl_approval.problem(typo, ["docs/03-api-sozlesmesi.md"]) is None
    assert tl_approval.problem(typo, ["docs/03-api-sozlesmesi.md", *CODE])
    assert tl_approval.problem(typo, ["docs/ANAYASA.md"])
    assert tl_approval.problem(typo, ["docs/planlar/TB.md"])
    assert tl_approval.problem(typo, ["docs/adr/README.md"])                     # ADR ve kayıt da TL onayı ister
    assert tl_approval.problem(typo, ["docs/denetim/2026-11-22-dz2-tasarim.md"])
    assert tl_approval.problem(typo, [])


# --- Denetmen kaydı (ADR-093): gerçek git deposu tmp_path'te --------------------------------------------------------
PLAN = "docs/planlar/X.md"
REC = "docs/denetim/2026-11-22-x-tasarim.md"
APPROVAL_LINE = 'TL onayı: 2026-11-22 — "uygundur"'


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(repo, files: dict[str, str], message: str) -> str:
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    git("add", "-A")
    git("commit", "-q", "--allow-empty", "-m", message)
    return git("rev-parse", "HEAD")


def record(plan_sha: str, decision: str = "**UYGUN**", style: str = "dash") -> str:
    version = (f"PLAN SÜRÜMÜ: `{plan_sha}` — `{PLAN}`. Planı okudum." if style == "dash"
               else f"PLAN SÜRÜMÜ: `{PLAN}` @ {plan_sha}. Commit iletisinde onay var.")
    return f"# Tasarım kapısı\n\n{version}\n\nKARAR: {decision}\n\nÖZET: …\n"


def code_message(ref: str) -> str:
    return f"X adım 1: kod\n\n{APPROVAL_LINE}\nDenetim: {ref}\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    git("init", "-q", "-b", "main")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("config", "commit.gpgsign", "false")
    base = commit(tmp_path, {"README.md": "x\n"}, "taban")
    plan = commit(tmp_path, {PLAN: "plan\n"}, f"X planı\n\n{APPROVAL_LINE}")
    return tmp_path, base, plan


_records = itertools.count()


def code_commit(path, plan_sha: str, rec: str, ref_sha: str | None = None,
                ref_path: str | None = None) -> tuple[str, str]:
    """Kod commit'i, kendi yeni kaydıyla (kayıt eklendiği commit'ten sonra değişmez)."""
    record_path = f"docs/denetim/2026-11-22-x{next(_records)}-tasarim.md"
    message = code_message(f"{ref_path or record_path} @ {ref_sha or plan_sha}")
    sha = commit(path, {record_path: rec, "backend/a.py": "x = 1\n"}, message)
    return message, sha


def test_record_scope_covers_code_and_domain_docs_only():
    for path in ["backend/a.py", "frontend/src/a.ts", "infra/compose.yml", "catalog/t.yaml", "evals/x.py",
                 ".github/workflows/ci.yml", "docs/08-dagitim.md"]:
        assert tl_approval.needs_record([path]), path
    for path in ["docs/ANAYASA.md", "docs/adr/README.md", "docs/planlar/X.md", "docs/denetim/r.md", "CLAUDE.md",
                 ".claude/agents/backend.md"]:
        assert not tl_approval.needs_record([path]), path


def test_record_accepted_for_approved_unchanged_plan(repo):
    path, _, plan = repo
    for style in ("dash", "at"):                                        # iki PLAN SÜRÜMÜ biçimi
        message, sha = code_commit(path, plan, record(plan, style=style))
        assert tl_approval.problem(message, ["backend/a.py"], sha) is None
        message, sha = code_commit(path, plan, record(plan, style=style), ref_sha=plan[:7])               # 7 hex önek
        assert tl_approval.problem(message, ["backend/a.py"], sha) is None


def test_record_decision_must_be_plain_uygun(repo):
    path, _, plan = repo
    for decision in ("UYGUN", "**UYGUN.** Şart yok.", "UYGUN — gerekçe"):
        message, sha = code_commit(path, plan, record(plan, decision))
        assert tl_approval.problem(message, ["backend/a.py"], sha) is None, decision
    for decision in ("**ŞARTLI UYGUN.**", "ŞARTLI UYGUN", "UYGUN DEĞİL", "**UYGUN DEĞİL**"):
        message, sha = code_commit(path, plan, record(plan, decision))
        assert "KARAR" in tl_approval.problem(message, ["backend/a.py"], sha), decision


def test_record_line_required_unless_exempt(repo):
    path, _, plan = repo
    no_record = f"X: kod\n\n{APPROVAL_LINE}\n"
    sha = commit(path, {"backend/a.py": "y = 1\n"}, no_record)
    assert "Denetim:" in tl_approval.problem(no_record, ["backend/a.py"], sha)
    assert tl_approval.problem(no_record, ["backend/a.py"], None) is None                  # başlangıçtan önceki commit
    assert tl_approval.problem(no_record, ["docs/ANAYASA.md", "docs/adr/README.md", "CLAUDE.md", ".claude/x.md",
                                           PLAN, REC], sha) is None                       # (i) yönetişim belgeleri
    urgent = no_record + "Acil: portal yanıt vermiyor\n"
    assert tl_approval.problem(urgent, ["backend/a.py"], sha) is None                      # (ii) acil
    typo = "docs: yazım\n\nKapı muafı: yazım"
    assert tl_approval.problem(typo, ["docs/08-dagitim.md"], sha) is None                  # (iii) yazım
    assert tl_approval.problem(typo + f"\n{APPROVAL_LINE}", ["docs/08-dagitim.md"], sha) is None


def test_record_sha_must_be_in_record_and_long_enough(repo):
    path, base, plan = repo
    message, sha = code_commit(path, plan, record(plan), ref_sha=base)                   # kayıtta başka SHA
    assert "ilk SHA değil" in tl_approval.problem(message, ["backend/a.py"], sha)
    message, sha = code_commit(path, plan, record(plan), ref_sha=plan[:6])               # 6 hex
    assert "en az 7 hex" in tl_approval.problem(message, ["backend/a.py"], sha)
    message, sha = code_commit(path, plan, record(plan), ref_path="docs/denetim/yok.md")
    assert "kayıt bu commit'te yok" in tl_approval.problem(message, ["backend/a.py"], sha)


def test_record_sha_must_be_ancestor(repo):
    path, _, plan = repo
    git("checkout", "-q", "-b", "side")
    side = commit(path, {PLAN: "yan dal planı\n"}, f"yan plan\n\n{APPROVAL_LINE}")
    git("checkout", "-q", "main")
    message, sha = code_commit(path, side, record(side))
    assert "atası değil" in tl_approval.problem(message, ["backend/a.py"], sha)


def test_record_falls_when_plan_changed(repo):
    path, _, plan = repo
    commit(path, {PLAN: "plan, değişti\n"}, f"plan sürüm 2\n\n{APPROVAL_LINE}")
    message, sha = code_commit(path, plan, record(plan))
    assert "karar düştü" in tl_approval.problem(message, ["backend/a.py"], sha)


def test_main_checks_records_only_after_start(repo, capsys):
    path, base, plan = repo
    old = commit(path, {"backend/a.py": "eski = 1\n"}, f"eski kod\n\n{APPROVAL_LINE}")      # kayıtsız, başlangıçta
    commit(path, {"backend/a.py": "yeni = 1\n"}, f"yeni kod\n\n{APPROVAL_LINE}")          # kayıtsız, sonra
    assert tl_approval.main(base, "HEAD", start=old) == 1
    assert "1 sorunlu" in capsys.readouterr().out
    git("reset", "-q", "--hard", old)
    code_commit(path, plan, record(plan))
    assert tl_approval.main(base, "HEAD", start=old) == 0
    with pytest.raises(subprocess.CalledProcessError):                                   # başlangıç yoksa sessiz geçmez
        tl_approval.main(base, "HEAD", start="0" * 40)


def test_record_falls_when_record_changed_after_it_was_added(repo):
    """UYGUN DEĞİL kaydının KARAR satırı sonradan UYGUN'a çevrilirse karar düşer (kapı atlatma yolu kapalı)."""
    path, _, plan = repo
    rec = "docs/denetim/2026-11-22-y-tasarim.md"
    commit(path, {rec: record(plan, "**UYGUN DEĞİL**")}, f"kayıt\n\n{APPROVAL_LINE}")
    commit(path, {rec: record(plan)}, f"kayıt düzeltmesi\n\n{APPROVAL_LINE}")
    message = code_message(f"{rec} @ {plan}")
    sha = commit(path, {"backend/a.py": "z = 1\n"}, message)
    assert "değişmiş; karar düştü" in tl_approval.problem(message, ["backend/a.py"], sha)


def test_only_the_first_sha_of_the_plan_version_line_counts(repo):
    path, base, plan = repo
    rec = f"PLAN SÜRÜMÜ: `{plan}` — `{PLAN}`. Önceki sürüm `{base}`.\n\nKARAR: **UYGUN**\n"
    message, sha = code_commit(path, plan, rec)
    assert tl_approval.problem(message, ["backend/a.py"], sha) is None
    message, sha = code_commit(path, plan, rec, ref_sha=base)                      # satırda geçiyor ama ilk değil
    assert "ilk SHA değil" in tl_approval.problem(message, ["backend/a.py"], sha)


# --- Tek kayıt dosyası (ADR-105 madde 7): yalnızca sona ekleme, son tasarım bölümü, yürürlük --------------------------
ADR = "docs/adr/README.md"
IN_FORCE_ADR = "# ADR\n\n## ADR-104 — önceki\n\n---\n\n## ADR-105 — Tek akış\n"


def section(n: int, title: str, plan_sha: str, decision: str = "UYGUN") -> str:
    return f"## {n}. {title} — 2026-12-14\n\nPLAN SÜRÜMÜ: `{plan_sha}` — `{PLAN}` (sürüm 1)\nKARAR: {decision}\n\nÖZET: …\n\n"


def add_record(path, rec: str, text: str, extra: dict[str, str] | None = None) -> str:
    return commit(path, {rec: text, **(extra or {})}, f"kayıt\n\n{APPROVAL_LINE}")


def check(path, rec: str, plan_sha: str) -> str | None:
    message = code_message(f"{rec} @ {plan_sha}")
    sha = commit(path, {"backend/a.py": f"v = {next(_records)}\n"}, message)
    return tl_approval.problem(message, ["backend/a.py"], sha)


def test_sectioned_record_appended_is_accepted(repo):
    """Yeşil: kayda yeni bölüm sona eklenir; karar son tasarım bölümünden (ADR-105 yürürlükteyken de)."""
    path, _, plan = repo
    rec = "docs/denetim/2026-12-14-a.md"
    first = "# A\n\n" + section(1, "Tasarım kapısı", plan)
    add_record(path, rec, first, {ADR: IN_FORCE_ADR})
    assert check(path, rec, plan) is None
    add_record(path, rec, first + section(2, "Teslim kapısı", plan, "ŞARTLI UYGUN") + section(3, "TL kararı", plan, "—"))
    assert check(path, rec, plan) is None


def test_record_falls_when_earlier_section_changed(repo):
    """Kırmızı: önceki bölüm sonradan değişti (sona ekleme değil)."""
    path, _, plan = repo
    rec = "docs/denetim/2026-12-14-b.md"
    first = "# B\n\n" + section(1, "Tasarım kapısı", plan, "UYGUN DEĞİL")
    add_record(path, rec, first)
    add_record(path, rec, first.replace("UYGUN DEĞİL", "UYGUN") + section(2, "TL kararı", plan, "—"))
    assert "değişmiş; karar düştü" in check(path, rec, plan)


def test_last_design_section_with_other_sha_falls(repo):
    """Kırmızı: son tasarım bölümü başka plan sürümüne ait; atıftaki SHA ilk bölümde UYGUN olsa da geçmez."""
    path, _, plan = repo
    plan2 = commit(path, {PLAN: "plan sürüm 2\n"}, f"X plan sürüm 2\n\n{APPROVAL_LINE}")
    rec = "docs/denetim/2026-12-14-c.md"
    add_record(path, rec, "# C\n\n" + section(1, "Tasarım kapısı", plan) + section(2, "Tasarım kapısı", plan2))
    assert "ilk SHA değil" in check(path, rec, plan)
    assert check(path, rec, plan2) is None


def test_last_design_section_not_uygun_drops_decision(repo):
    """Kırmızı: denetmen kararı düşürdü (aynı PLAN SÜRÜMÜ ile yeni tasarım bölümü, UYGUN DEĞİL)."""
    path, _, plan = repo
    rec = "docs/denetim/2026-12-14-d.md"
    first = "# D\n\n" + section(1, "Tasarım kapısı", plan)
    add_record(path, rec, first)
    assert check(path, rec, plan) is None
    add_record(path, rec, first + section(2, "Tasarım kapısı", plan, "UYGUN DEĞİL"))
    assert "KARAR" in check(path, rec, plan)


def test_uygun_only_in_delivery_section_is_not_a_design_decision(repo):
    """Kırmızı: `KARAR: UYGUN` yalnızca teslim bölümünde; tasarım bölümü yok ya da UYGUN değil."""
    path, _, plan = repo
    rec = "docs/denetim/2026-12-14-e.md"
    add_record(path, rec, "# E\n\n" + section(1, "Teslim kapısı", plan))
    assert "Tasarım kapısı` bölümü yok" in check(path, rec, plan)
    rec2 = "docs/denetim/2026-12-14-e2.md"
    add_record(path, rec2, "# E2\n\n" + section(1, "Tasarım kapısı", plan, "ŞARTLI UYGUN")
               + section(2, "Teslim kapısı", plan))
    assert "KARAR" in check(path, rec2, plan)


def test_design_section_head_must_be_its_first_two_lines(repo):
    """Kırmızı: tasarım bölümünün ilk iki satırı PLAN SÜRÜMÜ ve KARAR değil (KARAR bölümün içinde aşağıda)."""
    path, _, plan = repo
    rec = "docs/denetim/2026-12-14-f.md"
    text = f"## 1. Tasarım kapısı — 2026-12-14\n\nÖZET: …\nPLAN SÜRÜMÜ: `{plan}` — `{PLAN}`\nKARAR: UYGUN\n"
    add_record(path, rec, text)
    assert "KARAR" in check(path, rec, plan)


def test_sectionless_record_after_adr105_falls(repo):
    """Kırmızı: kaydı ekleyen commit'te ADR-105 başlığı var ve kayıt bölümsüz. Ağaçta ADR-105 başlığı olmalı."""
    path, _, plan = repo
    rec = "docs/denetim/2026-12-14-g.md"
    add_record(path, rec, record(plan), {ADR: IN_FORCE_ADR})
    assert "bölümlü olmalı" in check(path, rec, plan)


def test_sectionless_old_record_is_accepted(repo):
    """Yeşil: ADR-105'ten önce eklenmiş bölümsüz kayıt tek tasarım bölümüdür; ADR-105 sonra gelse de geçer.
    Yürürlük ölçütü başlık: ADR-104 ya da gövdede geçen `ADR-105` adı yürürlük sayılmaz."""
    path, _, plan = repo
    rec = "docs/denetim/2026-12-14-h.md"
    add_record(path, rec, record(plan), {ADR: "# ADR\n\n## ADR-104 — önceki\n\nADR-105 ile değişti.\n"})
    assert check(path, rec, plan) is None
    commit(path, {ADR: IN_FORCE_ADR}, f"ADR-105 yürürlük\n\n{APPROVAL_LINE}")
    assert check(path, rec, plan) is None


def test_sectionless_record_append_without_section_drops_decision(repo):
    """Kırmızı: bölümsüz eski kayda başlıksız satır eklendi; karar ne yöne değişirse değişsin düşer (yalnızca
    `## <n>.` başlıklı bölüm eklenebilir)."""
    path, _, plan = repo
    old_adr = {ADR: "# ADR\n\n## ADR-104 — önceki\n"}
    rec = "docs/denetim/2026-12-14-i.md"
    add_record(path, rec, record(plan, "ŞARTLI UYGUN"), old_adr)
    add_record(path, rec, record(plan, "ŞARTLI UYGUN") + "\nKARAR: UYGUN\n")
    assert "karar düştü" in check(path, rec, plan)
    rec2 = "docs/denetim/2026-12-14-j.md"
    add_record(path, rec2, record(plan))
    assert check(path, rec2, plan) is None
    add_record(path, rec2, record(plan) + "\nKARAR: UYGUN DEĞİL\n")
    assert "karar düştü" in check(path, rec2, plan)


# --- `--pending` kipi (ADR-105 madde 8): atılacak commit, atası HEAD --------------------------------------------------
def pending(path, message: str, paths: list[str], start: str, *, include: bool = False) -> int:
    (path / ".git" / "MSG").write_text(message)
    return tl_approval.pending_main(str(path / ".git" / "MSG"), paths, start=start, include=include)


def test_pending_paths_cover_untracked_and_included_index(repo, capsys):
    """Kırmızı: yollar altındaki izlenmeyen dosya ve `-i` ile index'teki yol da commit'e girer; kayıt ister."""
    path, base, _ = repo
    no_record = f"X: kod\n\n{APPROVAL_LINE}\n"
    (path / "backend").mkdir(exist_ok=True)
    (path / "backend" / "yeni.py").write_text("y = 1\n")                          # izlenmeyen
    assert pending(path, no_record, ["backend"], base) == 1
    assert "Denetim:" in capsys.readouterr().out
    assert pending(path, no_record, [":(top)backend/yeni.py"], base) == 1        # hook'un -a biçimi
    git("add", "backend/yeni.py")
    (path / "docs" / "planlar").mkdir(parents=True, exist_ok=True)
    (path / "docs" / "planlar" / "Y.md").write_text("plan\n")
    assert pending(path, no_record, ["docs/planlar/Y.md"], base) == 0            # yalnızca yol (--only)
    assert pending(path, no_record, ["docs/planlar/Y.md"], base, include=True) == 1
    assert "Denetim:" in capsys.readouterr().out


def test_pending_checks_message_and_record(repo, capsys):
    path, base, plan = repo
    rec = "docs/denetim/2026-12-14-p.md"
    add_record(path, rec, "# P\n\n" + section(1, "Tasarım kapısı", plan))
    (path / "backend").mkdir(exist_ok=True)
    (path / "backend" / "a.py").write_text("p = 1\n")
    git("add", "backend/a.py")
    good = code_message(f"{rec} @ {plan}")
    assert pending(path, good, ["backend/a.py"], base) == 0                    # yeşil: yollar verildi
    assert pending(path, good, [], base) == 0                                  # yeşil: index (git diff --cached)
    assert pending(path, "X: kod\n", ["backend/a.py"], base) == 1              # kırmızı: TL onayı yok
    assert "TL onayı" in capsys.readouterr().out
    no_record = f"X: kod\n\n{APPROVAL_LINE}\n"
    assert pending(path, no_record, ["backend/a.py"], base) == 1               # kırmızı: Denetim satırı yok
    assert "Denetim:" in capsys.readouterr().out
    assert pending(path, no_record, ["docs/ANAYASA.md"], base) == 0            # yönetişim belgesi: kayıt istemez


def test_pending_sees_plan_and_record_changes_of_the_commit(repo, capsys):
    """Kırmızı: atılacak commit planı ya da kaydın önceki bölümünü değiştiriyor; yeşil: kayda sona ekliyor, yeni kayıt."""
    path, base, plan = repo
    rec = "docs/denetim/2026-12-14-q.md"
    first = "# Q\n\n" + section(1, "Tasarım kapısı", plan)
    add_record(path, rec, first)
    good = code_message(f"{rec} @ {plan}")
    (path / "backend").mkdir(exist_ok=True)
    (path / "backend" / "a.py").write_text("q = 1\n")
    git("add", "backend/a.py")
    (path / PLAN).write_text("plan, değişti\n")
    assert pending(path, good, ["backend/a.py", PLAN], base) == 1
    assert "karar düştü" in capsys.readouterr().out
    assert pending(path, good, ["backend/a.py"], base) == 0                    # plan commit'e girmiyor
    git("checkout", "-q", "--", PLAN)
    (path / rec).write_text(first.replace("UYGUN", "UYGUN DEĞİL"))
    assert pending(path, good, ["backend/a.py", rec], base) == 1
    assert "değişmiş; karar düştü" in capsys.readouterr().out
    (path / rec).write_text(first + section(2, "TL kararı", plan, "—"))
    assert pending(path, good, ["backend/a.py", rec], base) == 0
    new = "docs/denetim/2026-12-14-q2.md"
    (path / new).write_text("# Q2\n\n" + section(1, "Tasarım kapısı", plan))
    git("add", new)
    assert pending(path, code_message(f"{new} @ {plan}"), ["backend/a.py", new], base) == 0


# --- alt dizinden koşu (TDK): denetim yolları depo köküne göre, `--pending` yolları cwd'ye göre ------------------------
def test_main_from_subdirectory_matches_root(repo, capsys, monkeypatch):
    """Kabul edilen kayıt alt dizinden koşuda da kabul edilir; çıktı kökten koşulanla aynı."""
    path, base, plan = repo
    code_commit(path, plan, record(plan))
    assert tl_approval.main(base, "HEAD", start=base) == 0
    from_root = capsys.readouterr().out
    monkeypatch.chdir(path / "backend")
    assert tl_approval.main(base, "HEAD", start=base) == 0
    assert capsys.readouterr().out == from_root


def test_record_falls_when_plan_changed_from_subdirectory(repo, monkeypatch):
    """Kırmızı: plan sonradan değişti; alt dizinden koşuda da karar düşer (yol cwd'ye göre çözülüp boş fark vermez)."""
    path, _, plan = repo
    commit(path, {PLAN: "plan, değişti\n"}, f"plan sürüm 2\n\n{APPROVAL_LINE}")
    message, sha = code_commit(path, plan, record(plan))
    monkeypatch.chdir(path / "backend")
    assert "karar düştü" in tl_approval.problem(message, ["backend/a.py"], sha)


def test_pending_from_subdirectory_finds_record_and_plan(repo, capsys, monkeypatch):
    """`--pending` alt dizinden: kayıt ve plan bulunur, cwd'ye göre verilen yol (`a.py` = `backend/a.py`) commit'e girer."""
    path, base, plan = repo
    rec = "docs/denetim/2026-12-22-s.md"
    add_record(path, rec, "# S\n\n" + section(1, "Tasarım kapısı", plan))
    (path / "backend").mkdir(exist_ok=True)
    (path / "backend" / "a.py").write_text("s = 1\n")
    monkeypatch.chdir(path / "backend")
    assert tl_approval.pending_files(["a.py"], include=False)[0] == {"backend/a.py"}
    good = code_message(f"{rec} @ {plan}")
    assert pending(path, good, ["a.py"], base) == 0
    assert "sorun yok" in capsys.readouterr().out
    assert pending(path, f"X: kod\n\n{APPROVAL_LINE}\n", ["a.py"], base) == 1      # yol commit'e girdi: kayıt ister
    assert "Denetim:" in capsys.readouterr().out
    (path / PLAN).write_text("plan, değişti\n")
    assert pending(path, good, ["a.py", f"../{PLAN}"], base) == 1                # plan değişikliği alt dizinden de
    assert "karar düştü" in capsys.readouterr().out


# --- git ortamından bağımsızlık (TDK2): pathspec ortamı ve `diff.relative` ayarı kararı değiştirmez -----------------
def test_pending_requires_root():
    """`Pending` kökü zorunlu: cwd varsayılanı yok (alt dizinden koşuda kök göreli yollar yanlış yerde okunmasın)."""
    with pytest.raises(TypeError):
        tl_approval.Pending(frozenset({"backend/a.py"}))
    with pytest.raises(TypeError):
        tl_approval.Pending(files=frozenset({"backend/a.py"}), worktree=frozenset())


def _subdir_cases(path, plan) -> str:
    """Kabul edilen kayıt (main), sonra plan değişikliği bekleyen çalışma ağacı (--pending); kayıt yolu döner."""
    code_commit(path, plan, record(plan))
    rec = "docs/denetim/2026-12-22-g.md"
    add_record(path, rec, "# G\n\n" + section(1, "Tasarım kapısı", plan))
    (path / "backend" / "a.py").write_text("g = 1\n")
    return rec


@pytest.mark.parametrize("hostile", ["literal", "relative"])
def test_git_environment_does_not_change_decision(repo, capsys, monkeypatch, hostile):
    """`GIT_LITERAL_PATHSPECS=1` ortamı ya da yerel `diff.relative=true` ayarıyla alt dizinden: `main` kökten temiz
    koşuyla aynı, `--pending` kök dışı plan değişikliğini görür, sonradan değişen planda karar düşer."""
    path, base, plan = repo
    rec = _subdir_cases(path, plan)
    assert tl_approval.main(base, "HEAD", start=base) == 0
    from_root = capsys.readouterr().out
    good = code_message(f"{rec} @ {plan}")
    (path / PLAN).write_text("plan, değişti\n")
    monkeypatch.chdir(path / "backend")
    if hostile == "literal":
        monkeypatch.setenv("GIT_LITERAL_PATHSPECS", "1")
    else:
        git("config", "diff.relative", "true")                                      # yerel ayar (--global değil)
    assert tl_approval.main(base, "HEAD", start=base) == 0
    assert capsys.readouterr().out == from_root
    assert tl_approval.pending_files(["a.py", f"../{PLAN}"], include=False)[0] == {"backend/a.py", PLAN}
    assert pending(path, good, ["a.py"], base) == 0
    assert "sorun yok" in capsys.readouterr().out
    assert pending(path, good, ["a.py", f"../{PLAN}"], base) == 1                 # kök dışı plan değişikliği
    assert "karar düştü" in capsys.readouterr().out
    (path / rec).write_text("# G\n\n" + section(1, "Tasarım kapısı", plan, "UYGUN DEĞİL"))
    assert pending(path, good, ["a.py", f"../{rec}"], base) == 1                  # kök dışı kayıt değişikliği
    assert "değişmiş; karar düştü" in capsys.readouterr().out


@pytest.mark.parametrize("hostile", ["literal", "relative"])
def test_record_falls_when_plan_changed_in_git_environment(repo, monkeypatch, hostile):
    """Kırmızı: plan sonradan değişti; pathspec ortamı ya da `diff.relative` farkı boş gösterip yanlış yeşil vermez."""
    path, _, plan = repo
    commit(path, {PLAN: "plan, değişti\n"}, f"plan sürüm 2\n\n{APPROVAL_LINE}")
    message, sha = code_commit(path, plan, record(plan))
    monkeypatch.chdir(path / "backend")
    if hostile == "literal":
        monkeypatch.setenv("GIT_LITERAL_PATHSPECS", "1")
    else:
        git("config", "diff.relative", "true")
    assert "karar düştü" in (tl_approval.problem(message, ["backend/a.py"], sha) or "")
