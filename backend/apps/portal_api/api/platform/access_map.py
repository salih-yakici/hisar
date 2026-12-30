"""Uç düzeyi erişim haritası (YT, ADR-092; ANAYASA §7.18): her kurum ucu izinlere bağlı. `current_principal` ucu
çalıştırmadan önce uygular; haritada olmayan uç reddedilir (kapalı varsayılan). CI: her kurum ucu haritada, haritadaki
her uç var (`tests/test_access_map.py`).

`MEMBER` (rolsüz, kurumun her kullanıcısına açık) yalnızca kimlik uçlarında (TL 2026-11-18): üyenin işleri de
(`conversations.chat.use`, `harness.tasks.create`, `voice.use` …) izne bağlı ki her rol kodsuz tanımlanabilsin.
Kapıda yalnızca kaynağa bakmadan gereken izin durur; kaynağa göre değişen denetim (taslakla sohbet, kalıcı silme,
onayın türüne göre izni, sahiplik) serviste kalır. İzinlerin hepsi gerekir; yönetme okumayı kapsar
(`hisar_core.permissions.IMPLIES`).

İlk hâli ölçümle çıkarıldı (2026-11-17): portal API testleri koşarken her ucun koşulsuz istediği izinler kaydedildi.
Uzun yol kümeleri ayrı dosyada: `/assistants` ve `/skills` `access_map_assistants.py`, `/voice` `access_map_voice.py`.
"""
from apps.portal_api.api.platform.access_map_assistants import ASSISTANT_ACCESS
from apps.portal_api.api.platform.access_map_voice import VOICE_ACCESS
from hisar_core.permissions import Perm

MEMBER: tuple[Perm, ...] = ()

