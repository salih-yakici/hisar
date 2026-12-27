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
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)                  # kullanıcı ayarı (ör. pull.rebase) karışmaz
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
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


def raw(project: Path, mode: str, stdin: str) -> subprocess.CompletedProcess:
    """Hook'u ham girdiyle çağırır (bozuk JSON, beklenmeyen şekil)."""
    return subprocess.run(["python3", str(project / ".github" / "scripts" / "agent_hooks.py"), mode], input=stdin,
                          text=True, capture_output=True, timeout=30)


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
    assert not blocked(tool(project, "Grep", pattern="x", path="infra/compose.yml"))       # tek dosya, `.env` değil
    assert blocked(tool(project, "Grep", pattern="x", path="infra/.env"))


# --- pre-bash ------------------------------------------------------------------------------------------------------
def test_bash_reading_env_is_blocked(project):
    for command in ["cat infra/.env", "source .env", "sed -n 1p infra/.env.local", "docker compose --env-file .env config",
                    'head "$PWD/infra/.env"', "cat < infra/.env"]:
        assert blocked(bash(project, command)), command
    for command in ['grep -c "^AD=" infra/.env', "cat infra/.env.example", "git grep -n x -- infra ':!infra/.env'",
                    "make env-sync", "ls infra", "cat infra/*"]:
        assert not blocked(bash(project, command)), command


def test_env_glob_is_an_env_file(project):
    """Kırmızı: `.env`'i kapsayan glob (kabuk açar); `*` baştaki noktayla eşleşmediği için `infra/*` geçer (yukarıda).
    `.env.ex*` de engellenir: `.env.extra` gibi gerçek bir `.env` dosyasını da açabilir."""
    for command in ["cat infra/.en*", "cat infra/.env*", "head infra/.e?v", "cat infra/.[e]nv", "cat infra/.env.ex*"]:
        assert blocked(bash(project, command)), command


def test_commands_naming_env_without_reading_it_pass(project):
    """Yeşil: içerik okumayan komut `.env` adını alabilir; yalnızca yönlendirme hedefi denetlenir."""
    for command in ["test -f infra/.env", "[ -f infra/.env ] && echo var", "[[ -e .env ]]", "ls -la infra/.env",
                    "echo infra/.env", "git check-ignore -q infra/.env", "grep -c x infra/.env"]:
        assert not blocked(bash(project, command)), command
    for command in ["echo x > infra/.env", "echo x >> .env", "ls < infra/.env"]:
        assert blocked(bash(project, command)), command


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
    for command in ["git rebase main", "git -C . rebase -i HEAD~2", "git pull --rebase", "cd backend && git rebase main",
                    "X=1 git rebase main", "git pull --rebase=merges", "git pull -r origin main"]:
        assert blocked(bash(project, command)), command
    for command in ["git merge --no-ff main", "git pull --ff-only", "git pull --rebase=false", "git pull --no-rebase"]:
        assert not blocked(bash(project, command)), command


def test_pull_with_rebase_config_is_blocked(project):
    """Kırmızı: depo ayarı `pull.rebase=true` iken düz `git pull` yeniden temellendirir; `--no-rebase` geçer."""
    git(project, "config", "pull.rebase", "true")
    assert blocked(bash(project, "git pull"))
    assert blocked(bash(project, "git pull origin main"))
    assert not blocked(bash(project, "git pull --no-rebase"))
    git(project, "config", "pull.rebase", "false")
    assert not blocked(bash(project, "git pull"))


def test_git_config_alias_and_pull_rebase_are_blocked(project):
    for command in ["git -c alias.r=rebase r main", "git -c Alias.x='!git rebase main' x", "git -c pull.rebase=true pull",
                    "git --config-env=alias.r=R r main", "git --config-env alias.r=R r", "git -C . -c pull.rebase=1 pull"]:
        assert blocked(bash(project, command)), command
    assert not blocked(bash(project, "git -c color.ui=never status"))


def test_wrappers_and_nested_shells_are_checked(project):
    """Kırmızı: sarıcı, iç içe kabuk ve ayırıcı biçimleri aynı kurallardan geçer."""
    for command in ["env git rebase main", "env -u X FOO=1 git rebase main", "env -S 'git rebase main'",
                    "command git rebase main", "time git rebase main", "time -p git rebase main",
                    "nohup git rebase main", "sudo -u root git rebase main", "echo main | xargs git rebase",
                    "echo main | xargs -n 1 git rebase", "timeout 10 git rebase main", "timeout -s KILL 5 git rebase main",
                    "nice git rebase main", "nice -n 5 git rebase main", "/usr/bin/env git rebase main",
                    "bash -c 'git rebase main'", "sh -lc 'cat infra/.env'", "zsh -c 'cd infra && grep -r x .'",
                    "bash -e -c \"env git push --force\"", "eval git rebase main", "eval 'git commit -m x'",
                    "{ git rebase main; }", "echo `git rebase main`", "echo $(git rebase main)",
                    'echo "$(cat infra/.env)"', 'X="`git rebase main`" true',
                    "bash -c \"bash -c 'git rebase main'\"", "sudo cat infra/.env", "timeout 5 cat infra/.env"]:
        assert blocked(bash(project, command)), command
    for command in ["env FOO=1 make up", "timeout 10 git status", "bash -c 'git status'", "sh script.sh",
                    "nice -n 5 make test", "echo '{ x }'", "xargs -n1 echo"]:
        assert not blocked(bash(project, command)), command


