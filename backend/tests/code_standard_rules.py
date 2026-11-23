"""Backend kod standardı kuralları S2–S12 (ANAYASA §4.2 › Kod standardı, ADR-094; DZ2 B2).

Her kural kök dizini (backend) parametre alır ve `Counter[(grup, öğe)]` döner; grup çoğunlukla dosya yolu, öğe
kapsayan tanımın adı + değer (satır numarasından bağımsız). Testler bunu `baselines/<kural>.json` ile tam eşitlikle
karşılaştırır ve geçici dizinde ihlalli örnekle kırmızıyı ölçer (`tests/test_code_standard.py`).
"""
from __future__ import annotations

import ast
import hashlib
import io
import re
import tokenize
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

Found = Counter[tuple[str, str]]
CODE_DIRS = ("hisar_core", "modules", "apps", "scripts")


def code_files(root: Path, dirs=CODE_DIRS) -> Iterator[tuple[str, ast.Module]]:
    for d in dirs:
        for f in sorted((root / d).rglob("*.py")):
            if "__pycache__" not in f.parts:
                yield f.relative_to(root).as_posix(), ast.parse(f.read_text(encoding="utf-8"))


def walk(tree: ast.AST) -> Iterator[tuple[ast.AST, str, ast.AST | None]]:
    """(düğüm, kapsayan nitelikli ad ya da `<module>`, üst düğüm)."""
    def visit(node: ast.AST, scope: list[str]) -> Iterator[tuple[ast.AST, str, ast.AST | None]]:
        for child in ast.iter_child_nodes(node):
            yield child, ".".join(scope) or "<module>", node
            inner = [*scope, child.name] if isinstance(
                child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) else scope
            yield from visit(child, inner)
    yield from visit(tree, [])


def _str(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


ARITHMETIC = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)


