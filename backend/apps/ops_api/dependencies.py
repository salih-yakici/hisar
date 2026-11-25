"""Operatör süreçlerinin bağlaması (ADR-029): CLI (apps.ops_api.cli) ve konsol (apps.ops_api.main).

Yalnızca operatör süreçleri yükler: kurum realm'lerini açan kimlik (kasada imzalı `ops-provisioner`), hisar_ops
veritabanı rolü, operatör realm'i istemci sırrı. Müşteriye açık portal-api bu modülü içe aktarmaz
(tests/test_architecture.py).
"""
from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache, partial
from uuid import UUID

import httpx
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from starlette.datastructures import State

from apps.ops_api.config import get_ops_settings
from apps.ops_api.views.capacity import OpsCapacityService
from apps.ops_api.views.health import OpsHealthService
from apps.shared.views.assistant_health import HealthThresholds
from apps.shared.views.assistant_health_service import AssistantHealthService
from apps.shared.wiring.catalog import usage_model_label
from apps.shared.wiring.jobs import build_guardrail_reconciler
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core import durable
from hisar_core.config import required
from hisar_core.crypto import make_signer
from hisar_core.limits import Limit, load_defaults
from hisar_core.ratelimit import RedisRateLimiter
from hisar_core.sealedbox import SealedBox
from modules.connections.adapters.litellm_mcp import LiteLLMMcp
from modules.connections.adapters.mcp_catalog import load_mcp_catalog
from modules.connections.adapters.pg_review_queue import PgOpsMcpQueue
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.connections.contract import WORKFLOW_CLASSES as CONNECTIONS_WORKFLOWS
from modules.connections.services.mcp_service import McpService
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.conversations.contract import WORKFLOW_CLASSES as CONVERSATIONS_WORKFLOWS
from modules.evaluation.contract import WORKFLOW_CLASSES as EVALUATION_WORKFLOWS
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.harness.adapters.redis_gate import RedisGateProbe
from modules.harness.contract import WORKFLOW_CLASSES as HARNESS_WORKFLOWS
from modules.inference.adapters.litellm_models import LiteLLMModels
from modules.inference.adapters.pg_model_prices import PgModelPriceLog
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import ModelKind, Pricing
from modules.inference.services.pricing_service import PricingService
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.contract import WORKFLOW_CLASSES as KNOWLEDGE_WORKFLOWS
from modules.marketplace.adapters.pg_catalog_writer import PgCatalogWriter
from modules.marketplace.services.publishing import PackagePublisher
from modules.platform.adapters.guardrail_pack import load_pack
from modules.platform.adapters.keycloak_oidc import KeycloakOIDC
from modules.platform.adapters.keycloak_realm_sso import KeycloakRealmSso
from modules.platform.adapters.keycloak_realms import KeycloakRealms
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.litellm_usage import LiteLLMUsage
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.adapters.pg_ops import PgOpsDirectory, PgProvisioningLock
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.platform.adapters.redis_sessions import RedisLoginStateStore, RedisSessionStore
from modules.platform.adapters.system_resolver import SystemResolver
from modules.platform.contract import WORKFLOW_CLASSES as PLATFORM_WORKFLOWS
from modules.platform.services.guardrail_reconciler import GuardrailReconciler
from modules.platform.services.login import LoginService, SingleRealm
from modules.platform.services.login_policies import OperatorOnly
from modules.platform.services.ops_console import OpsConsoleService
from modules.platform.services.ops_limits import OpsLimitsService
from modules.platform.services.ops_sso import OpsSsoService
from modules.platform.services.provisioning import ProvisioningService
from modules.platform.services.realm_members import (
    DefaultRoles,
    GroupProjection,
    RoleProjection,
    SetupEmails,
    SsoGroupMigration,
)
from modules.studio.adapters.pg_catalog_store import PgTemplateCatalogStore
from modules.studio.adapters.pg_tables import PgStudioTables
from modules.studio.adapters.pg_wait_phrases import PgCentralWaitPhrases
from modules.studio.contract import WORKFLOW_CLASSES as STUDIO_WORKFLOWS
from modules.studio.contract import CentralWaitPhrasesAdmin
from modules.studio.services.template_catalog import TemplateCatalogService
from modules.studio.services.wait_phrases import CentralWaitPhrasesService
from modules.voice.adapters.pg_central_lexicon import PgCentralLexiconStore
from modules.voice.contract import CentralLexiconAdmin
from modules.voice.services.central_lexicon_service import CentralLexiconService

