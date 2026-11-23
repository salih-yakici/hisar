"""MCP alanı (ADR-021): salt okunur araç zorunluluğu, takım izni. Adres kuralları tek SSRF denetiminde
(`tests/core/test_urls.py`)."""
import uuid
from datetime import UTC, datetime

import pytest

from hisar_core.errors import AppError
from modules.connections.contract import McpConnection, McpTool
from modules.connections.domain.mcp import check_tools, server_name, team_permissions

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
    return McpConnection(uuid.uuid4(), "ik", "İK", None, "https://x.com", "on-prem", status, None, sid,
                         "hx_ik", tuple(tools), datetime.now(UTC), None)


def test_team_permissions_skip_pending_and_toolless():
    perms = team_permissions([_conn("approved", ["oku"]), _conn("approved", [], "srv-2"),
                              _conn("pending", ["oku"], "srv-3"), _conn("rejected", ["oku"], "srv-4")])
    assert perms == {"srv-1": ["oku"]}                          # boş liste LiteLLM'de "hepsi" olabilir: hiç verilmez
    writer = McpConnection(uuid.uuid4(), "j", "J", None, "https://x.com", "cloud", "approved", None, "srv-5", "hx_j",
                           (), datetime.now(UTC), None, ("yaz",))
    assert team_permissions([writer]) == {"srv-5": ["yaz"]}     # yalnızca yazma aracı açık bağlantı da izinde


def test_server_name_is_unique_per_tenant_and_short():
    t = uuid.uuid4()
    name = server_name(t, "k" * 32)                          # serviste kısa ad en çok 32
    assert name.startswith(f"h{t.hex[:10]}_") and len(name) <= 44 and "-" not in server_name(t, "ik-sistemi")
