"""Ajan hook'ları (.github/scripts/agent_hooks.py, ADR-105 madde 8): her kural için kırmızı (engeller / bildirir) ve
yeşil (geçirir) örnek. Hook'lar geçici dizine kopyalanan gerçek `.claude/settings.json` (plan HG ek E8) üzerinden,
Claude Code gibi çağrılır: olay ve eşleyiciye göre komut seçilir, `CLAUDE_PROJECT_DIR` verilir, girdi stdin'de JSON.
`tl_approval.py` sahtedir: argümanlarını ve dizinini kaydeder."""
import json
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

from hisar_core.config import INFRA_DIR

HOOKS = INFRA_DIR.parent / ".github" / "scripts" / "agent_hooks.py"
REAL_SETTINGS = INFRA_DIR.parent / ".claude" / "settings.json"
AGENTS = ("agent-engineer|ai-quality|devops|frontend-engineer|integrations-engineer|planner|platform-engineer|"
          "public-api-engineer|rag-engineer|security|test-engineer|voice-engineer")


def _entry(matcher: str, mode: str, timeout: int) -> dict:
    command = f'python3 "$CLAUDE_PROJECT_DIR/.github/scripts/agent_hooks.py" {mode}'
    return {"matcher": matcher, "hooks": [{"type": "command", "command": command, "timeout": timeout}]}


SETTINGS = {"hooks": {                                                  # HG ek E8 (belgeyle doğrulandı)
    "PreToolUse": [_entry("Bash", "pre-bash", 30), _entry("Read|Grep|Glob|Edit|Write|NotebookEdit", "pre-file", 5)],
    "PostToolUse": [_entry("Edit|Write", "post-edit", 60)],
    "SubagentStop": [_entry(AGENTS, "subagent-stop", 30)],
}}

FAKE_CHECK = '''import json, os, pathlib, sys
log = pathlib.Path(os.environ["HOOK_LOG"])
log.write_text(log.read_text() + json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
if sys.argv[1] == "--pending":
    sys.exit(1 if "KIRMIZI" in pathlib.Path(sys.argv[2]).read_text() else 0)
sys.exit(1 if pathlib.Path("FAIL").exists() else 0)
'''


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def make_repo(path: Path) -> Path:
    """Sahte `tl_approval.py`'li git deposu; `infra/.env` (izlenmeyen) ve `origin/main`."""
    (path / ".github" / "scripts").mkdir(parents=True)
    (path / ".github" / "scripts" / "tl_approval.py").write_text(FAKE_CHECK)
    (path / "infra").mkdir()
    (path / "infra" / ".env").write_text("SAHTE=1\n")
    (path / "infra" / "compose.yml").write_text("services: {}\n")
    (path / "backend").mkdir()
    (path / ".gitignore").write_text(".env\n")
    git(path, "init", "-q", "-b", "main")
    git(path, "config", "user.email", "t@example.com")
    git(path, "config", "user.name", "t")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "taban")
    git(path, "update-ref", "refs/remotes/origin/main", "HEAD")
    (path / "msg.txt").write_text("ileti\n")
    return path


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = make_repo(tmp_path / "proje")
    for script in ("agent_hooks.py", "hook_shell.py"):
        shutil.copy(HOOKS.parent / script, root / ".github" / "scripts" / script)
    (root / ".claude").mkdir()
    shutil.copy(REAL_SETTINGS, root / ".claude" / "settings.json")
    monkeypatch.setenv("HOOK_LOG", str(tmp_path / "log.jsonl"))
    (tmp_path / "log.jsonl").write_text("")
    return root


def test_real_settings_equal_e8():
    """Depodaki `.claude/settings.json` plan HG ek E8'deki ayarla aynı (kural kümesi değişmez, ADR-105 madde 8)."""
    assert json.loads(REAL_SETTINGS.read_text()) == SETTINGS


def matches(matcher: str, name: str) -> bool:
    """Claude Code eşleyicisi: yalnızca harf, rakam, `_`, `-`, boşluk, `,`, `|` → tam ad listesi; değilse düzenli ifade."""
    if matcher in ("", "*"):
        return True
    if re.fullmatch(r"[\w\s,|-]+", matcher):
        return name in [part.strip() for part in re.split(r"[|,]", matcher)]
    return re.search(matcher, name) is not None


def run_hook(project: Path, event: str, name: str, payload: dict) -> list[subprocess.CompletedProcess]:
    settings = json.loads((project / ".claude" / "settings.json").read_text())
    results = []
    for entry in settings["hooks"].get(event, []):
        if not matches(entry["matcher"], name):
            continue
        for hook in entry["hooks"]:
            env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
            data = {"hook_event_name": event, "cwd": str(project), **payload}
            results.append(subprocess.run(hook["command"], shell=True, env=env, input=json.dumps(data), text=True,
                                          capture_output=True, timeout=hook["timeout"]))
    return results


