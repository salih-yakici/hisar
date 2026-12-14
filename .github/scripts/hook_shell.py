"""Kabuk komutu ayrıştırma (ajan hook'ları, `agent_hooks.py`): heredoc gövdesi, basit komut (segment), sözcük ve
git / grep argümanları. Yalnızca ayrıştırır, karar vermez. Yalnızca standart kütüphane.
"""
import os
import re
import shlex
from pathlib import Path

SEPARATORS = {";", "&", "&&", "|", "||", "(", ")", "|&", ";;"}
REDIRECTS = {"<", ">", ">>", "<<", "<<<", ">&", "<&", "&>", "&>>", ">|"}
HEREDOC = re.compile(r"(?<!<)<<-?(?!<)\s*(['\"]?)([A-Za-z_][\w-]*)\1")
GREP_VALUED = set("efmABCdD")
GIT_GLOBAL_VALUED = {"-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}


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
