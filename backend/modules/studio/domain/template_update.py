"""Şablon güncellemesi (SK adım 5, ADR-080): şablonun yeni sürümü kurumun asistanına nasıl uygulanır. Saf; IO yok.

Şablondan gelen alanlar değişir (model, talimat, araçlar, ayarlar, katalog skill'leri); kuruma özgü olanlar korunur:
MCP / REST bağlantıları ve yazma ayarları (sistem başına izin dahil, ARC), alt asistanlar, kurumun kendi skill'leri,
gelişmiş model ayarları (MAY; şablon taşımaz), düşünme seviyesi (RE; şablon taşımaz; ses kanalınınki de, şablonun ses
kanalı varsa), koruma seçimi (KS; "Koruma kapalı" dahil, KYR). Koleksiyonlar, erişim grupları,
ad ve açıklama tanımın dışında; dokunulmaz. Sonuç taslaktır: yayın kurumun kuralıyla (değerlendirme şartı dahil).
Bildirim kuralı (`available_update`) sözleşmede: liste rozeti de onu kullanır."""
from __future__ import annotations

from dataclasses import replace

from modules.studio.contract import Definition


def apply_template(current: Definition, template: Definition, catalog_skills: frozenset[str]) -> Definition:
    tenant_skills = tuple(s for s in current.skills if s not in catalog_skills)
    voice = template.voice
    if voice is not None and current.voice is not None:
        voice = replace(voice, reasoning_effort=current.voice.reasoning_effort)
    return replace(template, skills=tuple(dict.fromkeys((*template.skills, *tenant_skills))), mcp=current.mcp,
                   mcp_write=current.mcp_write, mcp_write_connections=current.mcp_write_connections,
                   api_write=current.api_write, api_auto_tools=current.api_auto_tools,
                   delegates=current.delegates, sampling=dict(current.sampling),
                   guard_profile=current.guard_profile, semantic_guard=current.semantic_guard,   # kurumun koruma seçimi
                   guard_enabled=current.guard_enabled, reasoning_effort=current.reasoning_effort, voice=voice)