# Kuyruğa koyduğu iş akışları → DBOS sınıfı (ADR-096): ops-api ve CLI'ı (tests/test_workflow_wiring.py)
WORKFLOW_CLASSES = {**CONNECTIONS_WORKFLOWS, **CONVERSATIONS_WORKFLOWS, **EVALUATION_WORKFLOWS, **HARNESS_WORKFLOWS,
                    **KNOWLEDGE_WORKFLOWS, **PLATFORM_WORKFLOWS, **STUDIO_WORKFLOWS}

OPS_KEY_PREFIX = "ops:"          # Redis ACL kullanıcısı `ops` yalnızca bu anahtar alanına erişir


@lru_cache
def _jobs_client(database_url: str) -> durable.JobsClient:
    """Süreç başına tek, tembel istemci: onay e-postası etkinleşmeyle aynı transaction'da kuyruğa girer (H17)."""
    return durable.make_client(database_url, instances=WORKFLOW_CLASSES)


def _scope(state: State) -> PgTenantScope:
    return PgTenantScope(async_sessionmaker(state.app_engine, expire_on_commit=False), state.limit_defaults,
                         audit=PgAuditLog, approvals=PgApprovals,
                         idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables,
                         connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)


def build_provisioning(http: httpx.AsyncClient, app_engine: AsyncEngine) -> ProvisioningService:
    """Onay sürecinin bağlaması — CLI, konsol ve canlı testler aynı kodu kullanır. E-postayı portal-api'nin
    bildirim işi gönderir."""
    s = get_ops_settings()
    sessions, scope = _tenant_scope(app_engine)
    return ProvisioningService(
        PgTenantDirectory(sessions),
        scope,
        build_realms(http),                                     # YT1: kurum realm'i
        LiteLLMAdmin(http, base_url=s.litellm_base_url,
                     master_key=required(s.litellm_master_key, "LITELLM_MASTER_KEY"),
                     models=catalog(s.models_file, s.model_backend)),
        PgProvisioningLock(app_engine), load_defaults(s.limits_file),
    )


def build_ops_directory(engine: AsyncEngine) -> PgOpsDirectory:
    """Kiracılar arası dizin (salt okur bağlantıyla da kurulur: CLI realm komutları)."""
    return PgOpsDirectory(engine)


def build_realms(http: httpx.AsyncClient) -> KeycloakRealms:
    """Kurum realm'leri (YT1): master'daki hisar-provisioner kimliği kasada imzalı (ops-provisioner); portalın açık
    anahtarı (portal-client) realm istemcilerine yazılır."""
    s = get_ops_settings()
    provisioner, portal = make_signer("ops-provisioner"), make_signer("portal-client")
    if provisioner is None or portal is None:
        raise RuntimeError("kurum realm'leri kasa ister (BAO_*): ops-provisioner ve portal-client anahtarları")
    name, _, address = s.smtp_from.rpartition("<")
    smtp = {"host": s.smtp_host, "port": str(s.smtp_port), "from": address.rstrip(">").strip() or s.smtp_from,
            "fromDisplayName": name.strip() or "Fabreon", "starttls": str(s.smtp_starttls).lower(),
            "ssl": str(s.smtp_ssl).lower(), "auth": str(bool(s.smtp_user)).lower(), "user": s.smtp_user,
            "password": s.smtp_password}
    return KeycloakRealms(http, internal_url=s.keycloak_backchannel_url, public_url=s.keycloak_public_url,
                          template=s.tenant_realm_template,
                          sign_assertion=provisioner.sign_jwt, portal_jwks=portal.public_jwks,
                          portal_url=s.portal_url, backchannel_logout=s.portal_backchannel_logout_url,
                          smtp=smtp)


def build_setup_emails(http: httpx.AsyncClient, app_engine: AsyncEngine) -> SetupEmails:
    """Parola belirleme e-postasının yeniden gönderilmesi (`make kc-setup-email`)."""
    _, scope = _tenant_scope(app_engine)
    return SetupEmails(scope, build_realms(http))


def build_group_projection(http: httpx.AsyncClient, app_engine: AsyncEngine) -> GroupProjection:
    """Grupların Keycloak'a taşınması ve users.groups izdüşümü (YT2 §5.4)."""
    _, scope = _tenant_scope(app_engine)
    return GroupProjection(scope, build_realms(http))


def build_sso_group_migration(http: httpx.AsyncClient, app_engine: AsyncEngine) -> SsoGroupMigration:
    """SSO grup eşlemesinin Keycloak IdP eşleyicisine taşınması (YT2 K7; geçiş, ANAYASA §15.30)."""
    _, scope = _tenant_scope(app_engine)
    return SsoGroupMigration(scope, KeycloakRealmSso(build_realms(http)))