def _num(node: ast.AST | None) -> bool:
    """Sayı değişmezi ya da yalnızca sayılardan kurulan sabit ifade (`-1`, `2 * 60`, `0.5 + 1`)."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):
        return _num(node.operand)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ARITHMETIC):
        return _num(node.left) and _num(node.right)
    return isinstance(node, ast.Constant) and isinstance(node.value, int | float) and not isinstance(node.value, bool)


def _call_name(node: ast.Call) -> str | None:
    return node.func.id if isinstance(node.func, ast.Name) else \
        node.func.attr if isinstance(node.func, ast.Attribute) else None


def _ref(node: ast.AST | None) -> str | None:
    return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else None


def module_constants(tree: ast.Module) -> Iterator[tuple[str, ast.AST]]:
    """Modül düzeyi atamalar (çoklu hedef ve demet açma dahil): (ad, değer düğümü)."""
    for node in tree.body:
        targets, value = ([node.target], node.value) if isinstance(node, ast.AnnAssign) else \
            (node.targets, node.value) if isinstance(node, ast.Assign) else ([], None)
        for t in targets:
            if isinstance(t, ast.Name) and value is not None:
                yield t.id, value
            elif isinstance(t, ast.Tuple) and isinstance(value, ast.Tuple) and len(t.elts) == len(value.elts):
                yield from ((e.id, v) for e, v in zip(t.elts, value.elts, strict=True) if isinstance(e, ast.Name))


# --- S2: süreçler arası adlar -----------------------------------------------------------------------------------------
# Rol → (çağrı adı, konum) ve anahtar argümanları. Değer ast.Constant olamaz; (rol, değer) depoda tek atamada.
S2_POSITIONAL = {"launch": {0: "dbos-app"}, "Queue": {0: "queue"},
                 "Job": {0: "dbos-app", 1: "queue", 2: "workflow"},
                 "Subscription": {1: "dbos-app", 2: "queue", 3: "workflow"}}
S2_KEYWORDS = {"application_name": "dbos-app", "app": "dbos-app", "queue_name": "queue", "queue": "queue",
               "workflow_name": "workflow", "workflow": "workflow", "client_id": "keycloak-client"}
S2_KEYWORD_CALLS = {"app": {"Job", "Subscription"}, "queue": {"Job", "Subscription"},
                    "workflow": {"Job", "Subscription"}}


def _s2_args(node: ast.Call) -> Iterator[tuple[str, ast.AST]]:
    name = _call_name(node)
    for i, role in S2_POSITIONAL.get(name or "", {}).items():
        if i < len(node.args):
            yield role, node.args[i]
    for kw in node.keywords:
        role = S2_KEYWORDS.get(kw.arg or "")
        if role and (kw.arg not in S2_KEYWORD_CALLS or name in S2_KEYWORD_CALLS[kw.arg]):
            yield role, kw.value
    if name == "workflow" and isinstance(node.func, ast.Attribute) and _ref(node.func.value) == "DBOS":
        yield from (("workflow", kw.value) for kw in node.keywords if kw.arg == "name")
    if name == "Queue":
        yield from (("queue", kw.value) for kw in node.keywords if kw.arg == "name")


def _s2_repeated(used: dict[str, set[str]], definitions: dict[str, list[tuple[str, str]]]) -> Found:
    """Rolde kullanılan sabitin (rol, değer) çiftini birden çok yerde tanımlayanlar."""
    sites: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
    for name, roles in used.items():
        for (rel, text), role in ((d, r) for d in definitions.get(name, ()) for r in roles):
            sites[(role, text)].add((rel, name))
    return Counter({(rel, f"{name} [{role}] {text!r} (tek atama değil)"): 1
                    for (role, text), where in sites.items() if len(where) > 1 for rel, name in where})


def s2_cross_process_names(root: Path) -> Found:
    found: Found = Counter()
    used: dict[str, set[str]] = defaultdict(set)              # sabit adı → rolleri
    definitions: dict[str, list[tuple[str, str]]] = defaultdict(list)   # sabit adı → (dosya, değer)
    for rel, tree in code_files(root):
        for name, value in module_constants(tree):
            if (text := _str(value)) is not None:
                definitions[name].append((rel, text))
        calls = ((node, scope) for node, scope, _ in walk(tree) if isinstance(node, ast.Call))
        for (role, arg), scope in ((ra, scope) for node, scope in calls for ra in _s2_args(node)):
            if (text := _str(arg)) is not None:
                found[(rel, f"{scope} [{role}] {text!r}")] += 1
            elif (ref := _ref(arg)) is not None:
                used[ref].add(role)
    return found + _s2_repeated(used, definitions)


# --- S3: x-hisar-* başlıkları -----------------------------------------------------------------------------------------
HISAR_HEADER = re.compile(r"x-hisar-[a-z0-9-]+", re.IGNORECASE)


def s3_hisar_headers(root: Path) -> Found:
    found: Found = Counter()
    core: dict[str, list[str]] = defaultdict(list)
    for rel, tree in code_files(root):
        for node, scope, _ in walk(tree):
            text = _str(node)
            if text is None or not HISAR_HEADER.fullmatch(text):
                continue
            if rel.startswith("hisar_core/"):
                core[text.lower()].append(rel)
            else:
                found[(rel, f"{scope} {text!r}")] += 1
    for name, where in core.items():
        if len(where) > 1:
            for rel in where:
                found[(rel, f"{name!r} (birden çok tanım)")] += 1
    return found


# --- S4: hata kataloğu ------------------------------------------------------------------------------------------------
ERROR_CODE = re.compile(r"[a-z][a-z0-9_]+")
DOC_HTTP_HEADER = re.compile(r"^\|\s*(?:Hata kodu|Kod)\s*\|\s*HTTP\s*\|", re.IGNORECASE)
DOC_ROW = re.compile(r"^\|\s*`([a-z0-9_]+)`\s*\|([^|]*)\|")
DOC_EXCLUDED_HEADING = "### Belge durumu kodları (HTTP yanıtı değil)"


def _error_tuple(value: ast.AST) -> tuple[str, int | None] | None:
    if not (isinstance(value, ast.Tuple) and len(value.elts) >= 2):
        return None
    code, status = _str(value.elts[0]), value.elts[1]
    if code is None or not ERROR_CODE.fullmatch(code):
        return None
    if isinstance(status, ast.Constant) and isinstance(status.value, int) and not isinstance(status.value, bool):
        return code, status.value
    return None


# Paylaşılan kod kataloğu ve aktarım işlevi (DZ4 adım 2, ADR-095): katalog `SHARED` (kod → (durum, ileti)) kodu
# tanımlar; `relay(durum, gövde, yedek, allow)` çağrısındaki izin tablosu (modül düzeyi kod → durum sözlüğü) iç
# servisten gelen kodlara durum verir. Aktarım işlevinin kendi gövdesi (kod tablodan) dinamik sayılmaz.
CATALOG = ("hisar_core/errors.py", "SHARED")
RELAY = ("hisar_core/errors.py", "relay")
HTTP_STATUS = range(100, 600)


def _enum_values(tree: ast.Module) -> dict[str, str]:
    """`class X(StrEnum): A = "a"` → {"X.A": "a"}."""
    out = {}
    for cls in (n for n in tree.body if isinstance(n, ast.ClassDef)):
        for item in cls.body:
            if isinstance(item, ast.Assign) and len(item.targets) == 1 and isinstance(item.targets[0], ast.Name) \
                    and (text := _str(item.value)) is not None:
                out[f"{cls.name}.{item.targets[0].id}"] = text
    return out


def _dict_value(value: ast.AST) -> ast.AST:
    """`MappingProxyType({...})` gibi tek argümanlı sarmalayıcının içindeki sözlük."""
    return value.args[0] if isinstance(value, ast.Call) and len(value.args) == 1 else value


def _status_table(value: ast.AST, enums: dict[str, str]) -> dict[str, int]:
    """Kod → durum sözlüğü: değer sayı (izin tablosu) ya da (sayı, ileti) demeti (katalog)."""
    value = _dict_value(value)
    if not isinstance(value, ast.Dict):
        return {}
    out = {}
    for key, item in zip(value.keys, value.values, strict=True):
        code = _str(key) if not isinstance(key, ast.Attribute) else enums.get(ast.unparse(key))
        status = item.elts[0] if isinstance(item, ast.Tuple) and item.elts else item
        if code is not None and isinstance(status, ast.Constant) and type(status.value) is int \
                and status.value in HTTP_STATUS:
            out[code] = status.value
    return out


def _relay_tables(tree: ast.Module) -> set[str]:
    """`relay(..., allow=X)` ya da dördüncü konumsal argümanı ad olan çağrılardaki izin tablolarının adları."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _call_name(node) == "relay":
            arg = node.args[3] if len(node.args) > 3 else next((k.value for k in node.keywords if k.arg == "allow"), None)
            if isinstance(arg, ast.Name):
                names.add(arg.id)
    return names


