"""REST bağlantısının uçlarını sonradan değiştirme (ADR-051 eki, ARC): bir ad, bir anlam.

Ucun anlamı yöntem, yol ve sınıftır; yazan uçta ayrıca parametre ve gövde. Anlam değişince uç yeni ad alır; bırakılan ad
o bağlantıda bir daha verilmez. Böylece eski ada verilmiş onay, otomatik izin ve kural yeni anlamı çalıştıramaz. Saf.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from hisar_core.digest import canonical_digest
from modules.connections.contract import McpTool, OperationKind, RuleOutcome, RuleResult, ToolRule
from modules.connections.domain.api_tools import Operation, manual_operation, mcp_tool, without_samples
from modules.connections.domain.mcp import schema_tokens

TOOL_NAME_MAX = 64            # göç 0044 CHECK; modele giden `bağlantı__araç` adı da bu uzunlukta kesilir
MOVED_EFFECTS = ("deny", "approve", "second")


def visible_name(slug: str, name: str) -> str:
    """Modelin gördüğü ad (harness `tool_setup` ile aynı kesme)."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", f"{slug}__{name}")[:TOOL_NAME_MAX]


def unique_name(base: str, slug: str, living: Iterable[str], retired: Iterable[str] = ()) -> str:
    """Bağlantının yaşayan ve bırakılmış adlarından, modelin gördüğü kesilmiş hâlinde de farklı ad. Çakışırsa `_2`,
    `_3` … eklenir; ek kesilmesin diye gövde kısaltılır."""
    gone = set(retired)
    taken = {*living, *gone}
    visible = {visible_name(slug, n) for n in taken}
    if base not in taken and visible_name(slug, base) not in visible:
        return base
    stem = base
    if (m := re.fullmatch(r"(.+)_\d+", base)) and m[1] in gone:       # ad_2 → ad_3, ad_2_2 değil
        stem = m[1]
    room = min(TOOL_NAME_MAX, TOOL_NAME_MAX - len(slug) - 2)
    n = 2
    while True:
        suffix = f"_{n}"
        name = stem[:room - len(suffix)].rstrip("_") + suffix
        if name not in taken and visible_name(slug, name) not in visible:
            return name
        n += 1


def distinct_names(ops: Sequence[Operation], slug: str) -> list[Operation]:
    """Bağlantı açılırken: modele giden adı kesilince çakışan uçlar ayrı ad alır."""
    out: list[Operation] = []
    for op in ops:
        out.append(replace(op, name=unique_name(op.name, slug, [o.name for o in out])))
    return out


def edited(current: Operation, raw: dict[str, Any]) -> Operation:
    """Formdan gelen yeni hâl, ad değişmeden. Sınıf verilmediyse ve yöntem aynıysa eski sınıf kalır (sessizce
    genişlemez)."""
    kind = raw.get("kind")
    if kind is None and str(raw.get("method") or "").lower() == current.method:
        kind = current.kind
    return manual_operation({**raw, "kind": kind, "name": current.name}, current)


def _inputs(op: Operation) -> str:
    """Girdinin karşılaştırılan biçimi: açıklama ve örnek yok, parametre sırası önemsiz."""
    params = sorted((p.name, p.location, p.required, canonical_digest(p.schema)) for p in op.params)
    return canonical_digest({"params": params, "body": without_samples(op.body) if op.body is not None else None,
                             "body_required": op.body is not None and op.body_required})


def same_inputs(old: Operation, new: Operation) -> bool:
    return _inputs(old) == _inputs(new)


def same_meaning(old: Operation, new: Operation) -> bool:
    if (old.method, old.path, old.kind) != (new.method, new.path, new.kind):
        return False
    return old.kind == OperationKind.READ or same_inputs(old, new)


def same_request(old: Operation, new: Operation) -> bool:
    """Son denetimin sonucu yeni tanım için de geçerli mi (açıklama ve örnek etkilemez)."""
    return (old.method, old.path) == (new.method, new.path) and same_inputs(old, new)


def as_tools(ops: Iterable[Operation]) -> list[McpTool]:
    """Uçlar → araç listesi: köprünün MCP listesiyle aynı alanlar, ağ çağrısı olmadan."""
    out: list[McpTool] = []
    for op in ops:
        tool = mcp_tool(op)
        out.append(McpTool(op.name, tool["annotations"]["title"], op.description[:500],
                           read_only=op.kind == OperationKind.READ, destructive=op.kind == OperationKind.DESTRUCTIVE,
                           schema_tokens=schema_tokens(tool["inputSchema"], op.description),
                           input_schema=tool["inputSchema"]))
    return out


def label(op: Operation) -> str:
    """Onay özetinde işlem: ad tek başına ne yaptığını söylemez."""
    return f"{op.name} ({op.method.upper()} {op.path})"


@dataclass(frozen=True)
class RuleChange:
    result: RuleResult
    rule: ToolRule | None          # yazılacak yeni hâl; None: kural olduğu gibi kalır


def rule_changes(rules: Iterable[ToolRule], slug: str, old: str, new: str | None) -> list[RuleChange]:
    """Adı bırakılan uca bağlı kurallar. `deny` / `approve` / `second` yeni ada taşınır (yalnızca araç adı değişir),
    `auto` kapanır, `allow` taşınmaz: istisna yeni anlama kendiliğinden geçmez. `*` kuralına dokunulmaz. `new` None:
    uç silindi."""
    out: list[RuleChange] = []
    for r in rules:
        if r.connection != slug or r.tool != old or r.id is None:
            continue
        outcome, changed = RuleOutcome.UNMATCHED, None
        if r.effect == "auto" and r.enabled:
            outcome, changed = RuleOutcome.DISABLED, replace(r, enabled=False)
        elif new is not None and r.effect in MOVED_EFFECTS:
            outcome, changed = RuleOutcome.MOVED, replace(r, tool=new)
        out.append(RuleChange(RuleResult(r.id, r.name, r.effect, outcome), changed))
    return out
