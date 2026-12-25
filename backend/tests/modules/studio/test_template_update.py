"""Şablon güncellemesi (SK adım 5): şablondan gelen alanlar değişir, kuruma özgü olanlar korunur; bildirim yalnızca
daha yeni, kapatılmamış sürümde ve şablon vitrindeyken (SOS)."""
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from modules.studio.contract import Assistant, Definition, Delegate, Template, available_update
from modules.studio.domain.template_update import apply_template

NOW = datetime(2026, 10, 28, tzinfo=UTC)
TENANT = Definition("strong", "Eski talimat", ("search_documents",), 0.2, skills=("katalog-eski", "kurum-skill"),
                    mcp=("jira",), mcp_write=True, api_write="approve", api_auto_tools=("jira_ara",),
                    delegates=(Delegate("hukuk", "sözleşme sorusunda"),))
TEMPLATE = Definition("medium", "Yeni talimat", ("search_documents", "calculate"), 0.1, skills=("katalog-yeni",),
                      code_exec=True)


def _assistant(**kw) -> Assistant:
    base = Assistant(uuid4(), "satin", "Satın", None, "satin-alma", 1, TENANT, (), NOW, NOW)
    return replace(base, **kw)


def test_template_fields_change_tenant_parts_kept():
    merged = apply_template(TENANT, TEMPLATE, frozenset({"katalog-eski", "katalog-yeni"}))
    assert (merged.model, merged.system_prompt, merged.tools, merged.temperature, merged.code_exec) == \
        ("medium", "Yeni talimat", ("search_documents", "calculate"), 0.1, True)
    assert merged.skills == ("katalog-yeni", "kurum-skill")              # eski katalog skill'i gider, kurumunki kalır
    assert (merged.mcp, merged.mcp_write, merged.api_write, merged.api_auto_tools, merged.delegates) == \
        (TENANT.mcp, True, "approve", ("jira_ara",), TENANT.delegates)


def test_notice_only_for_newer_not_dismissed_not_archived():
    tpl = Template("satin-alma", 2, "Satın alma", "d", TEMPLATE)
    assert available_update(_assistant(), tpl) == 2
    assert available_update(_assistant(template_version=2), tpl) is None
    assert available_update(_assistant(template_dismissed_version=2), tpl) is None
    assert available_update(_assistant(template_dismissed_version=2), replace(tpl, version=3)) == 3
    assert available_update(_assistant(archived_at=NOW), tpl) is None
    assert available_update(_assistant(template_slug="baska"), tpl) is None
    assert available_update(_assistant(), None) is None


def test_no_notice_while_template_hidden_returns_when_listed_again():
    """SOS Kabul 4: gizli şablonda uyarı yok; yeniden vitrine alınınca geri gelir, kapatılan sürüm kapalı kalır."""
    tpl = Template("satin-alma", 2, "Satın alma", "d", TEMPLATE)
    hidden = replace(tpl, listed=False)
    assert available_update(_assistant(), hidden) is None
    assert available_update(_assistant(template_dismissed_version=1), hidden) is None
    assert available_update(_assistant(), replace(hidden, listed=True)) == 2
    closed = _assistant(template_dismissed_version=2)
    assert available_update(closed, replace(hidden, listed=True)) is None
    assert available_update(closed, replace(hidden, listed=True, version=3)) == 3
