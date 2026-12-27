"""connections sözleşme sahtesi: `FakeApiConnections` (paket: `tests/contracts/connections/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

from modules.connections.contract import Health, HealthStatus
from tests.contracts.core.fakes import now


class FakeApiConnections:
    """ApiConnectionRepository: kiracıya süzülü; bağlantı silinince gider (FK CASCADE gibi)."""

    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        self._w.__dict__.setdefault("api_connections", {})

    def _mine(self, connection_id):
        row = self._w.api_connections.get(connection_id)
        return row if row and row["tenant"] == self._t and connection_id in self._w.mcp else None

    @staticmethod
    def _check(auth, auth_name, secret_enc):
        """Göç 0044 CHECK'leri: kimlik yoksa sır yok, anahtar türlerinde ad zorunlu."""
        assert (auth == "none") == (secret_enc is None), "api_connections CHECK: auth = none ⇔ sır yok"
        assert (auth in ("api_key_header", "api_key_query")) == (auth_name is not None), "api_connections CHECK: ad"

    async def create(self, connection_id, auth, auth_name, secret_enc, source, title, version, operations):
        self._check(auth, auth_name, secret_enc)
        self._w.api_connections[connection_id] = {"tenant": self._t, "auth": auth, "auth_name": auth_name,
                                                  "secret_enc": secret_enc, "source": source, "title": title,
                                                  "version": version, "ops": list(operations), "health": {},
                                                  "retired": ()}

    async def get(self, connection_id):
        from modules.connections.ports import ApiConnectionInfo
        row = self._mine(connection_id)
        return ApiConnectionInfo(connection_id, row["auth"], row["auth_name"], row["secret_enc"] is not None,
                                 row["source"], row["title"], row["version"]) if row else None

    async def operations(self, connection_id):
        row = self._mine(connection_id)
        return list(row["ops"]) if row else []

    async def add_operation(self, connection_id, op):
        if row := self._mine(connection_id):
            assert op.name not in {o.name for o in row["ops"]}, "api_operations birincil anahtar"
            row["ops"].append(op)

    async def replace_operation(self, connection_id, name, op, *, keep_health):
        if row := self._mine(connection_id):
            row["ops"] = [op if o.name == name else o for o in row["ops"]]
            old = row["health"].pop(name, None)
            if keep_health and old is not None:
                row["health"][op.name] = old

    async def remove_operation(self, connection_id, name):
        if row := self._mine(connection_id):
            row["ops"] = [o for o in row["ops"] if o.name != name]
            row["health"].pop(name, None)

    async def retired_names(self, connection_id):
        row = self._mine(connection_id)
        return row["retired"] if row else ()

    async def retire_name(self, connection_id, name):
        if (row := self._mine(connection_id)) and name not in row["retired"]:
            row["retired"] += (name,)

    async def operations_health(self, connection_id):
        row = self._mine(connection_id)
        return {o.name: row["health"].get(o.name, Health()) for o in row["ops"]} if row else {}

    async def health_by_connection(self):
        return {cid: [row["health"].get(o.name, Health()) for o in row["ops"]]
                for cid, row in self._w.api_connections.items() if self._mine(cid) and row["ops"]}

    async def record_health(self, connection_id, seen, health, *, every_s):
        row = self._mine(connection_id)
        op = next((o for o in row["ops"] if o.name == seen.name), None) if row else None
        if op is None or (op.method, op.path, op.params, op.body) != (seen.method, seen.path, seen.params, seen.body):
            return False
        old = row["health"].get(op.name, Health())
        if old.status == health.status and old.checked_at and old.checked_at > now() - timedelta(seconds=every_s):
            return False
        row["health"][op.name] = replace(health, checked_at=now())
        return True

    async def forget_auth_failure(self, connection_id):
        if row := self._mine(connection_id):
            row["health"] = {n: h for n, h in row["health"].items() if h.status != HealthStatus.AUTH_FAILED}

    async def set_secret(self, connection_id, auth, auth_name, secret_enc):
        self._check(auth, auth_name, secret_enc)
        if self._mine(connection_id):                               # başka kurumun bağlantısı: etkisiz
            self._w.api_connections[connection_id] |= {"auth": auth, "auth_name": auth_name, "secret_enc": secret_enc}
