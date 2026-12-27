"""Ajan hook'ları (ADR-105 madde 8; ayar `.claude/settings.json`). Hook erken uyarıdır; bağlayıcı denetim CI'dadır.

    python3 .github/scripts/agent_hooks.py pre-file       # PreToolUse: Read | Grep | Glob | Edit | Write | NotebookEdit
    python3 .github/scripts/agent_hooks.py pre-bash       # PreToolUse: Bash
    python3 .github/scripts/agent_hooks.py post-edit      # PostToolUse: Edit | Write (yalnızca bildirir)
    python3 .github/scripts/agent_hooks.py subagent-stop  # SubagentStop

Girdi stdin'de JSON (Claude Code hook belgesi: `cwd`, `tool_name`, `tool_input`, `stop_hook_active`). Engelleme
PreToolUse'da çıkış kodu 2 + stderr; SubagentStop'ta `{"decision": "block", "reason": …}`; PostToolUse geri
bildirimi `hookSpecificOutput.additionalContext`.

Engellenenler:
- `.env` ve `.env.*` (`*.example` hariç) okuma / düzenleme; Bash'te `.env` dosyasını (ya da onu kapsayan glob'u) argüman
  alan komut. İçerik okumayanlar geçer: değer basmayan `grep -c` sayımı (backend-gates › Sık hatalar), `test`, `[`,
  `ls`, `echo`, `git check-ignore` (bunlarda yalnızca yönlendirme hedefi denetlenir).
- `infra`'da özyinelemeli arama: Grep / Glob'da `path` `infra` (ya da altı; tek dosya değil) ise `glob` `.env`'i
  dışlamadıkça; Bash'te `grep -r` (hedef `infra`, altı ya da `infra`'yı içeren dizin) ve `rg` (hedef `infra` ya da
  altı), `--exclude` / `--include` `.env`'i dışlamadıkça. `git grep` engellenmez.
- `git push --force` (`-f`, `--force-with-lease`, `+refspec` dahil), `git rebase` (`git pull --rebase` ve `pull.rebase`
  ayarlı düz `git pull` dahil), `git -c alias.*=` / `-c pull.rebase=`, `git commit --amend`, `-F <dosya>` dışı
  `git commit`, `tl_approval.py --pending`'den geçmeyen `git commit`, aynı komutta önce index'i değiştiren
  (`git add` / `rm` / `mv`) `git commit`.
- Alt ajan bitince `tl_approval.py origin/main HEAD` sıfır dönmezse bir kez (`stop_hook_active` doğruysa geçer).
- pre-* kiplerinde iç hata (bozuk girdi, yok dizin, zaman aşımı): engellenir (fail-closed).

Git işlemleri komuttaki `git -C <yol>` ya da önceki `cd <yol>` hedefinde, yoksa girdideki `cwd`'de koşar. Sarıcılar
(`env`, `sudo`, `timeout` …) soyulur; `sh -c` / `eval` metni aynı kurallarla denetlenir. Komut ayrıştırma
`hook_shell.py`'de. Yalnızca standart kütüphane.
"""
import json
import logging
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

from hook_shell import (
    git_call,
    grep_targets,
    inline_script,
    parse_commit,
    redirect_targets,
    resolve,
    segments,
    substitutions,
    unwrap,
    words,
)

log = logging.getLogger("hisar.hooks")         # yapılandırmasız: hata stderr'e (logging.lastResort)
BLOCK = 2                                     # PreToolUse: çıkış kodu 2 engeller, stderr ajana gider
ENV_NAME = re.compile(r"^\.env(\..+)?$")
ENV_SAMPLES = (".env", ".env.local", ".env.production")   # dışlama denetiminde örnek adlar
CHECK_SCRIPT = Path(".github") / "scripts" / "tl_approval.py"
POST_EDIT_BUDGET = 2.5                        # saniye; düzenleme sonrası denetimin toplam süresi
GIT_TIMEOUT = 25
GIT = ("git", "--no-literal-pathspecs", "-c", "diff.relative=false")   # tl_approval.GIT ile aynı: ortamdan bağımsız
GLOB_CHARS = re.compile(r"[*?\[]")
NAME_ONLY = {"test", "[", "[[", "ls", "echo"}    # `.env` adını alır, içeriği okumaz (yalnızca yönlendirme denetlenir)
INDEX_CHANGING = {"add", "rm", "mv", "stage"}
MAX_NESTING = 5