def _declared(rel: str, tree: ast.Module) -> Iterator[tuple[str, int, bool]]:
    """Katalog ve aktarım izin tablolarındaki (kod, durum, katalog mu)."""
    enums, tables = _enum_values(tree), _relay_tables(tree)
    for name, value in module_constants(tree):
        if name in tables or (rel, name) == CATALOG:
            yield from ((code, status, (rel, name) == CATALOG)
                        for code, status in _status_table(value, enums).items())


def code_errors(root: Path) -> tuple[dict[str, set[int]], dict[str, set[str]], Found]:
    """(kod → HTTP durumları, kod → sabit tanımlayan dosyalar, dinamik kodlu `AppError` çağrıları). Katalog ve
    aktarım izin tabloları da sayılır (kod tanımı ve durumu)."""
    files = list(code_files(root))
    constants: dict[str, tuple[str, int | None]] = {}
    defined: dict[str, set[str]] = defaultdict(set)
    statuses: dict[str, set[int]] = defaultdict(set)
    for rel, tree in files:
        for name, value in module_constants(tree):
            if (pair := _error_tuple(value)) is not None:
                constants[name] = pair
                defined[pair[0]].add(rel)
                if pair[1] is not None:
                    statuses[pair[0]].add(pair[1])
        for code, status, catalog in _declared(rel, tree):
            statuses[code].add(status)
            if catalog:
                defined[code].add(rel)
    dynamic: Found = Counter()
    for rel, scope, node in _app_error_calls(files):
        first = node.args[0]
        if isinstance(first, ast.Starred) and _ref(first.value) in constants:
            continue
        code = _str(first)
        if code is None or not ERROR_CODE.fullmatch(code):
            dynamic[(rel, scope)] += 1
            continue
        second = node.args[1] if len(node.args) > 1 else next(
            (k.value for k in node.keywords if k.arg == "status"), None)
        if isinstance(second, ast.Constant) and isinstance(second.value, int):
            statuses[code].add(second.value)
    return statuses, defined, dynamic


