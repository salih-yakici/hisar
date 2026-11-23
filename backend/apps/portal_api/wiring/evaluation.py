"""portal-api bağlaması — evaluation (M6 adım 6): servislerin somut kurulumu. Altyapı sağlayıcıları
`apps/portal_api/dependencies.py`'de."""
from fastapi import Depends, Request

from apps.portal_api.adapters.evaluation import eval_scope
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import (
    AppState,
    get_assistant_gateway,
    get_call_keys,
    get_library,
    get_model_catalog,
    get_model_gateway,
    get_scope,
    tenant_scope,
)
from apps.portal_api.wiring.conversations import chat_calls
from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.archive import bounds_from
from hisar_core.crypto import make_crypto
from hisar_core.processes import PORTAL_APP
from hisar_core.ratelimit import RedisRateLimiter
from modules.conversations.adapters.agent_client import AgentModelChatClient, AgentServiceClient
from modules.conversations.contract import AssistantGateway, ModelGateway
from modules.conversations.services.chat_calls import CallSender
from modules.evaluation.adapters.runs_assistant_probe import RunsAssistantProbe
from modules.evaluation.adapters.spreadsheet_case_importer import SpreadsheetCaseImporter
from modules.evaluation.contract import Evaluations
from modules.evaluation.services.evaluation_service import EvaluationService
from modules.evaluation.services.runner import EvalRunner
from modules.harness.adapters.http_runs import HttpRuns
from modules.knowledge.contract import Library
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.redis_call_keys import RedisChatKeyStore
from modules.platform.contract import PORTAL_JOB_PURPOSE, CallKeys
from modules.studio.adapters.assistant_facts import AssistantFactsAdapter


def get_evaluation_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                           call_keys: CallKeys = Depends(get_call_keys),
                           assistants: AssistantGateway = Depends(get_assistant_gateway),
                           models: ModelGateway = Depends(get_model_gateway),
                           library: Library = Depends(get_library)) -> Evaluations:
    """evaluation modülü (H19): portalın kiracı işlemi; asistan çağrısı harness `Runs` + platform `CallKeys`
    (H20 adım 9, §15.23 kapandı), portal sohbetinden bağımsız."""
    importer = SpreadsheetCaseImporter(bounds_from(request.app.state.limit_defaults))
    probe = RunsAssistantProbe(chat_calls(request.app.state.skills, scope),
                               CallSender(call_keys, assistants, models, streaming=False))
    return EvaluationService(eval_scope(scope, AssistantFactsAdapter), importer, probe, library, PORTAL_APP,
                             get_portal_settings().eval_suggest_batch)


def build_eval_runner(state: AppState) -> EvalRunner:

    """İşçi için (istek yok): web ile aynı bağlama, uygulama durumundan."""
    s = get_portal_settings()
    scope = tenant_scope(state)
    issuer = LiteLLMAdmin(state.http, **s.litellm_admin_kwargs(),
                          models=get_model_catalog())
    store = RedisChatKeyStore(state.redis, make_crypto("call-keys", None))     # Redis'te şifreli (SG F1.7)
    # Oturumsuz işçi: kullanıcısız portal işi anahtarı (portal-job; yalnızca değerlendirme kanalı, SG F2 §10.1)
    sender = CallSender(CallKeysAdapter(issuer, store, RedisRateLimiter(state.redis), purpose=PORTAL_JOB_PURPOSE),
                        AgentServiceClient(HttpRuns(state.agent_http)),
                        AgentModelChatClient(state.http, s.agent_service_url, s.agent_timeout_s), streaming=False)
    return EvalRunner(eval_scope(scope, AssistantFactsAdapter),
                      RunsAssistantProbe(chat_calls(state.skills, scope), sender))
