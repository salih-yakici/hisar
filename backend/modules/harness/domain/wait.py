"""Araç → bekleme ifadesi türü (studio bekleme ifadeleri, göç 0096): koşuda araç başlarken yazı modunda durum satırı ve
seste ara cümle bu türün ifadesinden. Plan aracı (`write_todos`, PY) artık işi yürütür: genel bekleme; adımları alt
görev olarak `delegate`. Saf."""
from __future__ import annotations

from modules.harness.domain.web_search import WEB_SEARCH

_DOCUMENTS = frozenset({"search_documents", "list_documents", "get_document"})
_CODE = frozenset({"run_code", "write_file", "read_file", "list_files"})
_MEMORY = frozenset({"remember", "recall", "remember_user", "propose_memory", "memory"})
_DELEGATE = frozenset({"ask_assistant", "sub_task"})
_SKIP = frozenset({"current_time"})     # saat aracı anında döner (KSD2 K4)
GENERAL_WAIT = "general"    # araçsız bekleme de (akışın metni tuttuğu tur, RM)


def wait_kind(tool: str) -> str | None:
    """Adım adı (`mcp:<bağlantı>:<araç>`, `assistant:<kısa ad>`, `sub_task:<skill>`) ya da araç adı → tür."""
    if tool in _SKIP:
        return None
    if tool in _DOCUMENTS:
        return "documents"
    if tool.startswith("mcp:"):
        return "system"
    if tool == "calculate":
        return "calculation"
    if tool in _CODE:
        return "code"
    if tool.startswith("browser_") or tool == WEB_SEARCH:
        return "web"
    if tool in _DELEGATE or tool.startswith(("assistant:", "sub_task:")):
        return "delegate"
    if tool in _MEMORY:
        return "memory"
    return GENERAL_WAIT