def _app_error_calls(files: list[tuple[str, ast.Module]]) -> Iterator[tuple[str, str, ast.Call]]:
    """`AppError(...)` çağrıları (aktarım işlevinin kendi gövdesi hariç)."""
    for rel, tree in files:
        for node, scope, _ in walk(tree):
            if isinstance(node, ast.Call) and _call_name(node) == "AppError" and node.args and (rel, scope) != RELAY:
                yield rel, scope, node


def doc_errors(doc: Path) -> tuple[dict[str, set[int]], Found]:
    """docs/03 HTTP sütunlu tablolar: kod → durumlar; belge sorunları (sayı olmayan hücre, iki tabloda geçen kod)."""
    statuses: dict[str, set[int]] = defaultdict(set)
    tables: dict[str, int] = Counter()
    problems: Found = Counter()
    in_table, excluded, table = False, False, 0
    for line in doc.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            excluded = line.strip() == DOC_EXCLUDED_HEADING
        if DOC_HTTP_HEADER.match(line) and not excluded:
            in_table, table = True, table + 1
            continue
        if not line.startswith("|"):
            in_table = False
            continue
        if in_table and (m := DOC_ROW.match(line)):
            code, cell = m.groups()
            numbers = {int(n) for n in re.findall(r"\b[1-5]\d\d\b", cell)}
            if not numbers:
                problems[(code, f"HTTP hücresi sayı değil: {cell.strip()!r}")] += 1
            statuses[code] |= numbers
            tables[code] += 1
    for code, count in tables.items():
        if count > 1:
            problems[(code, f"{count} tabloda")] += 1
    return statuses, problems


def s4_error_catalog(root: Path, doc: Path) -> dict[str, Found]:
    statuses, defined, dynamic = code_errors(root)
    documented, doc_problems = doc_errors(doc)
    one_status: Found = Counter({(c, f"HTTP {s}"): 1 for c, ss in statuses.items() if len(ss) > 1 for s in ss})
    mismatch: Found = Counter({(c, f"kod {sorted(ss)} ≠ docs/03 {sorted(documented[c])}"): 1
                               for c, ss in statuses.items() if documented.get(c) and ss != documented[c]})
    one_file: Found = Counter({(c, rel): 1 for c, where in defined.items() if len(where) > 1 for rel in where})
    return {"s4_one_status": one_status, "s4_docs": mismatch + doc_problems, "s4_one_file": one_file,
            "s4_dynamic": dynamic}


# --- S5: aynı (ad, değer) sabiti tek dosyada --------------------------------------------------------------------------
CONSTANT_NAME = re.compile(r"_?[A-Z][A-Z0-9_]*")
S5_VALUE_MAX = 80


def s5_duplicate_constants(root: Path) -> Found:
    where: dict[tuple[str, str], set[str]] = defaultdict(set)
    for rel, tree in code_files(root):
        for name, value in module_constants(tree):
            if not CONSTANT_NAME.fullmatch(name):
                continue
            try:
                literal = ast.literal_eval(value)
            except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
                continue
            text = repr(literal)
            if len(text) > S5_VALUE_MAX:          # uzun değer (ör. OpenAPI parçası) özetle anahtarlanır
                text = f"<{hashlib.sha1(text.encode()).hexdigest()[:12]}>"
            where[(name, text)].add(rel)
    return Counter({(rel, f"{name} = {value}"): 1 for (name, value), files in where.items() if len(files) > 1
                    for rel in files})


# --- S6: değer kümesi alanları çıplak str değil -----------------------------------------------------------------------
VALUE_SET_FIELD = re.compile(r"status|state|kind|mode|level|target|channel|outcome|identity_mode")


def _bare_str(annotation: ast.AST) -> bool:
    if isinstance(annotation, ast.Name):
        return annotation.id == "str"
    if isinstance(annotation, ast.BinOp) and isinstance(annotation.op, ast.BitOr):
        sides = [annotation.left, annotation.right]
        return any(_bare_str(s) for s in sides) and all(
            _bare_str(s) or (isinstance(s, ast.Constant) and s.value is None) for s in sides)
    if isinstance(annotation, ast.Subscript) and _ref(annotation.value) == "Optional":
        return _bare_str(annotation.slice)
    return _str(annotation) in ("str", "str | None")


