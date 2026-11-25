"""studio sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from tests.contracts.studio.fakes.agent_settings import FakeAgentSettings as FakeAgentSettings
from tests.contracts.studio.fakes.assistant_catalog import FakeAssistantCatalog as FakeAssistantCatalog
from tests.contracts.studio.fakes.assistant_group_refs import FakeAssistantGroupRefs as FakeAssistantGroupRefs
from tests.contracts.studio.fakes.assistants import FakeAssistants as FakeAssistants
from tests.contracts.studio.fakes.catalog_templates import FakeCatalogTemplates as FakeCatalogTemplates
from tests.contracts.studio.fakes.central_wait_phrases import FakeCentralWaitPhrases as FakeCentralWaitPhrases
from tests.contracts.studio.fakes.embeds import FakeEmbeds as FakeEmbeds
from tests.contracts.studio.fakes.general_assistant import FakeGeneralAssistant as FakeGeneralAssistant
from tests.contracts.studio.fakes.publish_rules import FakePublishRules as FakePublishRules
from tests.contracts.studio.fakes.skills import FakeSkills as FakeSkills
from tests.contracts.studio.fakes.template_catalog_store import FakeTemplateCatalogStore as FakeTemplateCatalogStore
from tests.contracts.studio.fakes.tenant_wait_phrase_store import CENTRAL_WAIT_PHRASES as CENTRAL_WAIT_PHRASES
from tests.contracts.studio.fakes.tenant_wait_phrase_store import FakeTenantWaitPhraseStore as FakeTenantWaitPhraseStore