def tool(project: Path, name: str, **tool_input) -> subprocess.CompletedProcess:
    """PreToolUse; tek hook eşleşmeli. Çıkış 2 = engellendi."""
    (result,) = run_hook(project, "PreToolUse", name, {"tool_name": name, "tool_input": tool_input})
    return result


def bash(project: Path, command: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    if cwd is not None:
        payload["cwd"] = str(cwd)
    (result,) = run_hook(project, "PreToolUse", "Bash", payload)
    return result


def blocked(result: subprocess.CompletedProcess) -> bool:
    assert result.returncode in (0, 2), result.stderr
    return result.returncode == 2 and bool(result.stderr.strip())


def calls(tmp_path: Path) -> list[dict]:
    return [json.loads(line) for line in (tmp_path / "log.jsonl").read_text().splitlines()]


# --- pre-file ------------------------------------------------------------------------------------------------------
def test_env_file_read_or_edit_is_blocked(project):
    for name, key, path in [("Read", "file_path", "infra/.env"), ("Edit", "file_path", "infra/.env.local"),
                            ("Write", "file_path", ".env"), ("NotebookEdit", "notebook_path", "x/.env.prod")]:
        assert blocked(tool(project, name, **{key: str(project / path)})), name
    for name, path in [("Read", "infra/.env.example"), ("Edit", "infra/compose.yml"), ("Write", "backend/.envrc")]:
        assert not blocked(tool(project, name, file_path=str(project / path))), name


def test_grep_and_glob_in_infra_need_env_excluding_glob(project):
    assert blocked(tool(project, "Grep", pattern="x", path="infra"))
    assert blocked(tool(project, "Grep", pattern="x", path=str(project / "infra"), glob="*"))
    assert blocked(tool(project, "Glob", pattern="**/*", path="infra"))
    assert blocked(tool(project, "Grep", pattern="x", glob=".env*"))                       # .env'i hedefleyen glob
    assert not blocked(tool(project, "Grep", pattern="x", path="infra", glob="*.yml"))
    assert not blocked(tool(project, "Grep", pattern="x", path="infra", type="py"))
    assert not blocked(tool(project, "Glob", pattern="**/*.yml", path="infra"))
    assert not blocked(tool(project, "Grep", pattern="x", path="backend"))
    assert not blocked(tool(project, "Grep", pattern="x"))                                # depo kökü: Grep .gitignore'a uyar


# --- pre-bash ------------------------------------------------------------------------------------------------------
def test_bash_reading_env_is_blocked(project):
    for command in ["cat infra/.env", "source .env", "sed -n 1p infra/.env.local", "docker compose --env-file .env config",
                    'head "$PWD/infra/.env"', "cat < infra/.env"]:
        assert blocked(bash(project, command)), command
    for command in ['grep -c "^AD=" infra/.env', "cat infra/.env.example", "git grep -n x -- infra ':!infra/.env'",
                    "make env-sync", "ls infra"]:
        assert not blocked(bash(project, command)), command


def test_recursive_grep_in_infra_is_blocked(project):
    for command in ["grep -rn x infra", "cd infra && grep -r x .", "grep -R x", "grep -rl x .", "rg x infra",
                    "grep -r -e x infra/"]:
        assert blocked(bash(project, command)), command
    for command in ["git grep -n x -- infra", "grep -r --exclude='.env*' x infra", "grep -rn --include='*.yml' x infra",
                    "grep x infra/compose.yml", "grep -rn x backend", "rg x backend", "rg -g '*.yml' x infra"]:
        assert not blocked(bash(project, command)), command


def test_force_push_is_blocked(project):
    for command in ["git push --force", "git push -f origin x", "git push --force-with-lease origin claude/hg",
                    "git push origin +claude/hg", "git push -uf origin x"]:
        assert blocked(bash(project, command)), command
    assert not blocked(bash(project, "git push origin claude/hg"))
    assert not blocked(bash(project, "git push -u origin claude/hg"))


def test_rebase_is_blocked(project):
    for command in ["git rebase main", "git -C . rebase -i HEAD~2", "git pull --rebase", "cd backend && git rebase main"]:
        assert blocked(bash(project, command)), command
    assert not blocked(bash(project, "git merge --no-ff main"))
    assert not blocked(bash(project, "git pull --ff-only"))


def test_amend_is_blocked(project):
    assert blocked(bash(project, "git commit --amend -F msg.txt"))
    assert not blocked(bash(project, "git commit -F msg.txt"))


def test_commit_without_message_file_is_blocked(project):
    for command in ['git commit -m "x"', "git commit", "git commit -am x", "git commit -F -", "git commit -C HEAD",
                    "git commit -F yok.txt", "cat > yeni.txt <<'EOF'\nx\nEOF\ngit commit -F yeni.txt"]:
        assert blocked(bash(project, command)), command
    for command in ["git commit -F msg.txt", "git commit --file=msg.txt -- backend", "git commit -qF msg.txt"]:
        assert not blocked(bash(project, command)), command


def test_heredoc_body_is_not_a_command(project):
    assert not blocked(bash(project, "cat > m.txt <<'EOF'\ngit rebase main\ncat infra/.env\nEOF"))
    assert blocked(bash(project, "cat > m.txt <<'EOF'\nx\nEOF\ngit rebase main"))


def test_commit_runs_pending_check_in_git_target(project, tmp_path):
    other = make_repo(tmp_path / "calisma-kopyasi")
    (other / "kirmizi.txt").write_text("ileti\nKIRMIZI\n")
    assert blocked(bash(project, "git commit -F kirmizi.txt", cwd=other))               # denetim geçmedi
    assert not blocked(bash(project, "git commit -F msg.txt -- backend a.py", cwd=other))
    assert not blocked(bash(project, f"git -C {other} commit -F msg.txt"))
    assert not blocked(bash(project, f"cd {other} && git commit -aF msg.txt"))
    assert not blocked(bash(project, "git commit -F msg.txt"))                             # ikisi de yok: girdideki cwd
    log = calls(tmp_path)
    assert [entry["cwd"] for entry in log] == [str(other.resolve())] * 4 + [str(project)]
    assert log[0]["argv"] == ["--pending", str((other / "kirmizi.txt").resolve())]
    assert log[1]["argv"][2:] == ["backend", "a.py"]
    assert all(entry["argv"][0] == "--pending" for entry in log)
    assert not blocked(bash(project, "git status && git log -1"))
    assert len(calls(tmp_path)) == len(log)                                                 # commit dışı git denetlemez


# --- post-edit (yalnızca bildirir) ---------------------------------------------------------------------------------
def fake_tool(path: Path, exit_code: int, output: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\necho '{output}'\nexit {exit_code}\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def post_edit(project: Path, file: Path) -> list[subprocess.CompletedProcess]:
    payload = {"tool_name": "Edit", "tool_input": {"file_path": str(file)}, "tool_response": {"filePath": str(file)}}
    return run_hook(project, "PostToolUse", "Edit", payload)


def test_post_edit_reports_lint_of_the_file_only(project):
    py, ts = project / "backend" / "a.py", project / "frontend" / "src" / "a.tsx"
    ts.parent.mkdir(parents=True)
    py.write_text("import os\n")
    ts.write_text("export {}\n")
    fake_tool(project / "backend" / ".venv" / "bin" / "ruff", 1, "F401 os imported but unused")
    fake_tool(project / "frontend" / "node_modules" / ".bin" / "prettier", 1, "Code style issues")
    fake_tool(project / "frontend" / "node_modules" / ".bin" / "eslint", 0, "")
    (result,) = post_edit(project, py)
    assert result.returncode == 0
    assert "F401" in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
    (result,) = post_edit(project, ts)
    assert "Code style" in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
    fake_tool(project / "backend" / ".venv" / "bin" / "ruff", 0, "All checks passed!")
    (result,) = post_edit(project, py)
    assert (result.returncode, result.stdout) == (0, "")
    (result,) = post_edit(project, project / "infra" / "compose.yml")                    # ne py ne ts: denetim yok
    assert (result.returncode, result.stdout) == (0, "")


# --- subagent-stop -------------------------------------------------------------------------------------------------
def stop(project: Path, agent: str, active: bool = False) -> list[subprocess.CompletedProcess]:
    return run_hook(project, "SubagentStop", agent, {"agent_type": agent, "agent_id": "a1", "stop_hook_active": active})


def test_subagent_stop_blocks_once_when_check_fails(project, tmp_path):
    (project / "FAIL").write_text("")
    (result,) = stop(project, "devops")
    decision = json.loads(result.stdout)
    assert decision["decision"] == "block" and "tl_approval.py origin/main HEAD" in decision["reason"]
    assert calls(tmp_path)[-1]["argv"] == ["origin/main", "HEAD"]
    (result,) = stop(project, "devops", active=True)                                     # ikinci kez durdurmaz
    assert (result.returncode, result.stdout) == (0, "")
    assert stop(project, "Explore") == []                                                 # eşleyici: ekip ajanları
    (project / "FAIL").unlink()
    (result,) = stop(project, "platform-engineer")
    assert (result.returncode, result.stdout) == (0, "")
