"""LiteLLM yönetim geçidinin kuralları (SG F1.8, TL 2026-11-17 "kural denetimli ara geçit"; F0.3 bulgusu).

portal-api LiteLLM'in yönetim API'sine ana anahtarla değil `litellm-admin` üzerinden gider. Geçit yalnızca portalın
gerçekten kullandığı işlemleri geçirir ve gövdeyi denetler: anahtar yalnızca bir takıma bağlı üretilir (yönetici
anahtarı, `allowed_routes`, `user_role`, model listesi verilemez; tek istisna 5 dakikadan kısa, yalnızca bir MCP
sunucusuna izinli kullanıcı anahtarı), takıma yalnızca katalogdaki müşteri modelleri verilir, model kaydı yalnızca
`models.toml`'dan türetilen dağıtımla birebir aynıysa geçer (veri binadan çıkmaz: başka adrese yönlenen model
yazılamaz), MCP protokol ucunda yalnızca araç listeleme. Bilinmeyen her istek reddedilir.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, TypeGuard

MCP_PATH = re.compile(r"^/[A-Za-z0-9_.-]+/mcp/?$")
MCP_READ_METHODS = frozenset({"initialize", "notifications/initialized", "tools/list", "ping"})
KEY_FIELDS = frozenset({"team_id", "user_id", "duration", "key_alias", "max_budget", "rpm_limit", "tpm_limit",
                        "metadata", "object_permission"})
USER_KEY_MAX_S = 300

READ = {
    "/team/list", "/team/info", "/key/list", "/key/info", "/v2/model/info", "/team/daily/activity",
    "/tag/daily/activity", "/policies/list", "/policies/attachments/list", "/v2/guardrails/list",
}
# Bağlantı açma saga'sı (DZ3 A3): kayıt 400 dönerse sunucunun varlığı sorulur (yalnızca kimlikle okuma)
READ_PATTERNS = [re.compile(r"^/v1/mcp/server/[^/]+$")]
# Gövdesi serbest yazma işlemleri (MCP sunucu kaydı, koruma kuralı): içerik portalın işi, yetki yükseltmez
FREE_WRITES = [
    ("POST", re.compile(r"^/v1/mcp/server$")), ("PUT", re.compile(r"^/v1/mcp/server$")),
    ("DELETE", re.compile(r"^/v1/mcp/server/[^/]+$")),
    ("POST", re.compile(r"^/v1/mcp/server/[^/]+/oauth-user-credential$")),
    ("DELETE", re.compile(r"^/v1/mcp/server/[^/]+/oauth-user-credential$")),
    ("POST", re.compile(r"^/guardrails$")), ("POST", re.compile(r"^/guardrails/apply_guardrail$")),
    ("PUT", re.compile(r"^/guardrails/[^/]+$")),
    ("DELETE", re.compile(r"^/guardrails/[^/]+$")),
    ("POST", re.compile(r"^/policies$")), ("DELETE", re.compile(r"^/policies/name/[^/]+/all-versions$")),
    ("POST", re.compile(r"^/policies/attachments$")), ("DELETE", re.compile(r"^/policies/attachments/[^/]+$")),
    ("POST", re.compile(r"^/model/delete$")),
]


def _is_object(value: object) -> TypeGuard[dict[str, object]]:
    """İstek gövdesi (JSON) nesnesi; `hisar_core.json_values` domain açık listesinde değil (§4)."""
    return isinstance(value, dict)


def _is_array(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)


class DeniedError(Exception):
    """Geçidin reddi (değer içermez, yalnızca neden)."""


@dataclass(frozen=True)
class GateRules:
    deployments: frozenset[str] = field(default_factory=frozenset[str])   # canonical(model_name, litellm_params)
    customer_models: frozenset[str] = field(default_factory=frozenset[str])
    models: frozenset[str] = field(default_factory=frozenset[str])


def canonical(model_name: Any, litellm_params: Any) -> str:
    return json.dumps({"model_name": model_name, "litellm_params": litellm_params}, sort_keys=True)


def _fields(body: Any, allowed: set[str] | frozenset[str],
            required: set[str] | frozenset[str] = frozenset()) -> dict[str, object]:
    if not _is_object(body):
        raise DeniedError("gövde nesne değil")
    extra = set(body) - set(allowed)
    if extra:
        raise DeniedError(f"izinsiz alan: {', '.join(sorted(extra))}")
    missing = set(required) - set(body)
    if missing:
        raise DeniedError(f"eksik alan: {', '.join(sorted(missing))}")
    return body


def _models(body: dict[str, object], allowed: frozenset[str]) -> None:
    models = body.get("models")
    if models is not None and (not _is_array(models) or not set(models) <= allowed):
        raise DeniedError("katalog dışı model")


def _seconds(duration: Any) -> int | None:
    m = re.fullmatch(r"(\d+)s", str(duration or ""))
    return int(m.group(1)) if m else None


def _key_generate(body: Any) -> None:
    body = _fields(body, KEY_FIELDS)
    permission = body.get("object_permission")
    if permission is not None:
        _fields(permission, {"mcp_servers"})
    if body.get("team_id"):
        return
    # Takımsız tek istisna: kullanıcının MCP araç keşfi (2 dk, tek sunucu)
    seconds = _seconds(body.get("duration"))
    servers = permission.get("mcp_servers") if _is_object(permission) else None
    metadata = body.get("metadata")
    purpose = metadata.get("purpose") if _is_object(metadata) else None
    if not (seconds and seconds <= USER_KEY_MAX_S and _is_array(servers) and len(servers) == 1
            and purpose == "mcp-oauth" and body.get("user_id")):
        raise DeniedError("anahtar bir takıma bağlı olmalı")


def _model_write(body: Any, rules: GateRules, *, update: bool) -> None:
    body = _fields(body, {"model_name", "litellm_params", "model_info"}, {"model_name", "litellm_params"})
    if canonical(body["model_name"], body["litellm_params"]) not in rules.deployments:
        raise DeniedError("model kaydı katalogdaki dağıtımla aynı değil")


def check(method: str, path: str, body: Any, rules: GateRules) -> None:
    """Portalın isteği geçer mi; geçmezse `DeniedError`."""
    method = method.upper()
    if MCP_PATH.match(path):
        _check_mcp(method, body)
        return
    if method == "GET":
        if path in READ or any(p.match(path) for p in READ_PATTERNS):
            return
        raise DeniedError("izinsiz okuma")
    if any(m == method and p.match(path) for m, p in FREE_WRITES):
        return
    if method == "POST" and _check_post(path, body, rules):
        return
    if method == "PATCH" and re.fullmatch(r"/model/[^/]+/update", path):
        return _model_write(body, rules, update=True)
    raise DeniedError("izinsiz işlem")


def _check_mcp(method: str, body: Any) -> None:
    if method == "POST":
        calls: list[object] = body if _is_array(body) else [body]
        if not all(_is_object(c) and c.get("method") in MCP_READ_METHODS for c in calls):
            raise DeniedError("MCP ucunda yalnızca araç listeleme")
    elif method not in ("GET", "DELETE"):
        raise DeniedError("izinsiz MCP isteği")


_ID_ONLY = {"/team/block": "team_id", "/team/unblock": "team_id", "/key/block": "key", "/key/unblock": "key",
            "/key/delete": "keys"}


def _check_post(path: str, body: Any, rules: GateRules) -> bool:
    """Bilinen POST ucu: gövde denetlenir (geçmezse `DeniedError`), True. Bilinmeyen uç: False."""
    if path == "/key/generate":
        _key_generate(body)
    elif path == "/team/new":
        _models(_fields(body, {"team_alias", "metadata", "models"}, {"team_alias"}), rules.customer_models)
    elif path == "/team/update":
        _models(_fields(body, {"team_id", "models", "max_budget", "tpm_limit", "rpm_limit", "object_permission"},
                        {"team_id"}), rules.customer_models)
    elif path in _ID_ONLY:
        _fields(body, {_ID_ONLY[path]}, {_ID_ONLY[path]})
    elif path == "/key/update":
        _models(_fields(body, {"key", "models"}, {"key"}), rules.models)
    elif path == "/model/new":
        _model_write(body, rules, update=False)
    else:
        return False
    return True
