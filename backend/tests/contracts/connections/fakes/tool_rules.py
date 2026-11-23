"""connections sözleşme sahtesi: `FakeToolRules` (paket: `tests/contracts/connections/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from uuid import uuid4


class FakeToolRules:
    """ToolRuleRepository: kiracıya süzülü; bağlantı silinince kurallar da gider (FK CASCADE gibi). Kuralın bağlantı
    adı bağlı olduğu bağlantının kısa adından okunur (Postgres: `JOIN mcp_connections`); başka kurumun kuralına yazım
    sessizce etkisiz."""

    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        self._w.__dict__.setdefault("tool_rules", {})

    def _mine(self):
        return {i: replace(r, connection=self._w.mcp[cid][1].slug)
                for i, (t, cid, r) in self._w.tool_rules.items() if t == self._t and cid in self._w.mcp}

    async def list(self):
        return sorted(self._mine().values(), key=lambda r: r.position)

    async def get(self, rule_id):
        return self._mine().get(rule_id)

    async def create(self, rule, connection_id, actor):
        rule_id = uuid4()
        position = max((r.position for r in await self.list()), default=-1) + 1
        self._w.tool_rules[rule_id] = (self._t, connection_id, replace(rule, id=rule_id, position=position))
        return rule_id

    async def update(self, rule_id, rule, connection_id):
        old = self._mine().get(rule_id)
        if old is not None:
            self._w.tool_rules[rule_id] = (self._t, connection_id, replace(rule, id=rule_id, position=old.position))

    async def delete(self, rule_id):
        if rule_id in self._mine():
            del self._w.tool_rules[rule_id]

    async def reorder(self, ids):
        mine = self._mine()
        for i, rule_id in enumerate(ids):
            if rule_id in mine:
                t, cid, r = self._w.tool_rules[rule_id]
                self._w.tool_rules[rule_id] = (t, cid, replace(r, position=i))
