"""Ajan hook'ları (ADR-105 madde 8; ayar `.claude/settings.json`). Hook erken uyarıdır; bağlayıcı denetim CI'dadır.

    python3 .github/scripts/agent_hooks.py pre-file       # PreToolUse: Read | Grep | Glob | Edit | Write | NotebookEdit
    python3 .github/scripts/agent_hooks.py pre-bash       # PreToolUse: Bash
    python3 .github/scripts/agent_hooks.py post-edit      # PostToolUse: Edit | Write (yalnızca bildirir)
    python3 .github/scripts/agent_hooks.py subagent-stop  # SubagentStop

Girdi stdin'de JSON (Claude Code hook belgesi: `cwd`, `tool_name`, `tool_input`, `stop_hook_active`). Engelleme
PreToolUse'da çıkış kodu 2 + stderr; SubagentStop'ta `{"decision": "block", "reason": …}`; PostToolUse geri
bildirimi `hookSpecificOutput.additionalContext`.

Engellenenler:
- `.env` ve `.env.*` (`*.example` hariç) okuma / düzenleme; Bash'te `.env` dosyasını argüman alan komut (değer basmayan
  `grep -c` sayımı hariç, devops rol dosyası).
- `infra`'da özyinelemeli arama: Grep / Glob'da `path` `infra` (ya da altı) ise `glob` `.env`'i dışlamadıkça;
  Bash'te `grep -r` (hedef `infra`, altı ya da `infra`'yı içeren dizin) ve `rg` (hedef `infra` ya da altı),
  `--exclude` / `--include` `.env`'i dışlamadıkça. `git grep` engellenmez.
- `git push --force` (`-f`, `--force-with-lease`, `+refspec` dahil), `git rebase` (`git pull --rebase` dahil),
  `git commit --amend`, `-F <dosya>` dışı `git commit`, `tl_approval.py --pending`'den geçmeyen `git commit`.
- Alt ajan bitince `tl_approval.py origin/main HEAD` sıfır dönmezse bir kez (`stop_hook_active` doğruysa geçer).

Git işlemleri komuttaki `git -C <yol>` ya da önceki `cd <yol>` hedefinde, yoksa girdideki `cwd`'de koşar.
Yalnızca standart kütüphane.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import time
from fnmatch import fnmatch
from pathlib import Path

BLOCK = 2                                     # PreToolUse: çıkış kodu 2 engeller, stderr ajana gider
ENV_NAME = re.compile(r"^\.env(\..+)?$")
ENV_SAMPLES = (".env", ".env.local", ".env.production")   # dışlama denetiminde örnek adlar
SEPARATORS = {";", "&", "&&", "|", "||", "(", ")", "|&", ";;"}
REDIRECTS = {"<", ">", ">>", "<<", "<<<", ">&", "<&", "&>", "&>>", ">|"}
HEREDOC = re.compile(r"(?<!<)<<-?(?!<)\s*(['\"]?)([A-Za-z_][\w-]*)\1")
CHECK_SCRIPT = Path(".github") / "scripts" / "tl_approval.py"
POST_EDIT_BUDGET = 2.5                        # saniye; düzenleme sonrası denetimin toplam süresi
GIT_TIMEOUT = 25
GREP_VALUED = set("efmABCdD")
COMMIT_VALUED = set("FmcCt")
COMMIT_VALUED_LONG = {"--file", "--message", "--reuse-message", "--reedit-message", "--template", "--author",
                      "--date", "--cleanup", "--fixup", "--squash", "--trailer", "--pathspec-from-file"}
GIT_GLOBAL_VALUED = {"-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}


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


def check_script(where: Path) -> Path:
    """Hedef deponun `tl_approval.py`'si (dalın kuralı); yoksa bu betiğin yanındaki."""
    root = repo_root(where)
    if root is not None and (root / CHECK_SCRIPT).is_file():
        return root / CHECK_SCRIPT
    return Path(__file__).resolve().parent / "tl_approval.py"


# --- pre-file ------------------------------------------------------------------------------------------------------
def pre_file(data: dict) -> None:
    tool, args = data.get("tool_name", ""), data.get("tool_input") or {}
    cwd = Path(data.get("cwd") or os.getcwd())
    for key in ("file_path", "notebook_path", "path"):
        value = args.get(key)
        if isinstance(value, str) and is_env_file(value):
            raise BlockedError(f"{tool}: `.env` dosyası okunmaz / düzenlenmez ({value}); sır kasadan, anahtar varlığı "
                          "değer okumadan (`grep -c \"^AD=\"`) denetlenir")
    if tool not in ("Grep", "Glob"):
        return
    target = cwd / args["path"] if isinstance(args.get("path"), str) else cwd
    globs = [args["glob"]] if tool == "Grep" and isinstance(args.get("glob"), str) else []
    if tool == "Glob" and isinstance(args.get("pattern"), str):
        globs = [args["pattern"]]
    if tool == "Grep" and globs and not env_excluded(globs, []):
        raise BlockedError(f"Grep: `glob` `.env` dosyalarını kapsıyor ({globs[0]})")
    if in_infra(target) and not (args.get("type") or (globs and env_excluded(globs, []))):
        raise BlockedError(f"{tool}: `infra`'da özyinelemeli arama `.env`'i de tarar; `glob` ile `.env`'i dışla "
                      "(ör. `*.yml`) ya da Bash'te `git grep` kullan")


