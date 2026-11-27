"""platform sözleşmesinin sahteleri (ANAYASA §9): sözleşme testi bunları gerçek uygulamayla yan yana koşar; modül
testleri (portal sahte dünyası) aynı sahteyi kullanır."""
from tests.contracts.platform.fakes.api_key_gateway import FakeApiKeyGateway as FakeApiKeyGateway
from tests.contracts.platform.fakes.api_keys import FakeApiKeys as FakeApiKeys
from tests.contracts.platform.fakes.approvals import FakeApprovals as FakeApprovals
from tests.contracts.platform.fakes.audit import FakeAudit as FakeAudit
from tests.contracts.platform.fakes.billing import FakeBilling as FakeBilling
from tests.contracts.platform.fakes.chat_key_store import FakeChatKeyStore as FakeChatKeyStore
from tests.contracts.platform.fakes.guardrail_gateway import FakeGuardrailGateway as FakeGuardrailGateway
from tests.contracts.platform.fakes.guardrails import FakeGuardrails as FakeGuardrails
from tests.contracts.platform.fakes.idempotency import FakeIdempotency as FakeIdempotency
from tests.contracts.platform.fakes.identity_users import FakeIdentityUsers as FakeIdentityUsers
from tests.contracts.platform.fakes.idp import FakeIdP as FakeIdP
from tests.contracts.platform.fakes.idp import claims as claims
from tests.contracts.platform.fakes.limit_history import FakeLimitHistory as FakeLimitHistory
from tests.contracts.platform.fakes.lock import FakeLock as FakeLock
from tests.contracts.platform.fakes.login_state_store import FakeLoginStateStore as FakeLoginStateStore
from tests.contracts.platform.fakes.notifier import FakeNotifier as FakeNotifier
from tests.contracts.platform.fakes.rate_limiter import FakeRateLimiter as FakeRateLimiter
from tests.contracts.platform.fakes.session_store import FakeSessionStore as FakeSessionStore
from tests.contracts.platform.fakes.sso import FakeSso as FakeSso
from tests.contracts.platform.fakes.sso_identity import FakeSsoIdentity as FakeSsoIdentity
from tests.contracts.platform.fakes.teams import FakeTeams as FakeTeams
from tests.contracts.platform.fakes.tenant_guard import FakeTenantGuard as FakeTenantGuard
from tests.contracts.platform.fakes.tenant_guardrail_settings import (
    FakeTenantGuardrailSettings as FakeTenantGuardrailSettings,
)
from tests.contracts.platform.fakes.tenant_realms import FakeTenantRealms as FakeTenantRealms
from tests.contracts.platform.fakes.tenant_timezones import FakeTenantTimezones as FakeTenantTimezones
from tests.contracts.platform.fakes.tenants import FakeTenants as FakeTenants
from tests.contracts.platform.fakes.txt import FakeTxt as FakeTxt
from tests.contracts.platform.fakes.usage_source import FakeUsageSource as FakeUsageSource
from tests.contracts.platform.fakes.users import FakeUsers as FakeUsers