def build_default_roles(http: httpx.AsyncClient, app_engine: AsyncEngine) -> DefaultRoles:
    """Hazır roller (RS): kurum realm'inde bir kez açılır."""
    _, scope = _tenant_scope(app_engine)
    return DefaultRoles(scope, build_realms(http))


def build_role_projection(http: httpx.AsyncClient, app_engine: AsyncEngine) -> RoleProjection:
    """users.role ← kurum realm'indeki sistem rolü (izdüşüm uzlaştırması; TL 2026-11-17)."""
    _, scope = _tenant_scope(app_engine)
    return RoleProjection(scope, build_realms(http))


def _tenant_scope(app_engine: AsyncEngine) -> tuple[async_sessionmaker[AsyncSession], PgTenantScope]:
    s = get_ops_settings()
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    jobs = _jobs_client(app_engine.url.render_as_string(hide_password=False))
    return sessions, PgTenantScope(sessions, load_defaults(s.limits_file), jobs, audit=PgAuditLog,
                                   approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables,
                                   knowledge=PgKnowledgeTables, connections=PgConnectionsTables,
                                   studio=PgStudioTables, conversations=PgConversationsTables)


def build_guardrail_sync(http: httpx.AsyncClient, app_engine: AsyncEngine) -> GuardrailReconciler:
    """`make guardrails-sync`: zamanlanmış koruma uzlaştırıcısıyla aynı iş (KR)."""
    sessions, scope = _tenant_scope(app_engine)
    pack = load_pack(get_ops_settings().catalog_dir / "guardrails" / "kvkk.yaml")
    return build_guardrail_reconciler(http, sessions, scope, pack, get_ops_settings())


def build_package_publisher(ops_engine: AsyncEngine) -> PackagePublisher:
    """Ajan paketi yayımı (MP adım 2): katalogu `hisar_ops` yazar; içerik yalnızca açık anahtarla mühürlenir."""
    key = get_ops_settings().marketplace_seal_public_key
    if not key:
        raise RuntimeError("MARKETPLACE_SEAL_PUBLIC_KEY yok (make marketplace-keys)")
    directory = PgOpsDirectory(ops_engine)

    async def tenant_ids(slugs: tuple[str, ...]) -> dict[str, UUID]:
        return {r["slug"]: r["tenant_id"] for r in await directory.list() if r["slug"] in slugs}
    return PackagePublisher(PgCatalogWriter(ops_engine), SealedBox(key), tenant_ids)


def build_mcp(http: httpx.AsyncClient, app_engine: AsyncEngine) -> McpService:
    s = get_ops_settings()
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    return McpService(PgTenantScope(sessions, load_defaults(s.limits_file), audit=PgAuditLog, approvals=PgApprovals,
                                    idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables,
                         connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables),
                      LiteLLMMcp(http, base_url=s.litellm_base_url,
                                 master_key=required(s.litellm_master_key, "LITELLM_MASTER_KEY")),
                      SystemResolver(), load_mcp_catalog(s.catalog_dir / "mcp" / "catalog.yaml"), s.mcp_dev_host_set)


def build_pricing(http: httpx.AsyncClient, ops_engine: AsyncEngine) -> PricingService:
    """Liste fiyatı (ADR-030 eki): geçmiş hisar_ops ile, model listesi LiteLLM veritabanına."""
    s = get_ops_settings()
    return PricingService(catalog(s.models_file, s.model_backend), PgModelPriceLog(ops_engine),
                          LiteLLMModels(http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or ""))


# --- konsol (istek başına) ---------------------------------------------------------------------------

def _oidc(request: Request) -> KeycloakOIDC:
    state = request.app.state
    if state.ops_oidc is None:          # JWKS önbelleği süreç boyunca tek nesnede
        s = get_ops_settings()
        state.ops_oidc = KeycloakOIDC(
            state.http, public_url=s.keycloak_public_url, internal_url=s.keycloak_backchannel_url,
            realm=s.keycloak_ops_realm, client_id=s.kc_ops_client_id, client_secret=s.kc_ops_client_secret or "",
            redirect_uri=s.ops_callback_url, post_logout_uri=f"{s.ops_url}/",
            scope="openid email profile", prompt="login")     # her girişte parola + OTP (amr, ADR-029)
    return state.ops_oidc


