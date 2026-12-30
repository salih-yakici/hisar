"""Kurum kısıtlarını operatör konsolundan yönetmek (ADR-032 › 3b, docs/11).

Kurallar `hisar_core.limits.LimitsService`'te (tek seferde en çok iki katı, gerekçe zorunlu, denetim kaydı);
burada yalnızca konsol görünümü ve model bağlamı tavanı. Platform varsayılanı (limits.toml) ve model bağlamı
(models.toml `context`) konsoldan DEĞİŞMEZ: biri kod incelemesiyle, diğeri GPU'da vLLM yeniden başlatılarak.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.limits.catalog import BOUNDS, FLAGS
from hisar_core.limits.service import MAX_INCREASE_FACTOR

# Modele giden bağlamla ilgili kısıtlar: modelin bağlamından büyük değer anlamsız
TOKEN_LIMITS = frozenset({Limit.REQUEST_INPUT_TOKENS, Limit.CHAT_HISTORY_TOKENS})
TEAM_LIMITS = frozenset({Limit.TEAM_TPM, Limit.TEAM_RPM})   # LiteLLM takımına da yazılır
GROUPS: dict[str, tuple[Limit, ...]] = {
    "chat": (Limit.CHAT_HISTORY_TOKENS, Limit.REQUEST_INPUT_TOKENS, Limit.REQUEST_OUTPUT_TOKENS,
             Limit.AGENT_MAX_TURNS, Limit.AGENT_TOOL_CALLS_PER_RUN, Limit.AGENT_CALLS_PER_TOOL, Limit.AGENT_CONCURRENCY,
             Limit.AGENT_QUEUE_WAIT_S, Limit.AGENT_QUEUE_WAIT_BACKGROUND_S,
             Limit.TOOL_CALL_TIMEOUT_S, Limit.CONTEXT_CHUNKS, Limit.CONTEXT_SUMMARY_TRIGGER_PCT,
             Limit.CONTEXT_SUMMARY_KEEP_PCT, Limit.CONTEXT_SUMMARY_TOKENS,
             Limit.PLAN_STEPS_PER_RUN, Limit.PLAN_TIMEOUT_S, Limit.PLAN_TOKEN_BUDGET, Limit.PLAN_ESCALATE_AFTER_CALLS,
             Limit.MEMORY_ENABLED,
             Limit.MEMORY_ITEMS_PER_SCOPE, Limit.MEMORY_NOTE_CHARS, Limit.MEMORY_RECALL_TOP_K,
             Limit.MEMORY_MIN_SCORE_PCT,
             Limit.MEMORY_RETENTION_DAYS,
             Limit.CONVERSATION_MESSAGES_MAX, Limit.CONVERSATION_RETENTION_DAYS, Limit.CONVERSATION_STEPS_CHARS,
             Limit.RUN_DETAIL_TEXT_CHARS, Limit.RUN_DETAIL_RUN_CHARS,
             Limit.CHAT_ATTACHMENT_MAX_BYTES, Limit.CHAT_ATTACHMENTS_PER_MESSAGE, Limit.CHAT_ATTACHMENT_CHARS,
             Limit.CHAT_ATTACHMENTS_PER_HOUR, Limit.CHAT_MESSAGE_MAX_CHARS, Limit.PROJECTS_PER_USER,
             Limit.PROJECT_INSTRUCTIONS_CHARS, Limit.PROJECT_PROMPTS_MAX, Limit.PROJECT_SHARES_MAX),
    "rate": (Limit.TEAM_TPM, Limit.TEAM_RPM, Limit.AGENT_CALLS_PER_MINUTE, Limit.SEARCH_PER_MINUTE,
             Limit.PROJECT_SHARE_SEARCH_PER_MINUTE, Limit.UPLOAD_PER_HOUR, Limit.EVAL_RUNS_PER_DAY,
             Limit.WEB_SEARCHES_PER_MONTH),
    "content": (Limit.COLLECTIONS_PER_TENANT, Limit.DOCUMENTS_PER_COLLECTION, Limit.DOCUMENT_MAX_BYTES,
                Limit.CHUNKS_PER_TENANT, Limit.ASSISTANTS_PER_TENANT, Limit.TOOLS_PER_ASSISTANT,
                Limit.SKILLS_PER_ASSISTANT,
                Limit.MCP_CONNECTIONS_PER_TENANT, Limit.MCP_PER_ASSISTANT,
                Limit.TOOLS_SELECTED_PER_RUN, Limit.GUARDRAIL_RULES_PER_TENANT,
                Limit.EVAL_CASES_PER_ASSISTANT, Limit.DELETED_RETENTION_DAYS),
    "account": (Limit.USERS_PER_TENANT, Limit.INVITES_PER_DAY, Limit.TENANT_ROLES_MAX, Limit.TENANT_GROUPS_MAX,
                Limit.ROLE_PERMISSIONS_MAX, Limit.GROUP_SSO_VALUES_MAX, Limit.GROUP_SSO_RULES_MAX,
                Limit.GROUP_DEPTH_MAX, Limit.RESOURCE_GROUPS_MAX, Limit.KEYS_PER_TENANT, Limit.KEY_CREATE_PER_DAY,
                Limit.USER_MONTHLY_TOKENS, Limit.USER_BUDGET_WARN_PCT, Limit.VALUE_MINUTES_PER_RUN),
    "tasks": (Limit.TASKS_PER_TENANT, Limit.TASKS_PER_USER, Limit.TASK_RUNS_PER_DAY, Limit.TASK_TRIGGERS_PER_HOUR,
              Limit.TASK_APPROVAL_TTL_S, Limit.TASK_FAILURES_TO_PAUSE, Limit.SUBTASKS_PER_RUN, Limit.RUN_TOKEN_BUDGET,
              Limit.SUBTASK_OUTPUT_CHARS, Limit.TASK_AUTO_WRITES_PER_RUN,
              Limit.TASK_AUTO_WRITES_PER_DAY, Limit.TASK_AUTO_DEDUPE_H, Limit.TASK_AUTO_FAILURES_TO_LOWER,
              Limit.TASK_AUTONOMY_MIN_SCORE, Limit.TASK_AUTONOMY_MAX_UNSTABLE_PCT, Limit.TASK_AUTONOMY_MIN_REPEATS,
              Limit.TASK_AUTONOMY_EVAL_MAX_AGE_DAYS, Limit.TASK_AUTONOMY_CASES_PER_TOOL, Limit.TASK_FULL_MIN_DAYS,
              Limit.TASK_FULL_MIN_AUTO_WRITES, Limit.TASK_FULL_MAX_FAILURE_PCT, Limit.TASK_FULL_MAX_LOWERINGS,
              Limit.TASK_FULL_MIN_SCORE, Limit.TASK_FULL_AUTONOMY_ALLOWED, Limit.TASK_TPM,
              Limit.TASK_RUN_MAX_SPEND_CENTS, Limit.TASK_MEMORY_ITEMS),
    "voice": (Limit.VOICE_CALL_RETENTION_DAYS, Limit.VOICE_CALL_ANALYSIS, Limit.VOICE_SPEAKER_CHECK,
              Limit.VOICE_SPEAKER_THRESHOLD_PCT, Limit.VOICE_SPEAKER_ENROLL_MS, Limit.VOICE_SPEAKER_WINDOW_MS,
              Limit.VOICE_SPEAKER_MIN_MS, Limit.VOICE_SPEAKER_REJECT_STREAK, Limit.VOICE_PREVIEWS_PER_HOUR),
}
# `web_search_allowed` (WA), `presentations_allowed` (GY), `image_input_allowed` (GR), `run_detail_allowed` ve
# `run_detail_retention_days` (KAY) hiçbir grupta değil: kurumun kararı (`TENANT_DECIDED`), konsolda değiştirilemez
HISTORY = 20


@dataclass(frozen=True)
class LimitRow:
    key: str
    group: str
    default: int
    override: int | None
    effective: int
    max_allowed: int              # tek seferde en çok (2× etkin değer; token kısıtlarında model bağlamı da)
    hint: str = ""                # ne işe yarar (limits.toml yorumu; konsolda ipucu ve arama)


@dataclass(frozen=True)
class LimitChange:
    key: str
    old: int | None
    new: int | None
    by: str
    reason: str
    reset: bool
    at: datetime


def group_of(limit: Limit) -> str | None:
    return next((g for g, keys in GROUPS.items() if limit in keys), None)


def max_allowed(limit: Limit, effective: int, model_context: int) -> int:
    if limit in FLAGS:
        return 1                  # bayrak: yalnızca 0 ya da 1 (sunucu kuralı); etkin 0 iken de açılabilsin (KV 1b)
    cap = effective * MAX_INCREASE_FACTOR if effective else 0
    if limit in BOUNDS:
        cap = min(cap, BOUNDS[limit][1])
    return min(cap, model_context) if limit in TOKEN_LIMITS else cap


def check_model_ceiling(limit: Limit, value: int, model_context: int) -> None:
    if limit in TOKEN_LIMITS and value > model_context:
        raise AppError("limit_above_model_context", 400,
                       f"{limit.value}: {value} modelin bağlamından ({model_context} token) büyük olamaz")


def editable(key: str) -> Limit:
    try:
        limit = Limit(key)
    except ValueError:
        raise AppError("not_found", 404, "Bilinmeyen kısıt") from None
    if group_of(limit) is None:
        raise AppError("limit_not_tenant_scoped", 400, f"{key} kurum bazında değiştirilemez")
    return limit
