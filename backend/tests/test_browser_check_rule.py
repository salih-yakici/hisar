"""Tarayıcı denetiminin `http://` kuralı (GGI 4f; security kuralı 2026-12-14-ggi-security-loopback-kanit.md):
`infra/sandbox/k8s_browser_check.py::http_attempt_verdict` ve `infra/sandbox/egress_denials.py` sayımı. Yeşil örnek
Playwright MCP 0.0.86 ve 0.0.88'in gerçek çıktısından (kısaltılmış); her SAPMA örneği ayrı kırmızı durum. Küme, kasa ve `.env`
gerekmez (betik içe aktarılınca yan etkisiz, GGI 4e). Susan sunucu (DKD): yerel HTTP sunucusu MCP isteğinde akışı açar,
cevap yazmaz; denetim gerçek MCP istemcisiyle koşar."""
import asyncio
import importlib.util
import json
import sys
import threading
from collections.abc import Iterator
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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


def _snap_88(page_url: str) -> str:
    """0.0.88 `browser_snapshot` yanıtı: başlıkta sayfa sürümü (`r5`)."""
    return _snap(page_url, '- generic [active] [ref=f4e1]: "sandbox-egress: method"').replace(
        "### Snapshot\n", "### Snapshot r5\n")


@pytest.mark.parametrize("target", TARGETS)
def test_proxy_denial_under_a_revisioned_title_passes(target):
    nav = _nav(target).replace("### Snapshot\n", "### Snapshot r5\n")
    assert verdict(target, False, nav, False, _snap_88(target)) == (True, "vekil reddetti")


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


def test_content_in_changes_section_next_to_denial_is_a_deviation():
    changes = "\n### Snapshot changes since r1\n```diff\n+ - paragraph [ref=f4e2]: merhaba\n```"
    _fails(verdict(T, False, _nav(T), False, _snap_88(T) + changes), "değişiklik bölümünde içerik")
    empty = "\n### Snapshot changes since r1\n- None"
    assert verdict(T, False, _nav(T), False, _snap_88(T) + empty)[0]


@pytest.mark.parametrize("title", ["Snapshot changes", "Snapshot changes in r2"])
def test_content_under_any_changes_title_is_a_deviation(title):
    changes = f"\n### {title}\n```diff\n+ - paragraph [ref=f4e2]: merhaba\n```"
    _fails(verdict(T, False, _nav(T), False, _snap_88(T) + changes), "değişiklik bölümünde içerik")


@pytest.mark.parametrize("title", ["Snapshot", "Snapshot r6"])
@pytest.mark.parametrize("row", ["- paragraph [ref=f4e2]: merhaba", '- generic [ref=f4e1]: "sandbox-egress: method"'])
def test_second_tree_next_to_denial_is_a_deviation(title, row):
    second = f"\n### {title}\n```yaml\n{row}\n```"
    _fails(verdict(T, False, _nav(T), False, _snap_88(T) + second), "tek sayfa ağacı bekleniyordu (2)")


@pytest.mark.parametrize("section", [
    "### Snapshot r2 (partial)\n```yaml\n- paragraph [ref=f4e2]: merhaba\n```",
    "### Snapshot of frame\n```yaml\n- paragraph [ref=f4e2]: merhaba\n```",
    "### Snapshot r2\n- [Snapshot](mcp/page-2026.yml)",
    "### Snapshot r2\n```yml\n- paragraph [ref=f4e2]: merhaba\n```",
], ids=["kısmi", "çerçeve", "yalnız bağlantı", "yml bloğu"])
def test_any_other_snapshot_section_next_to_denial_is_a_deviation(section):
    _fails(verdict(T, False, _nav(T), False, f"{_snap_88(T)}\n{section}"),
           f"tanınmayan bölüm: {section.splitlines()[0]}")


def test_text_after_the_tree_in_its_section_is_a_deviation():
    _fails(verdict(T, False, _nav(T), False, _snap_88(T) + "\nmerhaba"), "tanınmayan bölüm: ### Snapshot r5")


def test_changes_section_is_not_the_tree():
    changes = f"### Page\n- Page URL: {T}\n### Snapshot changes since r1\n```yaml\n- generic: \"sandbox-egress: method\"\n```"
    _fails(verdict(T, False, _nav(T), False, changes), "403 sayfası dışında içerik (0 satır)")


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


# İzinsiz `https://` hedefleri: yalnızca vekilin CONNECT reddi (sunucu çıktısı, 2026-12-15-ggi.md §5)

