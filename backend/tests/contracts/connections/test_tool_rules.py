"""connections `ToolRules` (ANAYASA §9 sözleşme testi; DZ3 A1): kurum araç kuralları (ADR-049). Aynı gerçek servis
(`ToolRulesService`) sahte kapsamla (`FakeToolRules`, `FakeMcp`, `FakeApprovals`, `FakeAudit`) ve Postgres
kapsamıyla (`PgTenantScope`: `PgToolRuleRepository`, `PgMcpRepository`, `PgApprovals`, `PgAuditLog`; RLS).

Kullanıcı tarafı — portal kural ekranı ve dört göz uygulayıcısı (platform `apply_change`) şuna dayanır:
- kural bağlantının kısa adıyla bağlanır; bilinmeyen bağlantı / araç / asistan `tool_rule_invalid` 422; "onay iste"
  yalnızca onaylı yazma aracında (422); "ikinci kişi" en az iki onay yetkilisi ister (`four_eyes_needs_two_admins`
  409); koşul alanı aracın şemasında yoksa uyarı döner (engel değil);
- yeni kural sona, güncellemede sıra korunur; sıralama bütün kuralları bir kez içermeli (422); olmayan / başka kurumun
  kuralı `not_found` 404; kural yönetimi `tool_rules.manage` ister (403);
- onaylanan istek (`apply_change`) dondurulmuş gövdeyle uygulanır; kurallar istekten sonra değiştiyse
  `change_request_stale` 409, bilinmeyen işlem 422;
- `test`: kayıtlı kurallar (ve taslak, sırası korunarak) sıraya göre değerlendirilir, kaydedilmez;
- denetim kaydında kural adı ve sonucu, koşul değerleri değil.
"""
from __future__ import annotations

from dataclasses import replace
from uuid import UUID, uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.connections.contract import Condition, ToolRule, ToolRules
from modules.connections.services.tool_rules_service import ToolRulesService, rule_to_dict
from modules.platform.contract import ChangeKind, ChangeRequest, Proposal, digest
from tests.contracts.connections.support import READ, WRITE, audited, code, made

SCHEMA = {"type": "object", "properties": {"gun": {"type": "integer"}}}


async def _request(side, payload: dict, fingerprint: str) -> ChangeRequest:
    async with side.scope(side.acme) as uow:
        return (await uow.approvals.propose("kc-onayci", Proposal(
            ChangeKind.TOOL_RULES, f"h-{uuid4().hex[:8]}", "x", payload, fingerprint))).request


async def _fingerprint(svc: ToolRules, actor) -> str:
    """Servisin parmak izi (`_gate`): bütün kural listesi."""
    return digest([rule_to_dict(r) | {"id": str(r.id), "position": r.position} for r in await svc.list(actor)])


async def test_create_update_reorder_delete(scope):
    owner = scope.actor()
    svc: ToolRules = ToolRulesService(scope.scope)
    async with made(scope) as m:
        c = await m.new(tools=[READ, replace(WRITE, input_schema=SCHEMA)], enabled=("izin_bakiyesi",),
                        write=("izin_talebi_olustur",))
        rule = ToolRule(None, "Uzun izin", c.slug, "izin_talebi_olustur", (Condition("gun", "gte", "4"),), "approve",
                        "Uzun izin onay ister", channels=("portal",))
        saved = await svc.create(owner, rule)
        assert saved.warnings == ()
        assert saved.rule == replace(rule, id=saved.rule.id, conditions=saved.rule.conditions,
                                     position=saved.rule.position)
        blind = await svc.create(owner, ToolRule(None, "Tutar", c.slug, "izin_talebi_olustur",
                                                 (Condition("tutar", "gte", "1"),), "deny"))
        assert blind.warnings == ("“tutar” aracın girdi şemasında yok",)        # uyarı, engel değil
        listed = [r.id for r in await svc.list(owner)]
        assert listed.index(saved.rule.id) < listed.index(blind.rule.id)

        updated = await svc.update(owner, saved.rule.id, replace(rule, name="Çok uzun izin", enabled=False))
        assert (updated.rule.name, updated.rule.enabled, updated.rule.position) == (
            "Çok uzun izin", False, saved.rule.position)
        actions = await audited(scope, scope.acme, str(saved.rule.id))
        assert [a for a, _ in actions] == ["tool_rule.created", "tool_rule.updated"]
        assert actions[0][1] == {"name": "Uzun izin", "effect": "approve", "by": "kc-acme"}   # koşul değeri yok

        order = [r.id for r in await svc.list(owner)]
        reordered = await svc.reorder(owner, list(reversed(order)))
        assert [r.id for r in reordered] == list(reversed(order))
        assert [r.id for r in await svc.reorder(owner, order)] == order              # tohum sırası geri
        with pytest.raises(AppError) as e:
            await svc.reorder(owner, order[:-1])
        assert code(e) == ("tool_rule_invalid", 422)

        await svc.delete(owner, blind.rule.id)
        for call in (lambda: svc.delete(owner, blind.rule.id), lambda: svc.update(owner, blind.rule.id, rule),
                     lambda: svc.update(scope.actor(scope.globex), saved.rule.id, rule),
                     lambda: svc.delete(scope.actor(scope.globex), saved.rule.id)):
            with pytest.raises(AppError) as e:
                await call()
            assert code(e) == ("not_found", 404)
        assert saved.rule.id not in {r.id for r in await svc.list(scope.actor(scope.globex))}