def _is_dataclass(cls: ast.ClassDef) -> bool:
    return any(_ref(d.func if isinstance(d, ast.Call) else d) == "dataclass" for d in cls.decorator_list)


def _s6_scope(rel: str) -> str | None:
    parts = rel.split("/")
    if parts[0] == "modules" and len(parts) > 2 and parts[2] in ("contract", "contract.py", "domain"):
        return "dataclass"
    if "api" in parts[:3] and "schemas" in parts[-1] and parts[0] in ("apps", "modules"):
        return "schema"
    return None


def s6_value_set_fields(root: Path) -> Found:
    found: Found = Counter()
    for rel, tree in code_files(root, ("modules", "apps")):
        kind = _s6_scope(rel)
        if kind is None:
            continue
        for node, _, _ in walk(tree):
            if not isinstance(node, ast.ClassDef) or (kind == "dataclass" and not _is_dataclass(node)):
                continue
            for item in node.body:
                if (isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)
                        and VALUE_SET_FIELD.fullmatch(item.target.id) and _bare_str(item.annotation)):
                    found[(rel, f"{node.name}.{item.target.id}")] += 1
    return found


# --- S7: kopya blok ---------------------------------------------------------------------------------------------------
S7_WINDOW = 6
S7_MIN_PLACES = 3


def _normalized_lines(source: str) -> list[str]:
    """Yorum, boş satır ve import atılır; boşluk sıkıştırılır."""
    comments = {(t.start[0], t.start[1]) for t in tokenize.generate_tokens(io.StringIO(source).readline)
                if t.type == tokenize.COMMENT}
    out = []
    for i, line in enumerate(source.splitlines(), 1):
        cut = min((col for row, col in comments if row == i), default=len(line))
        text = " ".join(line[:cut].split())
        if text and not re.match(r"(?:from\s+\S+\s+)?import\s", text):
            out.append(text)
    return out


def s7_duplicate_blocks(root: Path) -> Found:
    places: dict[str, list[str]] = defaultdict(list)
    for d in CODE_DIRS:
        for f in sorted((root / d).rglob("*.py")):
            lines = _normalized_lines(f.read_text(encoding="utf-8"))
            for i in range(len(lines) - S7_WINDOW + 1):
                digest = hashlib.sha1("\n".join(lines[i:i + S7_WINDOW]).encode()).hexdigest()[:12]
                places[digest].append(f.relative_to(root).as_posix())
    return Counter((rel, f"blok {digest}") for digest, where in places.items() if len(where) >= S7_MIN_PLACES
                   for rel in where)


# --- S8: işletim sayıları adlı ----------------------------------------------------------------------------------------
OPERATIONAL_KWARGS = frozenset({"timeout", "max_retries", "retries", "ttl", "ex", "px", "interval", "delay",
                                "backoff", "poll_interval"})


def s8_operational_numbers(root: Path) -> Found:
    found: Found = Counter()
    for rel, tree in code_files(root):
        for node, scope, _ in walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg in OPERATIONAL_KWARGS and _num(kw.value):
                        found[(rel, f"{scope} {kw.arg}={ast.unparse(kw.value)}")] += 1
    return found


# --- S9: ortam değişkeni yalnızca ayar katmanında ---------------------------------------------------------------------
ENV_ALLOWED = ("hisar_core/config.py", "hisar_core/vault.py", "scripts/")


def s9_environment(root: Path) -> Found:
    found: Found = Counter()
    for rel, tree in code_files(root):
        if rel.startswith(ENV_ALLOWED):
            continue
        aliases = {"os"} | {a.asname for n in ast.walk(tree) if isinstance(n, ast.Import)
                            for a in n.names if a.name == "os" and a.asname}       # `import os as o`
        for node, scope, _ in walk(tree):
            hit = None
            if isinstance(node, ast.Attribute) and _ref(node.value) in aliases and node.attr in ("environ", "getenv"):
                hit = f"os.{node.attr}"
            elif isinstance(node, ast.ImportFrom) and node.module == "os":
                hit = next((f"os.{a.name}" for a in node.names if a.name in ("environ", "getenv")), None)
            if hit:
                found[(rel, f"{scope} {hit}")] += 1
    return found


