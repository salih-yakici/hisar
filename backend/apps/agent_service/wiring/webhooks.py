"""webhook-worker'ın teslimci kurucusu (ADR-048; SON D3). `infra.py`'den ayrı: webhook-worker'ın içe aktarma grafiği
yalnızca teslimin bağımlılıklarını yürür, türetilen veritabanı rolleri de (`scripts.db_roles`) o kadar olur.
`AppState` almaz; oturum fabrikası ve kısıt varsayılanları açık parametre."""
from collections.abc import Mapping

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from apps.agent_service.config import AgentSettings
from hisar_core import durable
from hisar_core.crypto import make_crypto
from hisar_core.durable import JobsClient
from hisar_core.limits import Limit
from modules.harness.adapters.http_webhook_sender import HttpWebhookSender
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.contract import WEBHOOK_CLASS, WEBHOOK_WORKFLOW
from modules.harness.services.webhook_service import WebhookDeliverer, WebhookNotifier
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_limits import PgTenantLimits


def build_webhook_notifier(sessions: async_sessionmaker[AsyncSession], jobs: JobsClient) -> WebhookNotifier:
    """Olay kaynaklı teslimler (ADR-100): teslim kaydı ve teslim işi aynı transaction'da (istemciyi süreç kurar ve
    kapatır; yalnızca teslim iş akışını tanır — `webhook_jobs_client`)."""
    return WebhookNotifier(PgWebhooks(sessions, PgAuditLog, jobs))


def webhook_jobs_client() -> JobsClient:
    return durable.make_client(instances={WEBHOOK_WORKFLOW: WEBHOOK_CLASS})


def build_webhook_deliverer(sessions: async_sessionmaker[AsyncSession], limit_defaults: Mapping[Limit, int],
                            settings: AgentSettings) -> WebhookDeliverer:
    return WebhookDeliverer(PgWebhooks(sessions, PgAuditLog),
                            HttpWebhookSender(settings.webhook_proxy, settings.webhook_timeout_s),
                            PgTenantLimits(sessions, limit_defaults),
                            make_crypto("webhook", None))                # imza sırrı kasada şifreli (SG F1.7)
