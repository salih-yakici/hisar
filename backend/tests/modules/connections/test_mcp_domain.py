"""MCP alanı (ADR-021): adres kuralları, salt okunur araç zorunluluğu, takım izni."""
import uuid
from datetime import UTC, datetime

import pytest

from hisar_core.errors import AppError
from hisar_core.urls import check_resolved, clean_url
from modules.connections.contract import McpConnection, McpTool
from modules.connections.domain.mcp import check_tools, server_name, team_permissions


@pytest.mark.parametrize("url", ["https://mcp.firma.com.tr/", "https://api.githubcopilot.com/mcp/",
                                 "https://mcp.firma.com:8443/v1/mcp", "https://93.184.216.34/mcp"])
def test_public_https_urls(url):
    assert clean_url(url) == url


@pytest.mark.parametrize("url,code", [
    ("http://mcp.firma.com/", "validation_error"),              # düz http yok
    ("https://localhost/mcp", "mcp_url_not_public"),
    ("https://postgres/", "mcp_url_not_public"),                # tek etiketli iç ad
    ("https://host.docker.internal:11434/", "mcp_url_not_public"),   # LiteLLM'in NO_PROXY adı
    ("https://jira.firma.local/", "mcp_url_not_public"),
    ("https://10.0.10.21/mcp", "mcp_url_not_public"),
    ("https://169.254.169.254/", "mcp_url_not_public"),
    ("https://[::1]/", "mcp_url_not_public"),
    ("https://user:pw@mcp.firma.com/", "validation_error"),
    ("https://mcp.firma.com/?token=x", "validation_error"),
    ("https://mcp.firma.com:5432/", "validation_error"),
    ("ftp://mcp.firma.com/", "validation_error"),
])
def test_rejected_urls(url, code):
    with pytest.raises(AppError) as e:
        clean_url(url)
    assert e.value.code == code


def test_dev_host_exception_only_when_configured():
    assert clean_url("http://mcp-demo:8000/", frozenset({"mcp-demo"})) == "http://mcp-demo:8000/"
    with pytest.raises(AppError):
        clean_url("http://mcp-demo:8000/")


def test_resolution_must_be_public():
    check_resolved(["93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"])
    for bad in ([], ["93.184.216.34", "127.0.0.1"], ["10.1.2.3"], ["fd00::1"]):
        with pytest.raises(AppError):
            check_resolved(bad)


TOOLS = [McpTool("oku", None, "", True), McpTool("yaz", None, "", False), McpTool("sil", None, "", False, True)]


def test_only_read_only_tools_can_be_enabled():
    assert check_tools(["oku", "oku"], TOOLS) == (("oku",), ())
    with pytest.raises(AppError) as e:
        check_tools(["oku", "yaz"], TOOLS)
    assert e.value.code == "mcp_write_tool_blocked"
    with pytest.raises(AppError):
        check_tools(["yok"], TOOLS)


def test_write_tools_need_approval_list_and_destructive_never():
    """ADR-040: yazma aracı yalnızca onaylı yazma listesinde; yıkıcı araç hiç; salt okunur araç orada değil."""
    assert check_tools(["oku"], TOOLS, ["yaz"]) == (("oku",), ("yaz",))
    with pytest.raises(AppError) as e:
        check_tools([], TOOLS, ["sil"])
    assert e.value.code == "mcp_destructive_tool_blocked"
    with pytest.raises(AppError) as e:
        check_tools([], TOOLS, ["oku"])
    assert e.value.code == "validation_error"


def _conn(status, tools, sid="srv-1"):
    return McpConnection(uuid.uuid4(), "ik", "İK", None, "https://x.com", "kurum-ici", status, None, sid,
                         "hx_ik", tuple(tools), datetime.now(UTC), None)


def test_team_permissions_skip_pending_and_toolless():
    perms = team_permissions([_conn("approved", ["oku"]), _conn("approved", [], "srv-2"),
                              _conn("pending", ["oku"], "srv-3"), _conn("rejected", ["oku"], "srv-4")])
    assert perms == {"srv-1": ["oku"]}                          # boş liste LiteLLM'de "hepsi" olabilir: hiç verilmez
    writer = McpConnection(uuid.uuid4(), "j", "J", None, "https://x.com", "bulut", "approved", None, "srv-5", "hx_j",
                           (), datetime.now(UTC), None, ("yaz",))
    assert team_permissions([writer]) == {"srv-5": ["yaz"]}     # yalnızca yazma aracı açık bağlantı da izinde


def test_server_name_is_unique_per_tenant_and_short():
    t = uuid.uuid4()
    name = server_name(t, "k" * 32)                          # serviste kısa ad en çok 32
    assert name.startswith(f"h{t.hex[:10]}_") and len(name) <= 44 and "-" not in server_name(t, "ik-sistemi")