def test_amend_is_blocked(project):
    assert blocked(bash(project, "git commit --amend -F msg.txt"))
    assert not blocked(bash(project, "git commit -F msg.txt"))


def test_commit_without_message_file_is_blocked(project):
    for command in ['git commit -m "x"', "git commit", "git commit -am x", "git commit -F -", "git commit -C HEAD",
                    "git commit -F yok.txt", "cat > yeni.txt <<'EOF'\nx\nEOF\ngit commit -F yeni.txt"]:
        assert blocked(bash(project, command)), command
    for command in ["git commit -F msg.txt", "git commit --file=msg.txt -- backend", "git commit -qF msg.txt"]:
        assert not blocked(bash(project, command)), command


def test_commit_after_index_change_in_same_command_is_blocked(project, tmp_path):
    """Kırmızı: commit'ten önce aynı komutta index değişiyor; hook denetimi o anki index'i göremez."""
    (project / "yeni").write_text("x\n")
    for command in ["git add yeni && git commit -F msg.txt -- yeni", "git add backend && git commit -F msg.txt",
                    "git rm -q --cached infra/compose.yml; git commit -F msg.txt", "git mv a b && git commit -aF msg.txt",
                    "git stage yeni && git commit -F msg.txt"]:
        result = bash(project, command)
        assert blocked(result) and "ayrı komutla" in result.stderr, command
    assert calls(tmp_path) == []
    assert not blocked(bash(project, "git commit -F msg.txt && git add yeni"))           # commit'ten sonra: serbest


def test_commit_include_and_all_pass_changed_paths(project, tmp_path):
    """`-i` → `--include` iletilir; `-a` → değişen izlenen yollar `:(top)` ile kökten iletilir (alt dizinden de)."""
    assert not blocked(bash(project, "git commit -F msg.txt -i -- backend/a.py"))
    assert calls(tmp_path)[-1]["argv"][2:] == ["--include", "backend/a.py"]
    assert not blocked(bash(project, "git commit --include -F msg.txt backend"))
    assert calls(tmp_path)[-1]["argv"][2:] == ["--include", "backend"]
    (project / "infra" / "compose.yml").write_text("services: {a: {}}\n")
    assert not blocked(bash(project, "cd backend && git commit -aF ../msg.txt"))
    assert calls(tmp_path)[-1]["argv"][2:] == [":(top)infra/compose.yml"]


def test_commit_all_paths_are_root_relative_with_diff_relative(project, tmp_path):
    """Kırmızı örnek (TDK2): yerel `diff.relative=true` ile alt dizinden `-a`; sahte betiğe geçen yollar kök göreli
    (`:(top)<yol>`), cwd dışındaki dosya dahil."""
    (project / "backend" / "a.py").write_text("x = 1\n")
    git(project, "add", "backend/a.py")
    git(project, "commit", "-q", "-m", "a")
    (project / "backend" / "a.py").write_text("x = 2\n")
    (project / "infra" / "compose.yml").write_text("services: {b: {}}\n")
    git(project, "config", "diff.relative", "true")                         # yerel ayar (--global değil)
    assert not blocked(bash(project, "cd backend && git commit -aF ../msg.txt"))
    assert calls(tmp_path)[-1]["argv"][2:] == [":(top)backend/a.py", ":(top)infra/compose.yml"]


def test_hook_fails_closed_on_internal_error(project):
    """Kırmızı: bozuk girdi, beklenmeyen şekil, yok dizin → engellenir (çıkış 2), komut geçmez."""
    cases = [(mode, stdin) for mode in ("pre-bash", "pre-file")
             for stdin in ("{bozuk", "[]", '{"tool_name": "Bash", "tool_input": ["git", "rebase"]}',
                           '{"tool_name": "Read", "tool_input": "infra/.env"}', '{"tool_name": "Read"}')]
    for mode, stdin in [*cases, ("pre-bash", '{"tool_input": {"command": 5}}')]:
        result = raw(project, mode, stdin)
        assert result.returncode == 2 and "agent_hooks" in result.stderr, (mode, stdin)
    assert raw(project, "post-edit", "{bozuk").returncode == 0                            # bildirim kipi engellemez
    message = project / "msg.txt"
    result = bash(project, f"git -C {project / 'yok'} commit -F {message}")
    assert blocked(result) and "dizini yok" in result.stderr
    result = bash(project, "mkdir yeni-dizin && cd yeni-dizin && git commit -F ../msg.txt")
    assert blocked(result) and "dizini yok" in result.stderr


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


def test_old_branch_check_script_without_pending_falls_back(project, tmp_path):
    """Hedef dalın `tl_approval.py`'si `--pending` kipini tanımıyorsa hook'un yanındaki betik koşar."""
    other = make_repo(tmp_path / "eski-dal")
    (other / ".github" / "scripts" / "tl_approval.py").write_text("import sys\nsys.exit(1)\n")
    assert not blocked(bash(project, "git commit -F msg.txt", cwd=other))
    assert calls(tmp_path)[-1] == {"argv": ["--pending", str((other / "msg.txt").resolve())], "cwd": str(other.resolve())}
    (other / "kirmizi.txt").write_text("KIRMIZI\n")
    assert blocked(bash(project, "git commit -F kirmizi.txt", cwd=other))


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