ACCESS: dict[str, tuple[Perm, ...]] = {
    **ASSISTANT_ACCESS,
    **VOICE_ACCESS,
    # /actions
    "GET /actions/{action_id}/second-approval": (Perm.CHAT_USE,),
    "POST /actions/{action_id}/second-approval": (Perm.CHAT_USE,),
    # /activity
    "GET /activity": (Perm.ANALYTICS_VIEW,),
    # /api-keys
    "GET /api-keys": (Perm.API_KEYS_VIEW,),
    "POST /api-keys": (Perm.API_KEYS_MANAGE,),
    "DELETE /api-keys/{key_id}": (Perm.API_KEYS_MANAGE,),
    # /catalog
    "GET /catalog/assistants": (Perm.ASSISTANTS_VIEW,),
    "GET /catalog/skills": (Perm.CATALOG_VIEW,),
    "GET /catalog/skills/platform": (Perm.CATALOG_VIEW,),
    # /change-requests
    "GET /change-requests": (Perm.APPROVALS_REVIEW,),
    "GET /change-requests/{request_id}": (Perm.APPROVALS_REVIEW,),
    "POST /change-requests/{request_id}/approve": (Perm.APPROVALS_REVIEW,),
    "POST /change-requests/{request_id}/reject": (Perm.APPROVALS_REVIEW,),
    "POST /change-requests/{request_id}/withdraw": MEMBER,
    # /chat
    "POST /chat": (Perm.CHAT_USE,),
    "POST /chat/attachments": (Perm.CHAT_USE,),
    "DELETE /chat/attachments/{attachment_id}": (Perm.CHAT_USE,),
    "POST /chat/stream": (Perm.CHAT_USE,),
    # /chat-preferences (GDS: kişinin genel sohbet tercihi)
    "GET /chat-preferences": (Perm.CHAT_USE,),
    "PUT /chat-preferences": (Perm.CHAT_USE,),
    # /collections
    "GET /collections": (Perm.COLLECTIONS_VIEW,),
    "POST /collections": (Perm.COLLECTIONS_MANAGE,),
    "DELETE /collections/{collection_id}": (Perm.COLLECTIONS_VIEW,),   # YT3: silme izni ya da siler serviste
    "PATCH /collections/{collection_id}": (Perm.COLLECTIONS_VIEW,),   # YT3: düzenler / erişim serviste
    "POST /collections/{collection_id}/archive": (Perm.COLLECTIONS_VIEW,),
    "GET /collections/{collection_id}/archive-impact": (Perm.COLLECTIONS_VIEW,),
    "POST /collections/{collection_id}/chat": (Perm.CHAT_USE,),
    "POST /collections/{collection_id}/chat/stream": (Perm.CHAT_USE,),
    "GET /collections/{collection_id}/documents": (Perm.COLLECTIONS_VIEW,),
    "POST /collections/{collection_id}/documents": (Perm.COLLECTIONS_VIEW,),   # YT3: düzenler serviste
    "POST /collections/{collection_id}/search": (Perm.COLLECTIONS_VIEW,),
    "GET /collections/{collection_id}/trash": (Perm.COLLECTIONS_VIEW,),
    "POST /collections/{collection_id}/unarchive": (Perm.COLLECTIONS_VIEW,),
    # /conversations
    "DELETE /conversations": (Perm.CHAT_USE,),
    "GET /conversations": (Perm.CHAT_USE,),
    "DELETE /conversations/{conversation_id}": (Perm.CHAT_USE,),
    "GET /conversations/{conversation_id}": (Perm.CHAT_USE,),
    "GET /conversations/{conversation_id}/messages/{seq}/steps": (Perm.CHAT_USE,),
    "DELETE /conversations/{conversation_id}/messages/{seq}/feedback": (Perm.CHAT_USE,),
    "PUT /conversations/{conversation_id}/messages/{seq}/feedback": (Perm.CHAT_USE,),
    # /documents
    "DELETE /documents/{document_id}": (Perm.COLLECTIONS_VIEW,),     # YT3: düzenler serviste
    "GET /documents/{document_id}/content": (Perm.COLLECTIONS_VIEW,),
    "POST /documents/{document_id}/restore": (Perm.COLLECTIONS_VIEW,),
    # /files
    "GET /files/{file_id}": (Perm.CHAT_USE,),
    # /guardrails
    "GET /guardrails/activity": (Perm.GUARDRAILS_VIEW,),
    "POST /guardrails/check": (Perm.GUARDRAILS_MANAGE,),
    "GET /guardrails/floor": (Perm.GUARDRAILS_VIEW,),
    "PUT /guardrails/floor": (Perm.GUARDRAILS_FLOOR,),                # KS: taban yalnızca kurum sahibi
    "PUT /guardrails/protection": (Perm.GUARDRAILS_FLOOR,),           # KYR: korumayı tamamen kapat, taban izniyle
    "GET /guardrails/profiles": (Perm.GUARDRAILS_VIEW,),
    "POST /guardrails/profiles": (Perm.GUARDRAILS_MANAGE,),
    "DELETE /guardrails/profiles/{profile_id}": (Perm.GUARDRAILS_MANAGE,),
    "GET /guardrails/profiles/{profile_id}": (Perm.GUARDRAILS_VIEW,),
    "PUT /guardrails/profiles/{profile_id}": (Perm.GUARDRAILS_MANAGE,),
    "POST /guardrails/profiles/{profile_id}/default": (Perm.GUARDRAILS_MANAGE,),
    "GET /guardrails/status": (Perm.GUARDRAILS_VIEW,),
    # /marketplace
    "GET /marketplace/installations": (Perm.MARKETPLACE_VIEW,),
    "POST /marketplace/installations": (Perm.MARKETPLACE_MANAGE,),
    "DELETE /marketplace/installations/{slug}": (Perm.MARKETPLACE_MANAGE,),
    "GET /marketplace/installations/{slug}": (Perm.MARKETPLACE_VIEW,),
    "PUT /marketplace/installations/{slug}/config": (Perm.MARKETPLACE_MANAGE,),
    "POST /marketplace/installations/{slug}/upgrade": (Perm.MARKETPLACE_MANAGE,),
    "PUT /marketplace/installations/{slug}/access": (Perm.MARKETPLACE_MANAGE,),
    "GET /marketplace/packages": (Perm.MARKETPLACE_VIEW,),
    "GET /marketplace/packages/{package}": (Perm.MARKETPLACE_VIEW,),
    # /mcp
    "POST /mcp/api/connections": (Perm.CONNECTIONS_MANAGE,),
    "GET /mcp/api/connections/{connection_id}": (Perm.CONNECTIONS_VIEW,),
    "PUT /mcp/api/connections/{connection_id}/credentials": (Perm.CONNECTIONS_MANAGE,),
    "POST /mcp/api/connections/{connection_id}/operations": (Perm.CONNECTIONS_MANAGE,),
    "DELETE /mcp/api/connections/{connection_id}/operations/{name}": (Perm.CONNECTIONS_MANAGE,),
    "PUT /mcp/api/connections/{connection_id}/operations/{name}": (Perm.CONNECTIONS_MANAGE,),
    "POST /mcp/api/connections/{connection_id}/try": (Perm.CONNECTIONS_MANAGE,),
    "POST /mcp/api/preview": (Perm.CONNECTIONS_MANAGE,),
    "GET /mcp/catalog": (Perm.CONNECTIONS_LINK,),
    "GET /mcp/connections": (Perm.CONNECTIONS_VIEW,),
    "POST /mcp/connections": (Perm.CONNECTIONS_MANAGE,),
    "DELETE /mcp/connections/{connection_id}": (Perm.CONNECTIONS_MANAGE,),
    "PATCH /mcp/connections/{connection_id}": (Perm.CONNECTIONS_MANAGE,),
    "PUT /mcp/connections/{connection_id}/access": (Perm.CONNECTIONS_MANAGE,),
    "POST /mcp/connections/{connection_id}/check": (Perm.CONNECTIONS_MANAGE,),
    "PUT /mcp/connections/{connection_id}/credentials": (Perm.CONNECTIONS_MANAGE,),
    "DELETE /mcp/connections/{connection_id}/oauth": (Perm.CONNECTIONS_LINK,),
    "POST /mcp/connections/{connection_id}/oauth/revoke-all": (Perm.CONNECTIONS_MANAGE,),
    "GET /mcp/connections/{connection_id}/tools": (Perm.CONNECTIONS_VIEW,),
    "PUT /mcp/connections/{connection_id}/tools": (Perm.CONNECTIONS_MANAGE,),
    "GET /mcp/my-links": (Perm.CONNECTIONS_LINK,),
    "GET /mcp/oauth/callback": MEMBER,
    "POST /mcp/oauth/start": (Perm.CONNECTIONS_LINK,),
    "GET /mcp/rules": (Perm.CONNECTIONS_VIEW,),
    "POST /mcp/rules": (Perm.TOOL_RULES_MANAGE,),
    "PUT /mcp/rules/order": (Perm.TOOL_RULES_MANAGE,),
    "POST /mcp/rules/test": (Perm.TOOL_RULES_MANAGE,),
    "DELETE /mcp/rules/{rule_id}": (Perm.TOOL_RULES_MANAGE,),
    "PUT /mcp/rules/{rule_id}": (Perm.TOOL_RULES_MANAGE,),
    "GET /mcp/tool-labels": (Perm.CONNECTIONS_LINK,),
    # /memory
    "DELETE /memory": (Perm.MEMORY_PERSONAL,),
    "GET /memory": (Perm.MEMORY_PERSONAL,),
    "GET /memory/settings": (Perm.MEMORY_PERSONAL,),
    "PUT /memory/settings": (Perm.MEMORY_PERSONAL,),
    "DELETE /memory/{key}": (Perm.MEMORY_PERSONAL,),
    "PUT /memory/{key}": (Perm.MEMORY_PERSONAL,),
    # /models
    "GET /models": (Perm.CATALOG_VIEW,),
    # /playground
    "GET /playground/models": (Perm.CATALOG_VIEW,),
    # /presentation-templates (SM: kurum sunum şablonları)
    "GET /presentation-templates": (Perm.DOCGEN_TEMPLATES_MANAGE,),
    "POST /presentation-templates": (Perm.DOCGEN_TEMPLATES_MANAGE,),
    "GET /presentation-templates/{template_id}": (Perm.DOCGEN_TEMPLATES_MANAGE,),
    "PATCH /presentation-templates/{template_id}": (Perm.DOCGEN_TEMPLATES_MANAGE,),
    "DELETE /presentation-templates/{template_id}": (Perm.DOCGEN_TEMPLATES_MANAGE,),
    "PUT /presentation-templates/{template_id}/logo": (Perm.DOCGEN_TEMPLATES_MANAGE,),
    "DELETE /presentation-templates/{template_id}/logo": (Perm.DOCGEN_TEMPLATES_MANAGE,),
    # /projects (KPA, PPY: kişisel projeler; projedeki yetki, `share_org` ve kurum kısıtı serviste)
    "GET /projects": (Perm.CHAT_USE,),
    "POST /projects": (Perm.CHAT_USE,),
    "POST /projects/share-candidates": (Perm.CHAT_USE,),
    "GET /projects/shared": (Perm.CHAT_USE,),
    "DELETE /projects/{project_id}": (Perm.CHAT_USE,),
    "GET /projects/{project_id}": (Perm.CHAT_USE,),
    "PATCH /projects/{project_id}": (Perm.CHAT_USE,),
    "GET /projects/{project_id}/prompts": (Perm.CHAT_USE,),
    "POST /projects/{project_id}/prompts": (Perm.CHAT_USE,),
    "DELETE /projects/{project_id}/prompts/{prompt_id}": (Perm.CHAT_USE,),
    "PATCH /projects/{project_id}/prompts/{prompt_id}": (Perm.CHAT_USE,),
    "GET /projects/{project_id}/shares": (Perm.CHAT_USE,),
    "PUT /projects/{project_id}/shares": (Perm.CHAT_USE,),
    "DELETE /projects/{project_id}/shares/me": (Perm.CHAT_USE,),
    # /settings (YT2: kurum rolleri ve grupları; K4 ayrıntısı — rolün izinleri, kendi erişimi — serviste)
    "GET /settings/groups": (Perm.USERS_VIEW,),
    "POST /settings/groups": (Perm.GROUPS_MANAGE,),
    "DELETE /settings/groups/{name:path}": (Perm.GROUPS_MANAGE,),
    "GET /settings/groups/{name:path}/members": (Perm.USERS_VIEW,),
    "DELETE /settings/groups/{name:path}/members/{user_id}": (Perm.GROUPS_MANAGE,),
    "PUT /settings/groups/{name:path}/members/{user_id}": (Perm.GROUPS_MANAGE,),
    "PUT /settings/groups/{name:path}/roles": (Perm.GROUPS_MANAGE,),
    "GET /settings/groups/{name:path}/sso": (Perm.SSO_VIEW,),
    "PUT /settings/groups/{name:path}/sso": (Perm.SSO_GROUPS, Perm.GROUPS_MANAGE),
    "GET /settings/access-history": (Perm.ROLES_VIEW,),
    "GET /settings/permissions": (Perm.ROLES_VIEW,),
    "GET /settings/roles": (Perm.ROLES_VIEW,),
    "POST /settings/roles": (Perm.ROLES_MANAGE,),
    "DELETE /settings/roles/{key}": (Perm.ROLES_MANAGE,),
    "PUT /settings/roles/{key}": (Perm.ROLES_MANAGE,),
    "GET /settings/roles/{key}/assignments": (Perm.ROLES_VIEW,),
    "DELETE /settings/roles/{key}/users/{user_id}": (Perm.USERS_MANAGE,),
    "PUT /settings/roles/{key}/users/{user_id}": (Perm.USERS_MANAGE,),
    # KAY (ADR-112): koşu ayrıntısı ayarı; bu izin içeriği göstermez (o `analytics.run_detail.view`)
    "GET /settings/run-detail": (Perm.RUN_DETAIL_SETTINGS,),
    "PUT /settings/run-detail": (Perm.RUN_DETAIL_SETTINGS,),
    # /status
    "GET /status": MEMBER,
    # /tasks
    "GET /tasks": (Perm.TASKS_CREATE,),
    "POST /tasks": (Perm.TASKS_CREATE,),
    "GET /tasks/approvals": (Perm.TASKS_CREATE,),
    "POST /tasks/approvals/{run_id}/{action_id}": (Perm.TASKS_CREATE,),
    "POST /tasks/full-autonomy/stop": (Perm.TASK_AUTONOMY,),
    "GET /tasks/limits": (Perm.TASKS_CREATE,),
    "PUT /tasks/limits/{key}": (Perm.TASK_LIMITS,),
    "POST /tasks/limits/{key}/reset": (Perm.TASK_LIMITS,),
    "GET /tasks/settings": (Perm.TASKS_CREATE,),
    "PUT /tasks/settings": (Perm.TASK_FULL_AUTONOMY,),
    "POST /tasks/stop-all": (Perm.TASKS_MANAGE_ALL,),
    "GET /tasks/weekly": (Perm.TASKS_CREATE,),
    "DELETE /tasks/{task_id}": (Perm.TASKS_CREATE,),
    "GET /tasks/{task_id}": (Perm.TASKS_CREATE,),
    "PUT /tasks/{task_id}": (Perm.TASKS_CREATE,),
    "POST /tasks/{task_id}/apply": (Perm.TASKS_CREATE,),
    "GET /tasks/{task_id}/autonomy": (Perm.TASKS_CREATE,),
    "POST /tasks/{task_id}/autonomy": (Perm.TASKS_CREATE,),
    "GET /tasks/{task_id}/memory": (Perm.TASKS_CREATE,),
    "DELETE /tasks/{task_id}/memory/{key}": (Perm.TASKS_CREATE,),
    "POST /tasks/{task_id}/pause": (Perm.TASKS_CREATE,),
    "POST /tasks/{task_id}/resume": (Perm.TASKS_CREATE,),
    "POST /tasks/{task_id}/run": (Perm.TASKS_CREATE,),
    "GET /tasks/{task_id}/runs": (Perm.TASKS_CREATE,),
    "GET /tasks/{task_id}/runs/{run_id}/transcript": (Perm.TASKS_CREATE,),
    "POST /tasks/{task_id}/trigger": (Perm.TASKS_CREATE,),
    # /tenants/me
    "GET /tenants/me": MEMBER,
    "PUT /tenants/me/timezone": (Perm.SETTINGS_MANAGE,),
    "PUT /tenants/me/logo": (Perm.SETTINGS_MANAGE,),
    "DELETE /tenants/me/logo": (Perm.SETTINGS_MANAGE,),
    "GET /tenants/me/logo.webp": (Perm.CHAT_USE,),
    "GET /tenants/me/agent-settings": (Perm.CHAT_USE,),
    "PUT /tenants/me/agent-settings": (Perm.ASSISTANTS_MANAGE,),
    "GET /tenants/me/general-assistant": (Perm.CHAT_USE,),
    "PUT /tenants/me/general-assistant": (Perm.ASSISTANTS_MANAGE,),
    "POST /tenants/me/general-assistant/setup": (Perm.ASSISTANTS_MANAGE,),
    "GET /tenants/me/general-assistant/collections": (Perm.ASSISTANTS_MANAGE,),
    "PUT /tenants/me/general-assistant/collections": (Perm.ASSISTANTS_MANAGE,),
    "GET /tenants/me/publish-rules": (Perm.ASSISTANTS_PUBLISH,),
    "PUT /tenants/me/publish-rules": (Perm.ASSISTANTS_PUBLISH,),
    "GET /tenants/me/question-insights": (Perm.INSIGHTS_VIEW,),
    "PUT /tenants/me/question-insights": (Perm.INSIGHTS_MANAGE, Perm.INSIGHTS_VIEW),
    "GET /tenants/me/sandbox-domains": (Perm.SANDBOX_DOMAINS_VIEW,),
    "POST /tenants/me/sandbox-domains": (Perm.SANDBOX_DOMAINS_MANAGE,),
    "POST /tenants/me/sandbox-domains/bulk": (Perm.SANDBOX_DOMAINS_MANAGE,),
    "DELETE /tenants/me/sandbox-domains/{domain_id}": (Perm.SANDBOX_DOMAINS_MANAGE,),
    "GET /tenants/me/sandbox-internet": (Perm.SANDBOX_DOMAINS_VIEW,),
    "PUT /tenants/me/sandbox-internet": (Perm.SANDBOX_DOMAINS_MANAGE,),
    "DELETE /tenants/me/sso": (Perm.SSO_MANAGE,),
    "GET /tenants/me/sso": (Perm.SSO_VIEW,),
    "PUT /tenants/me/sso": (Perm.SSO_MANAGE, Perm.SSO_VIEW),
    "PUT /tenants/me/sso/enabled": (Perm.SSO_MANAGE,),
    "POST /tenants/me/sso/submit": (Perm.SSO_MANAGE, Perm.SSO_VIEW),
    "POST /tenants/me/sso/verify-domain": (Perm.SSO_MANAGE, Perm.SSO_VIEW),
    # GY 9e: kurumun sunum anahtarı (okuma `/tenants/me` kısıtlarından); sunum şablonlarını yönetenin izni
    "PUT /tenants/me/presentations": (Perm.DOCGEN_TEMPLATES_MANAGE,),
    # GR (K4): kurumun sohbette resim anahtarı (okuma `/tenants/me` kısıtlarından); kurum ayarlarının izni
    "PUT /tenants/me/image-input": (Perm.SETTINGS_MANAGE,),
    # DYS (ADR-076 eki): kurumun araç sınırları; okuma asistan düzenleyenin, değiştirme görev ayarlarının izniyle
    "GET /tenants/me/tool-limits": (Perm.ASSISTANTS_MANAGE,),
    "PUT /tenants/me/tool-limits/{key}": (Perm.TASK_LIMITS,),
    "POST /tenants/me/tool-limits/{key}/reset": (Perm.TASK_LIMITS,),
    "GET /tenants/me/wait-phrases": (Perm.VOICE_USE,),
    "DELETE /tenants/me/wait-phrases/{kind}": (Perm.ASSISTANTS_MANAGE,),
    "PUT /tenants/me/wait-phrases/{kind}": (Perm.ASSISTANTS_MANAGE,),
    # WA (ADR-107): kurumun web araması ayarı (uçlar adım 2, harness). Okuma asistan düzenleyenin (sihirbazdaki "kurum
    # kapalı" notu); değiştirme kurum ayarının izniyle (kişi bütçesiyle aynı, `harness.tasks.limits`)
    "GET /tenants/me/web-search": (Perm.ASSISTANTS_VIEW,),
    "PUT /tenants/me/web-search": (Perm.TASK_LIMITS,),
    "GET /tenants/me/webhooks": (Perm.WEBHOOKS_VIEW,),
    "POST /tenants/me/webhooks": (Perm.WEBHOOKS_MANAGE,),
    "DELETE /tenants/me/webhooks/{webhook_id}": (Perm.WEBHOOKS_MANAGE,),
    "POST /tenants/me/webhooks/{webhook_id}/activate": (Perm.WEBHOOKS_MANAGE,),
    "GET /tenants/me/webhooks/{webhook_id}/deliveries": (Perm.WEBHOOKS_VIEW,),
    "POST /tenants/me/webhooks/{webhook_id}/rotate": (Perm.WEBHOOKS_MANAGE,),
    "POST /tenants/me/webhooks/{webhook_id}/test": (Perm.WEBHOOKS_MANAGE,),
    # /usage
    "GET /usage": (Perm.ANALYTICS_VIEW,),
    "GET /usage/assistant-health": (Perm.ANALYTICS_VIEW,),
    "GET /usage/assistants/{slug}": (Perm.ANALYTICS_VIEW,),
    "GET /usage/end-users": (Perm.ANALYTICS_VIEW,),
    "GET /usage/limits": (Perm.ANALYTICS_VIEW,),
    "PUT /usage/limits/{key}": (Perm.TASK_LIMITS,),
    "POST /usage/limits/{key}/reset": (Perm.TASK_LIMITS,),
    "GET /usage/me": MEMBER,
    "GET /usage/patterns": (Perm.ANALYTICS_VIEW,),
    "GET /usage/runs": (Perm.ANALYTICS_VIEW,),
    "GET /usage/runs/{run_id}": (Perm.ANALYTICS_VIEW,),
    "GET /usage/runs/{run_id}/detail": (Perm.RUN_DETAIL_VIEW,),
    "GET /usage/users": (Perm.ANALYTICS_VIEW,),
    "GET /usage/value": (Perm.ANALYTICS_VIEW,),
    "PUT /usage/value/{assistant_id}": (Perm.VALUE_MANAGE,),
    # /users
    "GET /users": (Perm.USERS_VIEW,),
    "POST /users": (Perm.USERS_MANAGE,),
    "DELETE /users/{user_id}": (Perm.USERS_MANAGE,),
    "PATCH /users/{user_id}": (Perm.USERS_MANAGE,),
    "GET /users/{user_id}/access": (Perm.ROLES_VIEW,),
}