# --- pre-bash: ayrıştırma ------------------------------------------------------------------------------------------
def strip_heredocs(command: str) -> str:
    """Heredoc gövdelerini çıkarır (gövdedeki metin komut değildir)."""
    lines, out, pending = command.split("\n"), [], []
    for line in lines:
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
            continue
        out.append(line)
        pending.extend(match.group(2) for match in HEREDOC.finditer(line))
    return "\n".join(out)


def segments(command: str) -> list[list[str]]:
    """Komutu basit komutlara böler (`;`, `&&`, `||`, `|`, satır sonu)."""
    text = strip_heredocs(command).replace("\n", " ; ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>")
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:                                  # kapanmamış tırnak: kaba bölme
        tokens = re.split(r"\s+", text)
    result, current = [], []
    for token in tokens:
        if token in SEPARATORS:
            if current:
                result.append(current)
            current = []
        else:
            current.append(token)
    if current:
        result.append(current)
    return result


def words(segment: list[str]) -> list[str]:
    """Baştaki `AD=değer` atamaları ve yönlendirmeler (hedefleriyle) çıkmış sözcükler."""
    out, skip = [], False
    for token in segment:
        if skip:
            skip = False
            continue
        if token in REDIRECTS:
            skip = True
            continue
        if not out and re.match(r"^[A-Za-z_]\w*=", token):
            continue
        out.append(token)
    return out


def resolve(base: Path, path: str) -> Path:
    return (base / os.path.expanduser(path)).resolve() if path else base


# --- pre-bash: kurallar --------------------------------------------------------------------------------------------
def check_env_tokens(segment: list[str], cmd: list[str]) -> None:
    counting = bool(cmd) and cmd[0] == "grep" and any(t in ("-c", "--count") or re.match(r"^-[a-zA-Z]*c[a-zA-Z]*$", t)
                                                     for t in cmd[1:])
    for token in segment:
        if token.startswith(("-", ":")) or not is_env_file(token):
            continue
        if counting:
            continue
        raise BlockedError(f"Bash: `.env` dosyası komuta verilmez ({token}); sır basılmaz, anahtar varlığı "
                      "`grep -c \"^AD=\" .env` ile değer okumadan denetlenir")


def grep_targets(args: list[str]) -> tuple[list[str], list[str], list[str], bool]:
    """grep / rg argümanları → (hedefler, içerme, dışlama, desen ayrı verildi mi)."""
    targets, includes, excludes, explicit = [], [], [], False
    i = 0
    while i < len(args):
        token = args[i]
        if token == "--":
            targets.extend(args[i + 1:])
            break
        if token.startswith("--"):
            name, _, value = token.partition("=")
            if name in ("--include", "--glob", "-g") and value:
                (excludes if value.startswith("!") else includes).append(value.lstrip("!"))
            elif name in ("--exclude", "--exclude-dir") and value:
                excludes.append(value)
            elif name in ("--regexp", "--file"):
                explicit = True
                i += 0 if value else 1
        elif token.startswith("-") and len(token) > 1:
            if token[1:2] == "g" and token != "-g":
                (excludes if token[2:].startswith("!") else includes).append(token[2:].lstrip("!"))
            elif token == "-g" and i + 1 < len(args):
                value = args[i + 1]
                (excludes if value.startswith("!") else includes).append(value.lstrip("!"))
                i += 1
            else:
                letters = token[1:]
                for position, letter in enumerate(letters):
                    if letter in GREP_VALUED:
                        explicit = explicit or letter in "ef"
                        i += 1 if position == len(letters) - 1 else 0
                        break
        else:
            targets.append(token)
        i += 1
    return targets, includes, excludes, explicit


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


def git_call(cmd: list[str], cwd: Path) -> tuple[Path, str, list[str]] | None:
    """`git [-C yol] … <alt komut> <argümanlar>` → (hedef dizin, alt komut, argümanlar)."""
    if not cmd or os.path.basename(cmd[0]) != "git":
        return None
    i, where = 1, cwd
    while i < len(cmd) and cmd[i].startswith("-"):
        token = cmd[i]
        if token == "-C" and i + 1 < len(cmd):
            where, i = resolve(where, cmd[i + 1]), i + 2
        elif token in GIT_GLOBAL_VALUED:
            i += 2
        else:
            i += 1
    return (where, cmd[i], cmd[i + 1:]) if i < len(cmd) else None


def check_push(args: list[str]) -> None:
    for token in args:
        if token.startswith("--force") or token == "-f" or re.match(r"^-[a-zA-Z]*f[a-zA-Z]*$", token):
            raise BlockedError(f"Bash: `git push {token}` engellenir; denetimli dalda geçmiş yeniden yazılmaz")
        if token.startswith("+"):
            raise BlockedError(f"Bash: `git push {token}` (+refspec) zorla itmedir; engellenir")


