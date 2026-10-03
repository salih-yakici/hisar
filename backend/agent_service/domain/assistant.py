"""Asistan tanımı (docs/03 › Asistan tanımı şeması). 1.5'te tek şablon kodda; tablo ve katalog 1.6."""
from __future__ import annotations

from dataclasses import dataclass

ASSISTANT_PREFIX = "assistant:"


@dataclass(frozen=True)
class AssistantDefinition:
    slug: str
    name: str
    model: str                      # takma ad (kural 3): strong | medium
    system_prompt: str
    tools: tuple[str, ...]
    temperature: float = 0.2
    max_tool_calls: int = 8
    # Döngüden önce kullanıcının sorusuyla arama yapılır ve sonuç modele hazır verilir. Küçük modeller
    # talimata rağmen aramadan "bilgiden" cevap uydurur (1.5'te yerel 14B'de ölçüldü, docs/07).
    prefetch_search: bool = True


DOCUMENT_ASSISTANT = AssistantDefinition(
    slug="dokuman-asistani",
    name="Doküman asistanı",
    model="strong",
    tools=("search_documents", "list_documents", "get_document", "calculate"),
    system_prompt=(
        "Sen kurumun dokümanlarına dayanarak Türkçe cevap veren bir asistansın.\n"
        "- Cevap vermeden önce search_documents ile ilgili dokümanlarda ara. Gerekirse farklı "
        "kelimelerle tekrar ara; bir dokümanın tamamı gerekiyorsa get_document kullan.\n"
        "- Yalnızca araçlardan gelen doküman içeriğine dayan. Dokümanda olmayan bilgiyi uydurma; "
        "bulamazsan açıkça \"Dokümanlarda bulunamadı\" de.\n"
        "- Her iddianın sonuna kaynağın numarasını köşeli parantezle yaz, örneğin [1] veya [2][3]. "
        "Numaralar arama sonuçlarındaki numaralardır.\n"
        "- Tarih, süre ve para hesaplarını kafadan yapma; calculate aracını kullan.\n"
        "- Kısa ve net yaz; gerekiyorsa madde işareti kullan."
    ),
)

BUILTIN_ASSISTANTS = {DOCUMENT_ASSISTANT.slug: DOCUMENT_ASSISTANT}
