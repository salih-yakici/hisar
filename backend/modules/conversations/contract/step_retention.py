"""Araç adımının sonucundan ne saklanır (KAY; ADR-032 ve ADR-107 ekleri): araç başına izin listesi, tek yerde.

Kullanıcının kendi sohbet kaydı bunu uygular; harness'in koşu ayrıntısı kaydı da aynı listeyi buradan okur. Listede
olmayan aracın sonucu saklanmaz: web araması (sağlayıcı koşulu), eski sonucu yeniden okuma, alt görev ve alt asistanın
toplu cevabı, tarayıcı sayfası. Adımın adı, sonucu (ok / hata türü), sayısı ve süresi her araçta kalır."""
from __future__ import annotations

from dataclasses import replace

from modules.conversations.contract.chat import ChatStep

CONNECTED = "mcp:"                                    # bağlı sistem (MCP, REST): `mcp:<bağlantı>/<araç>`
BROWSER = "mcp:Web tarayıcısı/"                       # platformun tarayıcısı da bu biçimde adlanır; sayfası saklanmaz
TEXT_TOOLS = frozenset({"run_code", "calculate"})     # sonucun başı
TITLE_TOOLS = frozenset({"search_documents", "get_document"})     # yalnızca dosya adı ve başlık
INPUTS_KEPT = {"web_search": frozenset({"query"})}    # girdisinden yalnızca bunlar; öteki araçların girdisi bütün


def keeps_text(tool: str) -> bool:
    return tool in TEXT_TOOLS or tool.startswith(CONNECTED) and not tool.startswith(BROWSER)


def retained[S: ChatStep](step: S) -> S:
    """Adımın saklanabilir hâli (iç adımlar dahil). Hata iletisi de aracın sonucudur."""
    text = keeps_text(step.tool)
    inputs = INPUTS_KEPT.get(step.tool)
    arguments = {k: v for k, v in step.arguments.items() if inputs is None or k in inputs}
    return replace(step, arguments=arguments, output=step.output if text else None,
                   message=step.message if text else None,
                   found_titles=step.found_titles if step.tool in TITLE_TOOLS else None,
                   children=tuple(retained(c) for c in step.children))
