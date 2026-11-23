"""Backend kod standardı S2–S12 ve saat dilimi (ANAYASA §4.2 › Kod standardı, §15.32; ADR-094; DZ2 B2).

Kurallar `tests/code_standard_rules.py`'de; her biri bugünkü ihlalleri `baselines/<kural>.json` tabanında tutar ve
tam eşitlikle denetlenir (yeni ihlal ve tabandan silinmemiş giderilmiş ihlal kırmızı). Boşaltan adımlar §15.32'de.
Her kural geçici dizinde ihlalli bir örnekle kırmızıyı da ölçer.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from tests import code_standard_rules as rules
from tests.baseline import assert_baseline

BACKEND = Path(__file__).resolve().parents[1]
DOC = BACKEND.parent / "docs" / "03-api-sozlesmesi.md"

RULES = {
    "s2_cross_process_names": rules.s2_cross_process_names,
    "s3_hisar_headers": rules.s3_hisar_headers,
    "s5_duplicate_constants": rules.s5_duplicate_constants,
    "s6_value_set_fields": rules.s6_value_set_fields,
    "s7_duplicate_blocks": rules.s7_duplicate_blocks,
    "s8_operational_numbers": rules.s8_operational_numbers,
    "s9_environment": rules.s9_environment,
    "s10_manual_mapping": rules.s10_manual_mapping,
    "s11_adapter_names": rules.s11_adapter_names,
    "s12_rate_limits": rules.s12_rate_limits,
    "timezone_literals": rules.timezone_literals,
}


@pytest.mark.parametrize("name", sorted(RULES))
def test_rule_equals_its_baseline(name):
    assert_baseline(name, RULES[name](BACKEND))


@pytest.mark.parametrize("name", ["s4_one_status", "s4_docs", "s4_one_file", "s4_dynamic"])
def test_error_catalog_equals_its_baseline(name):
    assert_baseline(name, rules.s4_error_catalog(BACKEND, DOC)[name])


# --- Kırmızı örnekler (geçici dizinde) ------------------------------------------------------------------------------

def _tree(root: Path, files: dict[str, str]) -> Path:
    for rel, body in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body, encoding="utf-8")
    return root


def test_s2_catches_literal_and_repeated_names(tmp_path):
    root = _tree(tmp_path, {
        "modules/a/contract.py": 'A_APP, A_QUEUE = "hisar-x", "q"\n',
        "modules/b/contract.py": 'B_APP = "hisar-x"\n',
        "apps/p/main.py": ("async def run():\n    await launch(A_APP, e, [Queue(A_QUEUE)])\n"
                           "    Job(B_APP, 'lit-queue', W, 'id')\n"
                           "@DBOS.workflow(name='m.flow')\nasync def flow(): ...\n"
                           "def kc():\n    return Client(client_id='hisar-portal')\n"),
    })
    assert rules.s2_cross_process_names(root) == Counter({
        ("apps/p/main.py", "run [queue] 'lit-queue'"): 1,
        ("apps/p/main.py", "flow [workflow] 'm.flow'"): 1,      # dekoratör tanımın kapsamında
        ("apps/p/main.py", "kc [keycloak-client] 'hisar-portal'"): 1,
        ("modules/a/contract.py", "A_APP [dbos-app] 'hisar-x' (tek atama değil)"): 1,
        ("modules/b/contract.py", "B_APP [dbos-app] 'hisar-x' (tek atama değil)"): 1,
    })


def test_s3_catches_headers_outside_core_and_duplicates(tmp_path):
    root = _tree(tmp_path, {
        "hisar_core/a.py": 'A = "x-hisar-one"\n', "hisar_core/b.py": 'B = "X-Hisar-One"\n',
        "modules/m/adapters/c.py": 'def f():\n    return {"x-hisar-two": 1}\n',
    })
    assert rules.s3_hisar_headers(root) == Counter({
        ("modules/m/adapters/c.py", "f 'x-hisar-two'"): 1,
        ("hisar_core/a.py", "'x-hisar-one' (birden çok tanım)"): 1,
        ("hisar_core/b.py", "'x-hisar-one' (birden çok tanım)"): 1,
    })


def test_s4_catches_every_catalog_problem(tmp_path):
    root = _tree(tmp_path, {
        "modules/m/a.py": ('_X = ("dup", 404, "yok")\n'
                           'def f(code):\n    raise AppError("two", 400)\n'
                           'def g():\n    raise AppError("two", 409)\n'
                           'def h(code):\n    raise AppError(code, 400)\n'
                           'def i():\n    raise AppError(*_X)\n'),
        "modules/n/b.py": '_Y = ("dup", 404, "yok")\n',
    })
    doc = tmp_path / "03.md"
    doc.write_text("| Kod | HTTP | Ne zaman |\n|---|---|---|\n| `two` | 400 | x |\n| `dup` | 4xx | y |\n\n"
                   "| Hata kodu | HTTP | Ne zaman |\n|---|---|---|\n| `dup` | 404 | z |\n\n"
                   "### Belge durumu kodları (HTTP yanıtı değil)\n\n| Kod | HTTP | Ne zaman |\n|---|---|---|\n"
                   "| `two` | 500 | sayılmaz |\n", encoding="utf-8")
    found = rules.s4_error_catalog(root, doc)
    assert found["s4_one_status"] == Counter({("two", "HTTP 400"): 1, ("two", "HTTP 409"): 1})
    assert found["s4_docs"] == Counter({("two", "kod [400, 409] ≠ docs/03 [400]"): 1,
                                        ("dup", "HTTP hücresi sayı değil: '4xx'"): 1, ("dup", "2 tabloda"): 1})
    assert found["s4_one_file"] == Counter({("dup", "modules/m/a.py"): 1, ("dup", "modules/n/b.py"): 1})
    assert found["s4_dynamic"] == Counter({("modules/m/a.py", "h"): 1})


def test_s4_reads_the_shared_catalog_and_relay_tables(tmp_path):
    """Katalog kodu tanımlar; aktarım izin tablosu durum verir; aktarım işlevinin gövdesi dinamik sayılmaz."""
    root = _tree(tmp_path, {
        "hisar_core/errors.py": ('class Shared(StrEnum):\n    GONE = "gone"\n'
                                 'SHARED = MappingProxyType({Shared.GONE: (404, "yok")})\n'
                                 'def relay(status, body, fallback, allow):\n    return AppError(fallback, 502)\n'),
        "modules/m/adapters/a.py": ('ALLOW = {"gone": 410, "busy": 429}\nOTHER = {"gone": 3}\n'
                                    'def f(r):\n    raise relay(r.status_code, r.json(), "m_unavailable", ALLOW)\n'),
        "modules/n/b.py": '_G = ("gone", 404, "yok")\n',
    })
    statuses, defined, dynamic = rules.code_errors(root)
    assert statuses["gone"] == {404, 410} and statuses["busy"] == {429}
    assert defined["gone"] == {"hisar_core/errors.py", "modules/n/b.py"} and "busy" not in defined
    assert dynamic == Counter()


def test_s5_catches_same_constant_in_two_files(tmp_path):
    root = _tree(tmp_path, {"modules/a/x.py": "PAGE = 200\nOTHER = 1\n", "modules/b/y.py": "PAGE = 200\nOTHER = 2\n"})
    assert rules.s5_duplicate_constants(root) == Counter({
        ("modules/a/x.py", "PAGE = 200"): 1, ("modules/b/y.py", "PAGE = 200"): 1})


def test_s6_catches_bare_str_value_sets(tmp_path):
    root = _tree(tmp_path, {
        "modules/m/contract/core.py": ("@dataclass(frozen=True)\nclass Run:\n    status: str\n    name: str\n"
                                       "    kind: Kind\n    mode: str | None = None\n"),
        "apps/p/api/m/schemas.py": "class RunOut(BaseModel):\n    state: str\n    level: Level\n",
        "modules/m/services/s.py": "@dataclass\nclass Free:\n    status: str\n",
    })
    assert rules.s6_value_set_fields(root) == Counter({
        ("modules/m/contract/core.py", "Run.status"): 1, ("modules/m/contract/core.py", "Run.mode"): 1,
        ("apps/p/api/m/schemas.py", "RunOut.state"): 1})


def test_s7_catches_a_block_in_three_places(tmp_path):
    block = "".join(f"    v{i} = compute({i})  # yorum\n\n" for i in range(rules.S7_WINDOW))
    root = _tree(tmp_path, {f"modules/m/f{n}.py": f"import os\ndef f{n}():\n{block}" for n in range(3)})
    found = rules.s7_duplicate_blocks(root)
    assert {path for path, _ in found} == {f"modules/m/f{n}.py" for n in range(3)}
    root2 = _tree(tmp_path / "two", {f"modules/m/f{n}.py": f"def f{n}():\n{block}" for n in range(2)})
    assert rules.s7_duplicate_blocks(root2) == Counter()


def test_s8_catches_numeric_operational_kwargs(tmp_path):
    root = _tree(tmp_path, {"modules/m/a.py": ("def f():\n    c(timeout=5, ttl=TTL)\n"
                                               "    r.set(k, v, ex=60, nx=True)\n")})
    assert rules.s8_operational_numbers(root) == Counter({("modules/m/a.py", "f timeout=5"): 1,
                                                          ("modules/m/a.py", "f ex=60"): 1})


def test_s9_catches_environment_outside_settings(tmp_path):
    root = _tree(tmp_path, {"modules/m/a.py": "import os\nfrom os import getenv\ndef f():\n    return os.environ['X']\n",
                            "hisar_core/config.py": "import os\nX = os.getenv('X')\n",
                            "scripts/s.py": "import os\nY = os.environ.get('Y')\n"})
    assert rules.s9_environment(root) == Counter({("modules/m/a.py", "<module> os.getenv"): 1,
                                                  ("modules/m/a.py", "f os.environ"): 1})


def test_s10_counts_manual_mapping_per_file(tmp_path):
    root = _tree(tmp_path, {"apps/portal_api/api/m/r.py": "def f(v):\n    return Out(id=v.id, name=v.name, n=v.x)\n"})
    assert rules.s10_manual_mapping(root) == Counter({("apps/portal_api/api/m/r.py", "x=v.x"): 2})


def test_s11_catches_adapter_names(tmp_path):
    root = _tree(tmp_path, {"modules/m/adapters/pg_runs.py": "class PgRuns: ...\nclass DbRuns: ...\nclass Runs: ...\n"})
    assert rules.s11_adapter_names(root) == Counter({("modules/m/adapters/pg_runs.py", "DbRuns (Db öneki)"): 1,
                                                     ("modules/m/adapters/pg_runs.py", "Runs (dosya öneki 'pg')"): 1})


def test_s12_catches_rate_limit_without_bucket(tmp_path):
    root = _tree(tmp_path, {"modules/m/a.py": ("async def f(l, t):\n    await l.hit(f'search:{t}', 5, 60)\n"
                                               "    await l.hit(RateBucket.search(t), 5, MINUTE)\n"
                                               "    await l.hit(SEARCH.key(t), 5, SEARCH.window_s)\n")})
    assert rules.s12_rate_limits(root) == Counter({("modules/m/a.py", "f kova RateBucket değil"): 1,
                                                   ("modules/m/a.py", "f pencere sayı değişmezi"): 1})


def test_timezone_literal_only_in_settings(tmp_path):
    root = _tree(tmp_path, {
        "modules/m/a.py": ('"""Günler Europe/Istanbul."""\nTZ = ZoneInfo("Europe/Istanbul")\n'
                           'Q = "SELECT x AT TIME ZONE \'UTC\'"\nF = Field(description="Europe/Istanbul")\n'),
        "hisar_core/config.py": 'default_timezone = "Europe/Istanbul"\n',
    })
    assert rules.timezone_literals(root) == Counter({
        ("modules/m/a.py", "<module> ZoneInfo('Europe/Istanbul')"): 1,
        ("modules/m/a.py", "<module> \"AT TIME ZONE 'UTC'\""): 1})


def test_rules_catch_keyword_alias_and_folded_forms(tmp_path):
    """Sızıntı kapama (teslim kapısı önerisi): anahtar argümanlı `hit`, `import os as o`, sabit ifade."""
    root = _tree(tmp_path, {"modules/m/a.py": ("import os as o\n"
                                               "async def f(l, t):\n    await l.hit(bucket=f'k:{t}', limit=5, window_s=2 * 60)\n"
                                               "    c(timeout=2 * 60, retries=-(1))\n    return o.getenv('X')\n")})
    assert rules.s12_rate_limits(root) == Counter({("modules/m/a.py", "f kova RateBucket değil"): 1,
                                                   ("modules/m/a.py", "f pencere sayı değişmezi"): 1})
    assert rules.s9_environment(root) == Counter({("modules/m/a.py", "f os.getenv"): 1})
    assert rules.s8_operational_numbers(root) == Counter({("modules/m/a.py", "f timeout=2 * 60"): 1,
                                                          ("modules/m/a.py", "f retries=-1"): 1})
