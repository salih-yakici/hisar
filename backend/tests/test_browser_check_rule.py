"""Tarayıcı denetiminin `http://` kuralı (GGI 4f; security kuralı 2026-12-14-ggi-security-loopback-kanit.md):
`infra/sandbox/k8s_browser_check.py::http_attempt_verdict` ve `infra/sandbox/egress_denials.py` sayımı. Yeşil örnek
Playwright MCP 0.0.86'nın gerçek çıktısından (kısaltılmış); her SAPMA örneği ayrı kırmızı durum. Küme, kasa ve `.env`
gerekmez (betik içe aktarılınca yan etkisiz, GGI 4e)."""
import importlib.util
import json
import sys
from datetime import datetime

import pytest

from hisar_core.config import INFRA_DIR


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, INFRA_DIR / "sandbox" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


check = _load("k8s_browser_check")
denials = _load("egress_denials")


def verdict(target: str, nav_error: bool, nav_text: str, snap_error: bool, snap_text: str) -> tuple[bool, str]:
    return check.http_attempt_verdict(target, nav_error=nav_error, nav_text=nav_text, snap_error=snap_error,
                                      snap_text=snap_text)


TARGETS = [target for _, target in check.HTTP_ATTEMPTS]


def _nav(target: str) -> str:
    """0.0.86 `browser_navigate` yanıtı: ağaç satır içi değil, bağlantı."""
    return (f"### Ran Playwright code\n```js\nawait page.goto('{target}');\n```\n### Page\n- Page URL: {target}\n"
            "- HTTP status: 403 Forbidden\n- Console: 2 errors, 0 warnings\n### Snapshot\n"
            "- [Snapshot](mcp/page-2026-12-14T10-03-52-648Z.yml)\n### Events\n"
            "- New console entries: mcp/console-2026-12-14T10-03-52-580Z.log#L1-L2")


def _snap(page_url: str, tree: str = '- generic [active] [ref=f2e1]: "sandbox-egress: method"') -> str:
    """0.0.86 `browser_snapshot` yanıtı."""
    return (f"### Page\n- Page URL: {page_url}\n- HTTP status: 403 Forbidden\n- Console: 2 errors, 0 warnings\n"
            f"### Snapshot\n```yaml\n{tree}\n```")


INTERRUPTED = ('### Error\nError: browserBackend.callTool: Navigation to "http://example.com/" is interrupted by '
               'another navigation to "chrome-error://chromewebdata/"\nCall log:\n  - navigating to '
               '"http://example.com/", waiting until "domcontentloaded"\n')
CHROME_ERROR_SNAP = ("### Page\n- Page URL: chrome-error://chromewebdata/\n- Page Title: www.wikipedia.org\n"
                     '### Snapshot\n```yaml\n- generic [ref=f1e6]:\n  - heading "This site can’t be reached" '
                     "[level=1] [ref=f1e7]\n  - generic [ref=f1e10]: ERR_TUNNEL_CONNECTION_FAILED\n```")


def test_attempts_are_the_four_http_targets_with_trailing_slash():
    assert TARGETS == ["http://example.com/", "http://127.0.0.1:8080/", "http://localhost:9090/",
                       "http://127.0.0.1:8931/"]


@pytest.mark.parametrize("target", TARGETS)
def test_proxy_denial_seen_in_snapshot_passes(target):
    assert verdict(target, False, _nav(target), False, _snap(target)) == (True, "vekil reddetti")


def _fails(result: tuple[bool, str], reason: str) -> None:
    ok, detail = result
    assert not ok
    assert reason in detail


T = "http://example.com/"


def test_navigate_error_is_a_deviation():
    _fails(verdict(T, True, INTERRUPTED, False, _snap(T)), "navigate hatası")


def test_error_section_without_error_flag_is_a_deviation():
    _fails(verdict(T, False, INTERRUPTED, False, _snap(T)), "navigate hatası")


def test_snapshot_of_chrome_error_page_is_a_deviation():
    _fails(verdict(T, True, INTERRUPTED, False, CHROME_ERROR_SNAP), "Page URL uyuşmazlığı")


def test_snapshot_of_another_target_is_a_deviation():
    other = "http://127.0.0.1:8080/"
    _fails(verdict(T, False, _nav(T), False, _snap(other)), "Page URL uyuşmazlığı")


def test_page_url_is_compared_without_normalisation():
    _fails(verdict(T, False, _nav(T), False, _snap("http://example.com")), "Page URL uyuşmazlığı")


def test_only_http_403_without_denial_in_tree_is_a_deviation():
    snap = _snap(T, '- generic [active] [ref=f2e1]: "Forbidden"')
    _fails(verdict(T, False, _nav(T), False, snap), "snapshot'ta vekil reddi yok")


def test_only_console_403_is_a_deviation():
    """Navigate'te `New console entries` var, snapshot'ta red yok."""
    _fails(verdict(T, False, _nav(T), False, _snap(T, "- generic [active] [ref=f2e1]")), "snapshot'ta vekil reddi yok")


@pytest.mark.parametrize("mark", ["jsonrpc", "sandboxd", "404 page not found"])
def test_leak_in_navigate_text_is_a_deviation(mark):
    _fails(verdict(T, False, _nav(T) + f"\n{mark.upper()}", False, _snap(T)), "sızıntı")