async def test_invalid_rules_and_permissions(scope):
    owner = scope.actor()
    svc: ToolRules = ToolRulesService(scope.scope)
    async with made(scope) as m:
        c = await m.new(tools=[READ, WRITE], enabled=("izin_bakiyesi",), write=("izin_talebi_olustur",))
        base = ToolRule(None, "Kural", c.slug, "izin_talebi_olustur", (), "deny")
        for bad in (replace(base, connection="yok-boyle"), replace(base, tool="yok_arac"),
                    replace(base, assistants=(f"yok-{uuid4().hex[:6]}",)),
                    replace(base, tool="izin_bakiyesi", effect="approve")):          # okuma aracında onay yok
            with pytest.raises(AppError) as e:
                await svc.create(owner, bad)
            assert code(e) == ("tool_rule_invalid", 422)
        with pytest.raises(AppError) as e:                                          # kurumda tek onay yetkilisi
            await svc.create(owner, replace(base, effect="second"))
        assert code(e) == ("four_eyes_needs_two_admins", 409)
        with pytest.raises(AppError) as e:
            await svc.create(scope.actor(role=Role.MEMBER, subject="kc-uye"), base)
        assert code(e) == ("forbidden", 403)
        with pytest.raises(AppError) as e:                                          # başka kurumun bağlantısı
            await svc.create(scope.actor(scope.globex), base)
        assert code(e) == ("tool_rule_invalid", 422)


async def test_apply_change_and_test(scope):
    owner = scope.actor()
    svc: ToolRules = ToolRulesService(scope.scope)
    async with made(scope) as m:
        c = await m.new(tools=[READ, replace(WRITE, input_schema=SCHEMA)], enabled=("izin_bakiyesi",),
                        write=("izin_talebi_olustur",))
        rule = ToolRule(None, "Uzun izin", c.slug, "izin_talebi_olustur", (Condition("gun", "gte", "4"),), "deny")
        created = await svc.apply_change(owner, await _request(scope, {"op": "create", "rule": rule_to_dict(rule)},
                                                         await _fingerprint(svc, owner)))
        rid = created.rule.id
        detail = (await audited(scope, scope.acme, str(rid)))[0][1]
        assert detail["requested_by"] == "kc-onayci" and detail["by"] == "kc-acme"   # isteyen ve onaylayan

        with pytest.raises(AppError) as e:                                          # istekten sonra değişti
            await svc.apply_change(owner, await _request(scope, {"op": "delete", "rule_id": str(rid)}, "eski"))
        assert code(e) == ("change_request_stale", 409)
        with pytest.raises(AppError) as e:
            await svc.apply_change(owner, await _request(scope, {"op": "yok"}, await _fingerprint(svc, owner)))
        assert code(e) == ("validation_error", 422)

        verdict = await svc.test(owner, c.slug, "izin_talebi_olustur", {"gun": 5})
        assert (verdict.effect, verdict.rule.id) == ("deny", rid)
        assert (await svc.test(owner, c.slug, "izin_talebi_olustur", {"gun": 1})).effect is None
        draft = replace(rule, id=rid, conditions=(Condition("gun", "gte", "0"),), effect="approve")
        verdict = await svc.test(owner, c.slug, "izin_talebi_olustur", {"gun": 1}, draft=draft)
        assert (verdict.effect, verdict.rule.id) == ("approve", rid)                 # taslak, kaydedilmedi
        assert (await svc.list(owner))[-1].effect == "deny"
        with pytest.raises(AppError) as e:
            await svc.test(owner, "yok-boyle", "x", {})
        assert code(e) == ("tool_rule_invalid", 422)

        updated = await svc.apply_change(owner, await _request(
            scope, {"op": "update", "rule_id": str(rid), "rule": rule_to_dict(replace(rule, name="Yeni ad"))},
            await _fingerprint(svc, owner)))
        assert updated.rule.name == "Yeni ad"
        order = [r.id for r in await svc.list(owner)]
        await svc.apply_change(owner, await _request(scope, {"op": "reorder", "ids": [str(i) for i in order]},
                                               await _fingerprint(svc, owner)))
        await svc.apply_change(owner, await _request(scope, {"op": "delete", "rule_id": str(rid)}, await _fingerprint(svc, owner)))
        assert rid not in {r.id for r in await svc.list(owner)}
        assert isinstance(rid, UUID)