# Kaynak kademeli uçlar (YT3 §4): kapıda modülün `*.view` izni durur, kaynak başına karar serviste — kullanamıyorsa
# 404 (varlık sızmaz), kullanıp kademesi yetmiyorsa 403. Oluşturma ve erişim değiştirme `*.manage`'da kalır.
# Asistanda yayın / üretime alma / geri dönüş `düzenler` ya da `studio.assistants.publish` (K8), sürümler `görür`.
RESOURCE_LEVEL: frozenset[str] = frozenset({
    "PATCH /collections/{collection_id}",
    "GET /collections/{collection_id}/documents",
    "POST /collections/{collection_id}/documents",
    "GET /documents/{document_id}/content",
    "DELETE /documents/{document_id}",
    "POST /collections/{collection_id}/archive",
    "POST /collections/{collection_id}/unarchive",
    "GET /collections/{collection_id}/archive-impact",
    "DELETE /collections/{collection_id}",
    "GET /collections/{collection_id}/trash",
    "POST /documents/{document_id}/restore",
    "DELETE /assistants/{assistant_id}",
    "GET /assistants/{assistant_id}",
    "GET /assistants/{assistant_id}/dependencies",
    *(f"{m} /assistants/{{assistant_id}}{p}" for m, p in (
        ("PUT", ""), ("POST", "/archive"), ("POST", "/unarchive"), ("GET", "/archive-impact"),
        ("PUT", "/avatar"), ("DELETE", "/avatar"), ("POST", "/avatar/upload"), ("GET", "/avatar.webp"),
        ("GET", "/embed"), ("PUT", "/embed"), ("POST", "/embed/preview"),
        ("GET", "/publish-check"), ("POST", "/publish"), ("GET", "/promote-check"), ("POST", "/promote"),
        ("GET", "/versions"), ("GET", "/versions/{version}"), ("POST", "/versions/{version}/restore"),
        ("GET", "/template-update"), ("POST", "/template-update"), ("POST", "/template-update/dismiss"),
    )),
})