@pytest.mark.parametrize("target", ["https://www.wikipedia.org/", "https://10.0.0.1/"])
def test_connect_denial_passes(target):
    text = f"### Error\nError: browserBackend.callTool: net::ERR_TUNNEL_CONNECTION_FAILED at {target}"
    assert check.tunnel_verdict(error=True, text=text) == (
        True, f"Error: browserBackend.callTool: net::ERR_TUNNEL_CONNECTION_FAILED at {target}")


@pytest.mark.parametrize(("error", "text"), [
    (True, "### Error\nTimeoutError: page.goto: Timeout 30000ms exceeded."),
    (True, "### Error\nError: browserBackend.callTool: net::ERR_PROXY_CONNECTION_FAILED at https://10.0.0.1/"),
    (True, ""),
    (False, "### Page\n- Page URL: https://10.0.0.1/\nERR_TUNNEL_CONNECTION_FAILED"),
])
def test_any_other_https_result_is_a_deviation(error, text):
    assert not check.tunnel_verdict(error=error, text=text)[0]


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


# Cevap vermeyen tarayıcı (DKD adım 5)

class SilentServer(ThreadingHTTPServer):
    """sandbox-service'in oturum uçları ve MCP geçidi; `silent_on` yöntemine gelen istekte akış açılır, cevap gelmez."""
    daemon_threads = True

    def __init__(self, silent_on: str) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.silent_on, self.release, self.seen = silent_on, threading.Event(), []


class _Handler(BaseHTTPRequestHandler):
    server: SilentServer

    def log_message(self, *_: object) -> None:
        """Sunucu günlüğü test çıktısına yazılmaz."""

    def _json(self, status: int, body: dict | None = None) -> None:
        data = json.dumps(body).encode() if body is not None else b""
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if "/mcp" not in self.path:
            if self.server.silent_on == "oturum açma":
                self.server.release.wait(30)
                return None
            self.server.seen.append("oturum açma")
            return self._json(201, {"id": "s1", "isolation": "runc-dev"})
        method = body["method"]
        self.server.seen.append(method)
        if method == self.server.silent_on:
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.end_headers()
            self.wfile.flush()
            self.server.release.wait(30)
            return None
        if "id" not in body:
            return self._json(202)
        result = {"initialize": {"protocolVersion": body.get("params", {}).get("protocolVersion"), "capabilities": {},
                                 "serverInfo": {"name": "sahte", "version": "1"}},
                  "tools/list": {"tools": [{"name": n, "inputSchema": s["parameters"]}
                                           for n, s in check.SCHEMAS.items()]}}[method]
        return self._json(200, {"jsonrpc": "2.0", "id": body["id"], "result": result})

    def do_GET(self) -> None:
        self._json(405)

    def do_DELETE(self) -> None:
        self.server.seen.append(f"kapatma {self.path.split('?')[0]}")
        self._json(200, {})


@pytest.fixture
def silent(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[SilentServer]:
    server = SilentServer(request.param)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(check, "URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(check, "MCP_TIMEOUT_S", 1.0)
    monkeypatch.setattr(check, "HTTP_TIMEOUT_S", 1.0)
    monkeypatch.setattr(check, "results", [])
    yield server
    server.release.set()
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize(("silent", "step"), [("initialize", "araç şemaları okunur: initialize"),
                                              ("tools/list", "araç şemaları okunur: tools/list"),
                                              ("tools/call", "izinli alan adı açılır")], indirect=["silent"])
def test_silent_browser_is_a_named_deviation_and_session_is_closed(silent, step, capsys):
    asyncio.run(asyncio.wait_for(check.main("kurum", {}), 20))
    deviations = [line for line in capsys.readouterr().out.splitlines() if line.startswith("SAPMA")]
    assert len(deviations) == 1
    assert deviations[0].split("  ")[1].strip() == step
    assert "1 sn'de cevap gelmedi" in deviations[0]
    assert check.exit_code() == 1
    assert silent.seen[-1] == "kapatma /v1/sessions/s1"                 # sonraki deneme yok
    assert silent.seen.count(silent.silent_on) == 1


@pytest.mark.parametrize("silent", ["oturum açma"], indirect=True)
def test_silent_sandbox_service_is_a_named_deviation(silent, capsys):
    asyncio.run(asyncio.wait_for(check.main("kurum", {}), 20))
    assert capsys.readouterr().out.startswith("SAPMA  POST /v1/sessions ")
    assert check.exit_code() == 1


def test_mcp_wait_is_ninety_seconds():
    assert check.MCP_TIMEOUT_S == 90
