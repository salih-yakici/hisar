"""platform sözleşme sahtesi: `FakeApiKeyGateway` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

import secrets
from datetime import UTC, datetime

from hisar_core.errors import AppError
from modules.platform.domain.api_key import ApiKey


class FakeApiKeyGateway:
    """ApiKeyGateway: LiteLLM'in davranışını taklit eder (ad tüm sistemde benzersiz, özetle erişim)."""

    month_spend = 0.0

    async def team_spend(self, team_id: str) -> float:
        return self.month_spend

    def __init__(self) -> None:
        self.keys: dict[str, ApiKey] = {}
        self.aliases: set[str] = set()
        self.create_calls = 0
        self.fail_next = False
        self.chat_secrets: dict[str, tuple[str, tuple[str, ...], int]] = {}
        self.secrets: dict[str, tuple[str, str]] = {}          # ham müşteri anahtarı → (kimlik, tenant_id)
        self.embed_meta: dict[str, tuple[str, bool]] = {}      # gömme anahtarı → (asistan, kısıtlı)

    async def list_keys(self, team_id: str) -> list[ApiKey]:
        return [k for k in self.keys.values() if k.team_id == team_id]

    async def get_key(self, key_id: str) -> ApiKey | None:
        return self.keys.get(key_id)

    async def create_key(self, team_id, tenant_id, slug, name, max_budget, rpm_limit):
        if self.fail_next:
            self.fail_next = False
            raise AppError("gateway_unavailable", 502, "x")
        if f"{slug}/{name}" in self.aliases:
            raise AppError("key_name_taken", 409, "x")
        self.create_calls += 1
        self.aliases.add(f"{slug}/{name}")
        secret = "sk-" + secrets.token_urlsafe(12)
        key = ApiKey(secrets.token_hex(16), team_id, name, f"sk-...{secret[-4:]}", max_budget, rpm_limit,
                     0.0, False, datetime.now(UTC))
        self.keys[key.id] = key
        self.secrets[secret] = (key.id, str(tenant_id))
        self.__dict__.setdefault("alias_of", {})[key.id] = f"{slug}/{name}"
        return key, secret

    async def verify_secret(self, secret):
        from modules.platform.domain.api_key import VerifiedKey
        if secret in self.secrets:
            key_id, tenant = self.secrets[secret]
        elif secret in self.chat_secrets:
            key_id, tenant = self.chat_secrets[secret][0], None
        else:
            return None
        key = self.keys.get(key_id)
        if key is None:
            return None
        tenant = tenant or next((t for s2, (i, t) in self.secrets.items() if i == key_id), None) or "chat"
        return VerifiedKey(tenant, key.team_id, key.blocked, key.purpose)

    async def create_embed_key(self, team_id, tenant_id, slug, assistant_slug, groups, restricted, ttl_s):
        secret = "sk-embed-" + secrets.token_urlsafe(8)
        key = ApiKey(secrets.token_hex(16), team_id, f"gomme-{assistant_slug}", "sk-...embd", None, None,
                     0.0, False, datetime.now(UTC), purpose="embed")
        self.keys[key.id] = key
        self.chat_secrets[secret] = (key.id, tuple(groups), ttl_s)
        self.embed_meta[secret] = (assistant_slug, restricted)
        return key.id, secret

    async def create_phone_key(self, team_id, tenant_id, slug, assistant_slug, number_id, *, ttl_s):
        """TEL K1: LiteLLM üst verisinin karşılığı (amaç, bağlı asistan, kimlik; grup ve yönetici yok)."""
        secret = "sk-phone-" + secrets.token_urlsafe(8)
        key = ApiKey(secrets.token_hex(16), team_id, f"telefon-{assistant_slug}", "sk-...tlfn", None, None,
                     0.0, False, datetime.now(UTC), purpose="voice-phone")
        self.keys[key.id] = key
        self.chat_secrets[secret] = (key.id, (), ttl_s)
        self.__dict__.setdefault("phone_meta", {})[secret] = (tenant_id, assistant_slug, f"phone:{number_id}")
        return key.id, secret

    async def create_chat_key(self, team_id, tenant_id, slug, groups, ttl_s, user=None, manager=False,
                              task_id=None, task_level=0, tpm_limit=0, max_budget=None, purpose="portal-chat",
                              models=()):
        self.__dict__.setdefault("key_budgets", []).append((tpm_limit, max_budget))
        if models:                                             # KS: yargıç anahtarı (amaç, model, takım, ömür)
            self.__dict__.setdefault("model_keys", []).append((team_id, tenant_id, purpose, tuple(models), ttl_s))
        secret = ("sk-task-" if task_id else "sk-chat-") + secrets.token_urlsafe(8)
        self.__dict__.setdefault("chat_managers", {})[secret] = manager
        if task_id:                                            # OT O1: görev anahtarı (kim, hangi görev)
            self.__dict__.setdefault("task_keys", {})[secret] = (user, tuple(groups), manager, task_id)
        key = ApiKey(secrets.token_hex(16), team_id, f"portal-sohbet-{len(self.keys)}", "sk-...chat", None, None,
                     0.0, False, datetime.now(UTC), purpose=purpose)
        self.keys[key.id] = key
        self.chat_secrets[secret] = (key.id, tuple(groups), ttl_s)
        return key.id, secret

    async def delete_key(self, key_id: str) -> None:
        """LiteLLM gibi: silinen anahtarın takma adı yeniden kullanılabilir (H19'da canlıda doğrulandı)."""
        self.keys.pop(key_id, None)
        self.aliases.discard(self.__dict__.get("alias_of", {}).pop(key_id, None))