# --- S10: portal şemalarında elle eşleme (dosya anahtarlı) ------------------------------------------------------------
def s10_manual_mapping(root: Path) -> Found:
    found: Found = Counter()
    for rel, tree in code_files(root, ("apps/portal_api/api",)):
        for node, _, _ in walk(tree):
            if (isinstance(node, ast.keyword) and isinstance(node.value, ast.Attribute)
                    and node.arg == node.value.attr):
                found[(rel, "x=v.x")] += 1
    return found


# --- S11: adaptör adı -------------------------------------------------------------------------------------------------
def s11_adapter_names(root: Path) -> Found:
    found: Found = Counter()
    for rel, tree in code_files(root, ("modules", "apps")):
        parts = rel.split("/")
        if "adapters" not in parts[:3] or parts[-1] == "__init__.py":
            continue
        prefix = parts[-1].split("_")[0].removesuffix(".py")
        for node in tree.body:
            if not isinstance(node, ast.ClassDef) or node.name.startswith("_"):
                continue
            if re.match(r"Db[A-Z]", node.name):
                found[(rel, f"{node.name} (Db öneki)")] += 1
            elif not node.name.lower().startswith(prefix.lower()):
                found[(rel, f"{node.name} (dosya öneki {prefix!r})")] += 1
    return found


# --- S12: hız sınırı RateBucket ile -----------------------------------------------------------------------------------
# Kova `RateBucket` ifadesi ya da bir kovanın `key(...)` çağrısı (DZ4 adım 6, K4: kovalar sahibin sözleşmesinde adlı
# `RateBucket` sabiti; tipi tests/test_rate_buckets.py denetler); pencere sayı değişmezi değil (`KOVA.window_s`).
def _bucket_ok(bucket: ast.AST) -> bool:
    if isinstance(bucket, ast.Call) and isinstance(bucket.func, ast.Attribute) and bucket.func.attr == "key":
        return True
    target = bucket.func if isinstance(bucket, ast.Call) else bucket
    owner = target.value if isinstance(target, ast.Attribute) else target
    return _ref(owner) == "RateBucket"


def s12_rate_limits(root: Path) -> Found:
    found: Found = Counter()
    for rel, tree in code_files(root):
        for node, scope, _ in walk(tree):
            if not (isinstance(node, ast.Call) and _call_name(node) == "hit"):
                continue
            bucket = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "bucket"), None)
            if bucket is None:
                continue
            if not _bucket_ok(bucket):
                found[(rel, f"{scope} kova RateBucket değil")] += 1
            window = node.args[2] if len(node.args) > 2 else next(
                (k.value for k in node.keywords if k.arg == "window_s"), None)
            if window is not None and _num(window):
                found[(rel, f"{scope} pencere sayı değişmezi")] += 1
    return found


# --- Saat dilimi değişmezi yalnızca ayar tanımında (TL kararı, DZ2 C2; boşaltan DZ3 adım 5) ---------------------------
TZ_ALLOWED = ("hisar_core/config.py",)
TZ_LITERAL = re.compile(r"\bEurope/Istanbul\b|AT TIME ZONE\s+'[^']*'")


def _docstrings(tree: ast.AST) -> set[ast.AST]:
    out = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and _str(body[0].value) is not None:
            out.add(body[0].value)
    return out


def timezone_literals(root: Path) -> Found:
    """`Europe/Istanbul`, `AT TIME ZONE '…'` ve `ZoneInfo("…")` değişmezi; belge metni (docstring, `description=`)
    sayılmaz."""
    found: Found = Counter()
    for rel, tree in code_files(root):
        if rel.startswith(TZ_ALLOWED):
            continue
        docs = _docstrings(tree)
        skip = docs | {n.value for n in ast.walk(tree) if isinstance(n, ast.keyword) and n.arg == "description"}
        for node, scope, _ in walk(tree):
            if isinstance(node, ast.Call) and _call_name(node) == "ZoneInfo" and node.args and _str(node.args[0]):
                found[(rel, f"{scope} ZoneInfo({node.args[0].value!r})")] += 1
                skip.add(node.args[0])
            elif (text := _str(node)) is not None and node not in skip:
                found.update((rel, f"{scope} {m.group(0)!r}") for m in TZ_LITERAL.finditer(text))
    return found
