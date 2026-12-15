"""Kabuk komutu ayrıştırma (ajan hook'ları, `agent_hooks.py`): heredoc gövdesi, basit komut (segment), sözcük,
sarıcı (`env`, `sudo`, `timeout` …), iç içe kabuk metni (`sh -c`, `eval`) ve git / grep argümanları. Yalnızca
ayrıştırır, karar vermez. Yalnızca standart kütüphane.
"""
import os
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path

SEPARATORS = {";", "&", "&&", "|", "||", "(", ")", "|&", ";;", "{", "}", "`"}
REDIRECTS = {"<", ">", ">>", "<<", "<<<", ">&", "<&", "&>", "&>>", ">|"}
HEREDOC = re.compile(r"(?<!<)<<-?(?!<)\s*(['\"]?)([A-Za-z_][\w-]*)\1")
GREP_VALUED = set("efmABCdD")
GIT_GLOBAL_VALUED = {"-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*=")
SUBSTITUTION = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
# Sarıcı → değer alan seçenekleri; sarıcıdan sonraki ilk seçenek dışı sözcük asıl komuttur (`timeout`'ta süreden sonra)
WRAPPERS = {
    "env": {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"},
    "command": set(), "nohup": set(), "exec": {"-a"},
    "time": {"-o", "-f", "--output", "--format"},
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U", "-T", "--user", "--group", "--host", "--prompt",
             "--chdir", "--close-from", "--role", "--type", "--other-user", "--command-timeout"},
    "xargs": {"-I", "-L", "-n", "-P", "-s", "-d", "-E", "-a", "--arg-file", "--delimiter", "--max-args",
              "--max-procs", "--max-chars", "--max-lines", "--replace", "--eof"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "nice": {"-n", "--adjustment"},
}
COMMIT_VALUED = set("FmcCt")
COMMIT_VALUED_LONG = {"--file", "--message", "--reuse-message", "--reedit-message", "--template", "--author",
                      "--date", "--cleanup", "--fixup", "--squash", "--trailer", "--pathspec-from-file"}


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
    """Komutu basit komutlara böler (`;`, `&&`, `||`, `|`, `{ }`, ters tırnak, satır sonu)."""
    text = strip_heredocs(command).replace("\n", " ; ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>`")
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
        if not out and ASSIGNMENT.match(token):
            continue
        out.append(token)
    return out


def redirect_targets(segment: list[str]) -> list[str]:
    """Yönlendirme hedefleri (`> dosya`, `< dosya`)."""
    return [segment[i + 1] for i, token in enumerate(segment[:-1]) if token in REDIRECTS]


def unwrap(cmd: list[str]) -> tuple[list[str], str | None]:
    """Sarıcıları (`env`, `command`, `time`, `nohup`, `sudo`, `xargs`, `timeout N`, `nice`, `exec`) soyar →
    (asıl komut, `env -C` / `sudo -D` dizini)."""
    chdir = None
    while cmd and os.path.basename(cmd[0]) in WRAPPERS:
        name, valued, i, duration = os.path.basename(cmd[0]), WRAPPERS[os.path.basename(cmd[0])], 1, False
        while i < len(cmd):
            token = cmd[i]
            option, eq, value = token.partition("=")
            if token == "--":
                i += 1
                break
            if token in valued or (token.startswith("--") and option in valued):
                value = value if eq else (cmd[i + 1] if i + 1 < len(cmd) else "")
                i += 1 if eq else 2
                if option in ("-S", "--split-string"):
                    cmd, i = cmd[:i] + shlex.split(value) + cmd[i:], i
                elif option in ("-C", "--chdir", "-D"):
                    chdir = value
            elif (token.startswith("-") and len(token) > 1) or (name in ("env", "sudo") and ASSIGNMENT.match(token)):
                i += 1
            elif name == "timeout" and not duration:
                duration, i = True, i + 1
            else:
                break
        cmd = cmd[i:]
    return cmd, chdir


def inline_script(cmd: list[str]) -> str | None:
    """`sh|bash|zsh -c <metin>` ve `eval <metin>` → iç komut metni; değilse None."""
    if not cmd:
        return None
    name = os.path.basename(cmd[0])
    if name == "eval":
        return " ".join(cmd[1:])
    if name not in SHELLS:
        return None
    has_c, i = False, 1
    while i < len(cmd):
        token = cmd[i]
        if token in ("-o", "+o", "-O", "+O"):
            i += 2
            continue
        if token.startswith(("-", "+")) and len(token) > 1 and not token.startswith("--"):
            has_c = has_c or "c" in token[1:]
        elif not token.startswith("--"):
            return token if has_c else None
        i += 1
    return None


def substitutions(token: str) -> list[str]:
    """Tırnak içinde kalmış komut yerine koymaları (`"$(…)"`, `` "`…`" ``) → iç komut metinleri."""
    return [inner or ticked for inner, ticked in SUBSTITUTION.findall(token)]


def resolve(base: Path, path: str) -> Path:
    return (base / os.path.expanduser(path)).resolve() if path else base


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


@dataclass(frozen=True)
class GitCall:
    """`git [-C yol] [-c ad=değer] … <alt komut> <argümanlar>`."""
    where: Path
    sub: str
    args: list[str]
    configs: list[str] = field(default_factory=list)       # `-c` / `--config-env` değerleri (`ad=değer`)


def git_call(cmd: list[str], cwd: Path) -> GitCall | None:
    if not cmd or os.path.basename(cmd[0]) != "git":
        return None
    i, where, configs = 1, cwd, []
    while i < len(cmd) and cmd[i].startswith("-"):
        token = cmd[i]
        following = cmd[i + 1] if i + 1 < len(cmd) else ""
        if token == "-C" and following:
            where, i = resolve(where, following), i + 2
        elif token.startswith("--config-env="):
            configs, i = [*configs, token.partition("=")[2]], i + 1
        elif token in ("-c", "--config-env"):
            configs, i = [*configs, following], i + 2
        elif token in GIT_GLOBAL_VALUED:
            i += 2
        else:
            i += 1
    return GitCall(where, cmd[i], cmd[i + 1:], configs) if i < len(cmd) else None


@dataclass
class CommitArgs:
    """`git commit` argümanları: ileti dosyası (`-F`), yollar ve bayraklar (`all`, `include`, `amend`, `message`)."""
    message: str | None = None
    paths: list[str] = field(default_factory=list)
    flags: set[str] = field(default_factory=set)


def _commit_long(token: str, following: str | None, out: CommitArgs) -> bool:
    """Uzun seçenek; sonraki argüman değer olarak tüketildiyse True."""
    name, eq, value = token.partition("=")
    flag = {"--amend": "amend", "--all": "all", "--include": "include", "--message": "message",
            "--reuse-message": "message", "--reedit-message": "message"}.get(name)
    if flag:
        out.flags.add(flag)
    consumed = name in COMMIT_VALUED_LONG and not eq
    if name == "--file":
        out.message = (following or "") if consumed else value
    return consumed


def _commit_short(token: str, following: str | None, out: CommitArgs) -> bool:
    """Kısa seçenek öbeği (`-aF`, `-Fileti`); sonraki argüman tüketildiyse True."""
    letters = token[1:]
    for position, letter in enumerate(letters):
        out.flags |= {"a": {"all"}, "i": {"include"}}.get(letter, set())
        if letter in "mcC":
            out.flags.add("message")
        if letter in COMMIT_VALUED:
            value, consumed = letters[position + 1:], False
            if not value:
                value, consumed = following or "", True
            if letter == "F":
                out.message = value
            return consumed
    return False


def parse_commit(args: list[str]) -> CommitArgs:
    out, i = CommitArgs(), 0
    while i < len(args):
        token, following = args[i], (args[i + 1] if i + 1 < len(args) else None)
        if token == "--":
            out.paths.extend(args[i + 1:])
            break
        if token.startswith("-") and len(token) > 1:
            handler = _commit_long if token.startswith("--") else _commit_short
            i += int(handler(token, following, out))
        else:
            out.paths.append(token)
        i += 1
    return out