def get_ops_auth_service(request: Request) -> LoginService:
    """Operatör girişi (M6: tek giriş servisi, operatör politikası — rol + ikinci etken)."""
    s, state = get_ops_settings(), request.app.state
    return LoginService(
        SingleRealm(_oidc(request)),
        RedisSessionStore(state.redis, s.ops_session_idle_s, s.ops_session_max_s, prefix=OPS_KEY_PREFIX),
        RedisLoginStateStore(state.redis, s.login_state_ttl_s, prefix=OPS_KEY_PREFIX),
        RedisRateLimiter(state.redis, prefix=OPS_KEY_PREFIX),
        state.limit_defaults[Limit.LOGIN_PER_MINUTE_PER_IP], OperatorOnly(),
    )


def get_ops_console(request: Request) -> OpsConsoleService:
    s, state = get_ops_settings(), request.app.state
    models = catalog(s.models_file, s.model_backend)
    litellm = LiteLLMAdmin(state.http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or "",
                           models=models)
    return OpsConsoleService(
        build_provisioning(state.http, state.app_engine), PgOpsDirectory(state.ops_engine),
        PgOpsMcpQueue(state.ops_engine), build_mcp(state.http, state.app_engine),
        LiteLLMUsage(state.http, s.litellm_base_url, s.litellm_master_key or ""),
        usage_model_label(models), teams=litellm, keys=litellm,
    )


def get_ops_health(request: Request) -> OpsHealthService:
    s, state = get_ops_settings(), request.app.state
    scope = _scope(state)
    return OpsHealthService(PgOpsDirectory(state.ops_engine),
                            AssistantHealthService(scope, s.assistant_run_retention_days, partial(datetime.now, UTC)),
                            HealthThresholds(s.ops_health_min_runs, s.ops_health_error_rate, s.ops_health_p95_ms,
                                             s.ops_health_not_found_rate))


def get_ops_limits(request: Request) -> OpsLimitsService:
    s, state = get_ops_settings(), request.app.state
    scope = _scope(state)
    models = catalog(s.models_file, s.model_backend)
    context = max(m.context for m in models.models.values() if m.customer and m.kind == ModelKind.CHAT)
    return OpsLimitsService(PgOpsDirectory(state.ops_engine), scope, state.limit_defaults,
                            build_provisioning(state.http, state.app_engine), context,
                            getattr(state, "limit_hints", None))


def get_ops_sso(request: Request) -> OpsSsoService:
    s, state = get_ops_settings(), request.app.state
    scope = _scope(state)
    # Kurumun sağlayıcısı kendi realm'inde (YT1): realm'i açan hisar-provisioner yönetir
    return OpsSsoService(PgOpsDirectory(state.ops_engine), scope, KeycloakRealmSso(build_realms(state.http)),
                         SystemResolver(), s.sso_dev_host_set)


def get_pricing(request: Request) -> Pricing:
    return build_pricing(request.app.state.http, request.app.state.ops_engine)


def get_template_catalog(request: Request) -> TemplateCatalogService:
    """Şablon kataloğu (SK): yerleşik şablonlar ve skill'ler açılışta dosyadan, yazma `hisar_ops` ile."""
    state = request.app.state
    directory = PgOpsDirectory(state.ops_engine)

    async def tenants() -> dict[str, UUID]:
        return {r["slug"]: r["tenant_id"] for r in await directory.list()}
    return TemplateCatalogService(PgTemplateCatalogStore(state.ops_engine), state.catalog, frozenset(state.skills),
                                  state.limit_defaults[Limit.TOOLS_PER_ASSISTANT], tenants)


def get_ops_capacity(request: Request) -> OpsCapacityService:
    """Kokpitin canlı kapasitesi: kapı Redis'te (ajan servislerinin ortak kapısı); ops kullanıcısı salt okur."""
    state = request.app.state
    redis = getattr(state, "redis", None)
    return OpsCapacityService(PgOpsDirectory(state.ops_engine), _scope(state),
                              RedisGateProbe(redis) if redis is not None else None)


def get_central_lexicon(request: Request) -> CentralLexiconAdmin:
    """Merkezi telaffuz sözlüğü (ADR-088 ek): yazma `hisar_ops` ile, işlem kaydıyla."""
    return CentralLexiconService(PgCentralLexiconStore(request.app.state.ops_engine))


def get_central_wait_phrases(request: Request) -> CentralWaitPhrasesAdmin:
    """Bekleme ifadeleri (göç 0096): merkezi varsayılanlar, yazma `hisar_ops` ile."""
    return CentralWaitPhrasesService(PgCentralWaitPhrases(request.app.state.ops_engine))
