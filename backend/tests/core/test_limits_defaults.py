"""infra/limits.toml katalogla birebir olmalı; bozuksa servis başlamaz."""
import pytest

from hisar_core.config import get_settings
from hisar_core.limits import Limit, load_defaults
from hisar_core.limits.catalog import Scope, scope_of
from hisar_core.limits.defaults import LimitsConfigError


def test_repo_defaults_cover_catalog():
    defaults = load_defaults(get_settings().limits_file)
    assert set(defaults) == set(Limit)
    assert defaults[Limit.REQUEST_OUTPUT_TOKENS] == 8000   # docs/11 başlangıç değeri


def _write(tmp_path, overrides: dict[str, str] | None = None, drop: str | None = None):
    defaults = load_defaults(get_settings().limits_file)
    sections = {s: [] for s in Scope}
    for limit, value in defaults.items():
        if limit.value == drop:
            continue
        sections[scope_of(limit)].append(f"{limit.value} = {(overrides or {}).get(limit.value, value)}")
    extra = (overrides or {}).get("__extra__", "")
    body = "".join(f"[{s.value}]\n" + "\n".join(lines) + "\n" + (extra if s is Scope.TENANT else "")
                   for s, lines in sections.items())
    path = tmp_path / "limits.toml"
    path.write_text(body)
    return path


@pytest.mark.parametrize(("kwargs", "message"), [
    ({"drop": "agent_max_turns"}, "eksik anahtar: agent_max_turns"),
    ({"overrides": {"__extra__": "gizli_vana = 5\n"}}, "bilinmeyen anahtar"),
    ({"overrides": {"agent_max_turns": "-1"}}, "negatif olmayan"),
    ({"overrides": {"agent_max_turns": "true"}}, "negatif olmayan"),
    ({"overrides": {"agent_max_turns": "8.5"}}, "negatif olmayan"),
    ({"overrides": {"marketplace_enabled": "2"}}, "bayraktır"),
])
def test_broken_file_fails_fast(tmp_path, kwargs, message):
    with pytest.raises(LimitsConfigError, match=message):
        load_defaults(_write(tmp_path, **kwargs))


def test_key_in_wrong_section_rejected(tmp_path):
    path = tmp_path / "limits.toml"
    text = get_settings().limits_file.read_text().replace("active_tenants = 3\n", "")
    path.write_text(text + "\nactive_tenants = 3\n")   # [tenant] bölümünün sonuna düşer
    with pytest.raises(LimitsConfigError, match=r"active_tenants \[global\]"):
        load_defaults(path)


def test_bounded_default_outside_range_fails(tmp_path):
    with pytest.raises(LimitsConfigError, match="task_failures_to_pause 1–5"):
        load_defaults(_write(tmp_path, {"task_failures_to_pause": "9"}))
