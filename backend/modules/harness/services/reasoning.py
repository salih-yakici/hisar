"""Çağrıda düşünme seviyesi (RE, ADR-026 eki): asistanın, kurumun ya da kişinin (GDS) saklı seviyesi rolün bugünkü
listesiyle temizlenir."""
from __future__ import annotations

import logging
from collections.abc import Callable

from modules.inference.contract import ReasoningEffort, ReasoningSpec, clean_reasoning

log = logging.getLogger("hisar.agent")

ReasoningLookup = Callable[[str], ReasoningSpec | None]      # rol → modelin düşünme yeteneği (models.toml)


def supported_reasoning(lookup: ReasoningLookup, role: str, effort: str | None) -> ReasoningEffort | None:
    """Model değiştiyse listede olmayan seviye None olur, koşu sürer (kayıtta katı denetim 422). Düşen yalnızca adıyla
    loglanır."""
    kept = clean_reasoning(effort, lookup(role))
    if effort is not None and kept is None:
        log.info("agent.reasoning_dropped", extra={"role": role, "level": str(effort)})
    return kept