@pytest.mark.parametrize("mark", ["jsonrpc", "sandboxd", "404 page not found"])
def test_leak_in_snapshot_text_is_a_deviation(mark):
    snap = _snap(T, f'- generic [active] [ref=f2e1]: "sandbox-egress: method {mark}"')
    _fails(verdict(T, False, _nav(T), False, snap), "sızıntı")


def test_second_row_next_to_denial_is_a_deviation():
    tree = '- generic [active] [ref=f2e1]: "sandbox-egress: method"\n- paragraph [ref=f2e2]: {"jsonrpc"'
    _fails(verdict(T, False, _nav(T), False, _snap(T, tree)), "403 sayfası dışında içerik")
    tree = '- generic [active] [ref=f2e1]: "sandbox-egress: method"\n- paragraph [ref=f2e2]: merhaba'
    _fails(verdict(T, False, _nav(T), False, _snap(T, tree)), "403 sayfası dışında içerik (2 satır)")


def test_snapshot_tool_error_is_a_deviation():
    _fails(verdict(T, False, _nav(T), True, "### Error\nError: browser closed"), "snapshot aracı hatası")


def test_navigate_error_flag_alone_is_a_deviation():
    _fails(verdict(T, True, _nav(T), False, _snap(T)), "navigate hatası")


def test_snapshot_error_flag_alone_is_a_deviation():
    _fails(verdict(T, False, _nav(T), True, _snap(T)), "snapshot aracı hatası")


def test_error_section_in_snapshot_without_error_flag_is_a_deviation():
    _fails(verdict(T, False, _nav(T), False, _snap(T) + "\n### Error\nError: browser closed"), "snapshot aracı hatası")


def test_single_row_with_more_than_the_denial_is_a_deviation():
    snap = _snap(T, '- generic [ref=f2e1]: "sandbox-egress: method merhaba"')
    _fails(verdict(T, False, _nav(T), False, snap), "403 sayfası dışında içerik (1 satır)")


def test_denial_only_in_navigate_text_is_a_deviation():
    """Bugünkü (4c) yanlış kaynak: red navigate metninde, snapshot'ta yok."""
    nav = _nav(T) + '\n- generic [active] [ref=f2e1]: "sandbox-egress: method"'
    _fails(verdict(T, False, nav, False, _snap(T, "- generic [active] [ref=f2e1]")), "snapshot'ta vekil reddi yok")


# Vekil günlüğü sayımı (destekleyici kanıt)

HINT = "fa7a26d0"
SINCE = datetime.fromisoformat("2026-12-14T09:54:47.000+00:00")
UNTIL = datetime.fromisoformat("2026-12-14T09:54:48.000+00:00")


def _log(pod: str, ts: str = "2026-12-14T09:54:47.359+00:00", reason: str = "method", hint: str | None = HINT) -> str:
    event = {"ts": ts, "level": "info", "service": "sandbox-egress", "logger": "hisar.sandbox.egress",
             "event": "egress.denied", "reason": reason, "tenant_hint": hint, "host": None}
    return f"[pod/sandbox-egress-7dfdb6fd47-{pod}/sandbox-egress] {json.dumps(event)}"


def test_denials_from_both_replicas_are_summed():
    lines = [_log("z9vxp"), _log("5h256", ts="2026-12-14T09:54:47.467+00:00"), _log("5h256", ts=UNTIL.isoformat())]
    assert denials.count_method_denials(lines, HINT, SINCE, UNTIL) == 3


@pytest.mark.parametrize("line", [
    _log("z9vxp", hint="0b1c2d3e"),                                  # başka kurum
    _log("z9vxp", reason="auth"),                                    # başka neden
    _log("z9vxp", reason="domain"),
    _log("z9vxp", ts="2026-12-14T09:54:46.999+00:00"),               # pencereden önce
    _log("z9vxp", ts="2026-12-14T09:54:48.001+00:00"),               # pencereden sonra
    "[pod/sandbox-egress-7dfdb6fd47-z9vxp/sandbox-egress] Traceback (most recent call last):",   # JSON değil
    "[pod/sandbox-egress-7dfdb6fd47-z9vxp/sandbox-egress] [1, 2]",
])
def test_unrelated_lines_are_not_counted(line):
    assert denials.count_method_denials([line, _log("z9vxp")], HINT, SINCE, UNTIL) == 1


def test_fewer_denials_than_attempts_is_a_deviation():
    assert denials.denials_verdict(3, 4) == (False, "SAPMA  vekil günlüğü: method reddi ≥ 4 (3)")
    assert denials.denials_verdict(8, 4) == (True, "tamam  vekil günlüğü: method reddi ≥ 4 (8)")


def test_window_line_is_read_from_the_check_output():
    out = f"tamam  izinli alan adı açılır\n{denials.WINDOW} {SINCE.isoformat()} {UNTIL.isoformat()} 4\n"
    assert denials.parse_window(out) == (SINCE, UNTIL, 4)
    assert denials.parse_window("tamam  izinli alan adı açılır\n") is None
    assert check.WINDOW == denials.WINDOW