class BlockedError(Exception):
    """Engellenen işlem; ileti ajana gider."""


# --- Ortak ---------------------------------------------------------------------------------------------------------
def is_env_file(path: str) -> bool:
    name = os.path.basename(path.rstrip("/"))
    return bool(ENV_NAME.match(name)) and not name.endswith(".example")


def env_excluded(includes: list[str], excludes: list[str]) -> bool:
    """Süzgeçler `.env` adlarının hepsini dışarıda bırakıyor mu (içerme listesi eşleşmiyor ya da dışlama eşleşiyor)."""
    def out(name: str) -> bool:
        if any(fnmatch(name, pattern.rsplit("/", 1)[-1]) for pattern in excludes):
            return True
        return bool(includes) and not any(fnmatch(name, pattern.rsplit("/", 1)[-1]) for pattern in includes)
    return all(out(name) for name in ENV_SAMPLES)


def repo_root(where: Path) -> Path | None:
    start = where if where.is_dir() else where.parent
    try:
        result = subprocess.run(["git", "-C", str(start), "rev-parse", "--show-toplevel"], capture_output=True,
                                text=True, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return Path(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else None


def in_infra(target: Path) -> bool:
    """Hedef deponun `infra` dizini ya da altı mı."""
    root = repo_root(target) if target.exists() else None
    if root is None:
        return "infra" in target.parts
    try:
        relative = target.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return bool(relative.parts) and relative.parts[0] == "infra"


def check_script(where: Path, needs: str | None = None) -> Path:
    """Hedef deponun `tl_approval.py`'si (dalın kuralı); yoksa ya da gereken kipi (`needs`, ör. `"--pending"`)
    tanımıyorsa (eski dal) bu betiğin yanındaki."""
    root = repo_root(where)
    script = root / CHECK_SCRIPT if root is not None else None
    if script is not None and script.is_file() and (needs is None or f'"{needs}"' in script.read_text("utf-8")):
        return script
    return Path(__file__).resolve().parent / "tl_approval.py"


def tool_input(data: dict) -> dict:
    """PreToolUse girdisinin `tool_input`'u; sözlük değilse hata (engellenir)."""
    args = data.get("tool_input")
    if not isinstance(args, dict):
        raise TypeError("tool_input sözlük değil")
    return args


# --- pre-file ------------------------------------------------------------------------------------------------------
def pre_file(data: dict) -> None:
    tool, args = data.get("tool_name", ""), tool_input(data)
    cwd = Path(data.get("cwd") or os.getcwd())
    for key in ("file_path", "notebook_path", "path"):
        value = args.get(key)
        if isinstance(value, str) and is_env_file(value):
            raise BlockedError(f"{tool}: `.env` dosyası okunmaz / düzenlenmez ({value}); sır kasadan, anahtar varlığı "
                          "değer okumadan (`grep -c \"^AD=\"`) denetlenir")
    if tool not in ("Grep", "Glob"):
        return
    target = cwd / args["path"] if isinstance(args.get("path"), str) else cwd
    if target.is_file():
        return                                          # tek dosya (`.env` değil, yukarıda denetlendi)
    globs = [args["glob"]] if tool == "Grep" and isinstance(args.get("glob"), str) else []
    if tool == "Glob" and isinstance(args.get("pattern"), str):
        globs = [args["pattern"]]
    if tool == "Grep" and globs and not env_excluded(globs, []):
        raise BlockedError(f"Grep: `glob` `.env` dosyalarını kapsıyor ({globs[0]})")
    if in_infra(target) and not (args.get("type") or (globs and env_excluded(globs, []))):
        raise BlockedError(f"{tool}: `infra`'da özyinelemeli arama `.env`'i de tarar; `glob` ile `.env`'i dışla "
                      "(ör. `*.yml`) ya da Bash'te `git grep` kullan")


# --- pre-bash ------------------------------------------------------------------------------------------------------
def is_env_word(token: str) -> bool:
    """`.env` dosyası ya da onu kapsayan glob (kabukta `*` / `?` baştaki noktayla eşleşmez: desen `.` ile başlamalı)."""
    if is_env_file(token):
        return True
    name = os.path.basename(token.rstrip("/"))
    globbed = bool(GLOB_CHARS.search(name)) and name.startswith(".")
    return globbed and any(fnmatch(sample, name) for sample in ENV_SAMPLES)


def check_env_tokens(segment: list[str], cmd: list[str]) -> None:
    counting = bool(cmd) and cmd[0] == "grep" and any(t in ("-c", "--count") or re.match(r"^-[a-zA-Z]*c[a-zA-Z]*$", t)
                                                     for t in cmd[1:])
    names_only = bool(cmd) and (cmd[0] in NAME_ONLY or cmd[:2] == ["git", "check-ignore"])
    for token in redirect_targets(segment) if counting or names_only else segment:
        if token.startswith(("-", ":")) or not is_env_word(token):
            continue
        raise BlockedError(f"Bash: `.env` dosyası komuta verilmez ({token}); sır basılmaz, anahtar varlığı "
                           "`grep -c \"^AD=\" .env` ile değer okumadan denetlenir")


def check_recursive_grep(cmd: list[str], cwd: Path) -> None:
    tool = os.path.basename(cmd[0]) if cmd else ""
    if tool not in ("grep", "egrep", "fgrep", "rg"):
        return
    args = cmd[1:]
    if tool != "rg" and not any(t in ("-r", "-R", "--recursive", "--dereference-recursive")
                                or re.match(r"^-[a-zA-Z]*[rR][a-zA-Z]*$", t) for t in args):
        return
    targets, includes, excludes, explicit = grep_targets(args)
    if not explicit and targets:
        targets = targets[1:]                                  # ilk konumsal argüman desen
    if env_excluded(includes, excludes):
        return
    for target in [resolve(cwd, t) for t in targets] or [cwd]:
        if target.is_file():
            continue
        if in_infra(target) or (tool != "rg" and (target / "infra").is_dir()):
            raise BlockedError(f"Bash: `infra`'da özyinelemeli {tool} `.env`'i de tarar ({target}); `git grep` kullan "
                               "ya da `--exclude=.env*` ver")


def check_push(args: list[str]) -> None:
    for token in args:
        if token.startswith("--force") or token == "-f" or re.match(r"^-[a-zA-Z]*f[a-zA-Z]*$", token):
            raise BlockedError(f"Bash: `git push {token}` engellenir; denetimli dalda geçmiş yeniden yazılmaz")
        if token.startswith("+"):
            raise BlockedError(f"Bash: `git push {token}` (+refspec) zorla itmedir; engellenir")


def _git_lines(args: list[str], where: Path) -> list[str]:
    """Git çıktısının satırları; `GIT` öneki (`tl_approval.py` ile aynı): pathspec ortamı, `diff.relative` karışmaz."""
    result = subprocess.run([*GIT, *args], cwd=where, capture_output=True, text=True, timeout=GIT_TIMEOUT, check=True)
    return [line for line in result.stdout.split("\0" if "-z" in args else "\n") if line]


def check_commit(args: list[str], where: Path, *, index_changed: bool) -> None:
    commit = parse_commit(args)
    if "amend" in commit.flags:
        raise BlockedError("Bash: `git commit --amend` engellenir; düzeltme yeni commit'tir")
    if "message" in commit.flags or not commit.message or commit.message == "-":
        raise BlockedError("Bash: `git commit` yalnızca `-F <ileti dosyası>` ile (`-m` / `-c` / `-C` değil); ileti "
                           "trailer denetiminden (`tl_approval.py --pending`) geçmeli")
    if index_changed:
        raise BlockedError("Bash: aynı komutta commit'ten önce index değişiyor (`git add` / `rm` / `mv`); denetim "
                           "index'i commit anındaki hâliyle göremez — commit'i ayrı komutla at")
    if not where.is_dir():
        raise BlockedError(f"Bash: commit dizini yok ({where}); dizini önce oluştur, commit'i ayrı komutla at")
    message_path = resolve(where, commit.message)
    if not message_path.is_file():
        raise BlockedError(f"Bash: ileti dosyası yok ({message_path}); dosyayı önce yaz, commit'i ayrı komutla at")
    paths, include = commit.paths, "include" in commit.flags and bool(commit.paths)
    try:
        if "all" in commit.flags and not paths:          # -a: değişen izlenen yollar (kökten, `:(top)` yol belirteci)
            paths = [f":(top){name}" for name in _git_lines(["diff", "--name-only", "-z", "HEAD"], where)]
        script = check_script(where, "--include" if include else "--pending")
        result = subprocess.run([sys.executable, str(script), "--pending", str(message_path),
                                 *(["--include"] if include else []), *paths],
                                cwd=where, capture_output=True, text=True, timeout=GIT_TIMEOUT)
    except subprocess.TimeoutExpired as expired:
        raise BlockedError(f"Bash: trailer denetimi {GIT_TIMEOUT} sn'de bitmedi; commit engellendi") from expired
    if result.returncode != 0:
        raise BlockedError("Bash: trailer denetimi (`tl_approval.py --pending`) geçmedi:\n"
                           f"{result.stdout}{result.stderr}")


def rebases_on_pull(args: list[str], where: Path) -> bool:
    """`git pull` yeniden temellendirir mi: `-r` / `--rebase[=…]` ya da (açıkça kapatılmadıkça) `pull.rebase` ayarı."""
    if any(t in ("--no-rebase", "--rebase=false") for t in args):
        return False
    if any(t in ("-r", "--rebase") or t.startswith("--rebase=") for t in args):
        return True
    configured = subprocess.run(["git", "config", "--get", "pull.rebase"], cwd=where, capture_output=True, text=True,
                                timeout=GIT_TIMEOUT).stdout.strip().lower()
    return configured not in ("", "false")


def check_git(cmd: list[str], shell: "Shell") -> None:
    call = git_call(cmd, shell.cwd)
    if call is None:
        return
    for config in call.configs:
        key = config.partition("=")[0].lower()
        if key.startswith("alias.") or key == "pull.rebase":
            raise BlockedError(f"Bash: `git -c {config}` engellenir (takma ad ya da pull.rebase ile kural atlatılır)")
    if call.sub == "push":
        check_push(call.args)
    elif call.sub == "rebase" or (call.sub == "pull" and rebases_on_pull(call.args, call.where)):
        raise BlockedError("Bash: `git rebase` engellenir; main'e yetiştirme trailer'lı merge commit'iyle")
    elif call.sub == "commit":
        check_commit(call.args, call.where, index_changed=shell.index_changed)
    elif call.sub in INDEX_CHANGING:
        shell.index_changed = True


@dataclass
class Shell:
    """Komut boyunca taşınan durum: çalışma dizini ve commit'ten önce index değişti mi."""
    cwd: Path
    index_changed: bool = False


def check_command(command: str, shell: Shell, depth: int = 0) -> None:
    if depth > MAX_NESTING:
        raise BlockedError("Bash: iç içe kabuk metni çok derin; komutu sadeleştir")
    for segment in segments(command):
        for inner in (text for token in segment for text in substitutions(token)):
            check_command(inner, shell, depth + 1)
        cmd, chdir = unwrap(words(segment))
        check_env_tokens(segment, cmd)
        if not cmd:
            continue
        if cmd[0] == "cd":
            shell.cwd = resolve(shell.cwd, cmd[1]) if len(cmd) > 1 else Path.home()
            continue
        if (script := inline_script(cmd)) is not None:
            outer = shell.cwd
            check_command(script, shell, depth + 1)
            shell.cwd = outer
            continue
        outer = shell.cwd
        shell.cwd = resolve(outer, chdir) if chdir else outer
        check_recursive_grep(cmd, shell.cwd)
        check_git(cmd, shell)
        shell.cwd = outer


def pre_bash(data: dict) -> None:
    command = tool_input(data).get("command", "")
    if not isinstance(command, str):
        raise TypeError("tool_input.command metin değil")
    check_command(command, Shell(Path(data.get("cwd") or os.getcwd())))


# --- post-edit (yalnızca bildirir) ---------------------------------------------------------------------------------
def _run_quick(command: list[str], cwd: Path, deadline: float) -> str | None:
    remaining = deadline - time.monotonic()
    if remaining <= 0 or not Path(command[0]).exists():
        return None
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=remaining)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (result.stdout + result.stderr).strip() if result.returncode != 0 else None


def post_edit(data: dict) -> str | None:
    path = (data.get("tool_input") or {}).get("file_path") or ""
    target = Path(path)
    root = repo_root(target) if path and target.exists() else None
    if root is None:
        return None
    deadline, notes = time.monotonic() + POST_EDIT_BUDGET, []
    if target.suffix == ".py":
        ruff = root / "backend" / ".venv" / "bin" / "ruff"
        notes.append(_run_quick([str(ruff), "check", "--force-exclude", "--config",
                                 str(root / "backend" / "pyproject.toml"), str(target)], root, deadline))
    elif target.suffix in (".ts", ".tsx"):
        bins = root / "frontend" / "node_modules" / ".bin"
        notes.append(_run_quick([str(bins / "prettier"), "--check", str(target)], root / "frontend", deadline))
        notes.append(_run_quick([str(bins / "eslint"), str(target)], root / "frontend", deadline))
    found = [note for note in notes if note]
    return "\n".join(found) if found else None


# --- subagent-stop -------------------------------------------------------------------------------------------------
def subagent_stop(data: dict) -> str | None:
    if data.get("stop_hook_active"):
        return None                                       # bir kez engellendi; ikinci kez durdurmaz
    cwd = Path(data.get("cwd") or os.getcwd())
    if subprocess.run(["git", "rev-parse", "--verify", "--quiet", "origin/main"], cwd=cwd,
                      capture_output=True).returncode != 0:
        return None
    result = subprocess.run([sys.executable, str(check_script(cwd)), "origin/main", "HEAD"], cwd=cwd,
                            capture_output=True, text=True, timeout=GIT_TIMEOUT)
    if result.returncode == 0:
        return None
    return f"`tl_approval.py origin/main HEAD` sıfır dönmedi; commit'leri düzelt:\n{result.stdout}{result.stderr}"


def main(mode: str) -> int:
    if mode in ("pre-file", "pre-bash"):
        try:
            data = json.load(sys.stdin)
            (pre_file if mode == "pre-file" else pre_bash)(data)
        except BlockedError as blocked:
            print(str(blocked), file=sys.stderr)
            return BLOCK
        except Exception as error:                     # iç hata: engellenir (fail-closed), neden ve iz ajana gider
            log.exception("agent_hooks: iç hata (%s): %s", type(error).__name__, error)
            return BLOCK
        return 0
    try:
        data = json.load(sys.stdin)
    except ValueError:
        print("agent_hooks: hook girdisi JSON değil", file=sys.stderr)
        return 0
    if mode == "post-edit" and (note := post_edit(data)):
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}},
                         ensure_ascii=False))
    if mode == "subagent-stop" and (reason := subagent_stop(data)):
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