NOT_F = "Bash: commit iletisi yalnızca `-F <dosya>` ile verilir (`-m` / `-c` / `-C` değil)"


def _commit_long(token: str, following: str | None) -> tuple[str | None, bool, bool]:
    """Uzun seçenek → (`--file` değeri, sonraki argüman değer olarak tüketildi mi, `--all` mı)."""
    name, eq, value = token.partition("=")
    if name == "--amend":
        raise BlockedError("Bash: `git commit --amend` engellenir; düzeltme yeni commit'tir")
    if name in ("--message", "--reuse-message", "--reedit-message"):
        raise BlockedError(NOT_F)
    consumed = name in COMMIT_VALUED_LONG and not eq
    if consumed:
        value = following or ""
    return (value if name == "--file" else None), consumed, name == "--all"


def _commit_short(token: str, following: str | None) -> tuple[str | None, bool, bool]:
    """Kısa seçenek öbeği (`-aF`, `-Fileti`) → (`-F` değeri, sonraki argüman tüketildi mi, `-a` var mı)."""
    letters, every = token[1:], False
    for position, letter in enumerate(letters):
        every = every or letter == "a"
        if letter in "mcC":
            raise BlockedError(NOT_F)
        if letter in COMMIT_VALUED:
            value, consumed = letters[position + 1:], False
            if not value:
                value, consumed = following or "", True
            return (value if letter == "F" else None), consumed, every
    return None, False, every


def parse_commit(args: list[str]) -> tuple[str | None, list[str], bool]:
    """`git commit` argümanları → (ileti dosyası, yollar, `-a`). `-F` dışı ileti kaynağı ya da `--amend` engellenir."""
    message, paths, every, i = None, [], False, 0
    while i < len(args):
        token, following = args[i], (args[i + 1] if i + 1 < len(args) else None)
        if token == "--":
            paths.extend(args[i + 1:])
            break
        if token.startswith("-") and len(token) > 1:
            handler = _commit_long if token.startswith("--") else _commit_short
            value, consumed, all_flag = handler(token, following)
            message, every, i = value or message, every or all_flag, i + int(consumed)
        else:
            paths.append(token)
        i += 1
    return message, paths, every


def check_commit(args: list[str], where: Path) -> None:
    message, paths, every = parse_commit(args)
    if not message or message == "-":
        raise BlockedError("Bash: `git commit` yalnızca `-F <ileti dosyası>` ile; ileti trailer denetiminden "
                      "(`tl_approval.py --pending`) geçmeli")
    message_path = resolve(where, message)
    if not message_path.is_file():
        raise BlockedError(f"Bash: ileti dosyası yok ({message_path}); dosyayı önce yaz, commit'i ayrı komutla at")
    if every and not paths:
        changed = subprocess.run(["git", "diff", "--name-only", "HEAD"], cwd=where, capture_output=True, text=True,
                                 timeout=GIT_TIMEOUT)
        paths = changed.stdout.split()
    result = subprocess.run([sys.executable, str(check_script(where)), "--pending", str(message_path), *paths],
                            cwd=where, capture_output=True, text=True, timeout=GIT_TIMEOUT)
    if result.returncode != 0:
        raise BlockedError("Bash: trailer denetimi (`tl_approval.py --pending`) geçmedi:\n"
                           f"{result.stdout}{result.stderr}")


def check_git(cmd: list[str], cwd: Path) -> None:
    call = git_call(cmd, cwd)
    if call is None:
        return
    where, sub, args = call
    if sub == "push":
        check_push(args)
    elif sub == "rebase" or (sub == "pull" and any(t in ("-r", "--rebase") or t.startswith("--rebase=")
                                                  and t != "--rebase=false" for t in args)):
        raise BlockedError("Bash: `git rebase` engellenir; main'e yetiştirme trailer'lı merge commit'iyle")
    elif sub == "commit":
        check_commit(args, where)


def pre_bash(data: dict) -> None:
    command = (data.get("tool_input") or {}).get("command") or ""
    cwd = Path(data.get("cwd") or os.getcwd())
    for segment in segments(command):
        cmd = words(segment)
        check_env_tokens(segment, cmd)
        if cmd[:1] == ["cd"]:
            cwd = resolve(cwd, cmd[1]) if len(cmd) > 1 else Path.home()
            continue
        check_recursive_grep(cmd, cwd)
        check_git(cmd, cwd)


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
    try:
        data = json.load(sys.stdin)
    except ValueError:
        print("agent_hooks: hook girdisi JSON değil", file=sys.stderr)
        return BLOCK if mode.startswith("pre-") else 0
    if mode in ("pre-file", "pre-bash"):
        try:
            (pre_file if mode == "pre-file" else pre_bash)(data)
        except BlockedError as blocked:
            print(str(blocked), file=sys.stderr)
            return BLOCK
        return 0
    if mode == "post-edit" and (note := post_edit(data)):
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}},
                         ensure_ascii=False))
    if mode == "subagent-stop" and (reason := subagent_stop(data)):
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
