"""studio sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from tests.contracts.studio.fakes.agent_settings import FakeAgentSettings  # noqa: F401
from tests.contracts.studio.fakes.assistant_catalog import FakeAssistantCatalog  # noqa: F401
from tests.contracts.studio.fakes.assistant_group_refs import FakeAssistantGroupRefs  # noqa: F401
from tests.contracts.studio.fakes.assistants import FakeAssistants  # noqa: F401
from tests.contracts.studio.fakes.catalog_templates import FakeCatalogTemplates  # noqa: F401
from tests.contracts.studio.fakes.central_wait_phrases import FakeCentralWaitPhrases  # noqa: F401
from tests.contracts.studio.fakes.embeds import FakeEmbeds  # noqa: F401
from tests.contracts.studio.fakes.general_assistant import FakeGeneralAssistant  # noqa: F401
from tests.contracts.studio.fakes.publish_rules import FakePublishRules  # noqa: F401
from tests.contracts.studio.fakes.skills import FakeSkills  # noqa: F401
from tests.contracts.studio.fakes.template_catalog_store import FakeTemplateCatalogStore  # noqa: F401
from tests.contracts.studio.fakes.tenant_wait_phrase_store import (  # noqa: F401
    CENTRAL_WAIT_PHRASES,
    FakeTenantWaitPhraseStore,
)
