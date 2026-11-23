"""connections sözleşme sahtesi: `FakeApiConnections` (paket: `tests/contracts/connections/fakes/__init__.py`)."""
from __future__ import annotations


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
                                                  "version": version, "ops": list(operations)}

    async def get(self, connection_id):
        from modules.connections.adapters.pg_api_connections import PgApiConnectionInfo
        row = self._mine(connection_id)
        return PgApiConnectionInfo(connection_id, row["auth"], row["auth_name"], row["secret_enc"] is not None,
                                 row["source"], row["title"], row["version"]) if row else None

    async def operations(self, connection_id):
        row = self._mine(connection_id)
        return list(row["ops"]) if row else []

    async def set_secret(self, connection_id, auth, auth_name, secret_enc):
        self._check(auth, auth_name, secret_enc)
        if self._mine(connection_id):                               # başka kurumun bağlantısı: etkisiz
            self._w.api_connections[connection_id] |= {"auth": auth, "auth_name": auth_name, "secret_enc": secret_enc}
