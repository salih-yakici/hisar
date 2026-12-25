"""studio sözleşmesi: yaşam döngüsü `AssistantPublishing` (ADR-043/047; ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek
servis (`AssistantPublishingService`) sahte kapsamla (`FakeAssistants`, `FakePublishRules`) ve Postgres kapsamıyla
(`PgAssistantRepository`, `PgPublishRulesRepository`) aynı testten geçer. Dört göz akışı platformun `Approvals`
sözleşmesinde sınanır (tests/contracts/platform/test_approvals.py); burada bayraklar kapalı.

Kullanıcı tarafı — portal (Yayınla, Üretime al, Sürümler), dört göz uygulayıcısı ve şablon dışa aktarma şuna dayanır:
- yayın taslağı yeni ve değişmez sürüm yapar: `all` üretim + test, `test` yalnızca test; aynı taslak yeniden
  `nothing_to_publish` (409); hedef `all` / `test` dışı 422; sürüm notu zorunlu;
- üretime alma test sürümünü üretime işaret eder (yeni sürüm açmaz); test sürümü yoksa `environment_empty` (409);
- sürümler yeni önce; olmayan sürüm `not_found` (404); geri dönüş eski içeriği YENİ sürüm olarak yayınlar ve taslağı
  eşitler (yayın kuralı uygulanmaz); `mcp_write_connections` (ARC) dahil saklı tanım aynen gelir;
- kurumun yayın kuralı (asgari skor / değerlendirme şartı) tutmazsa `publish_rule_failed` (409); kurallar
  `studio.assistants.publish` ile okunur / yazılır, skor 0–100 (422);
- dışa aktarma: verilen sürüm, yoksa yayındaki, o da yoksa taslak;
- yayın `düzenler` kademesi ya da `studio.assistants.publish` (üyeye 403); başka kurumun asistanı 404.
"""
from contextlib import asynccontextmanager

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.studio.contract import AssistantPublishing, Definition
from modules.studio.services.publishing import AssistantPublishingService
from tests.contracts.studio.support import DEF, made

NEW = Definition("medium", "Yeni taslak", ())


def _code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


@asynccontextmanager
async def _rules(svc, owner, score: int | None, required: bool):
    """Kurumun yayın kuralını test boyunca ayarlar, sonra eski değere döndürür (Postgres tohumunda eşik %80)."""
    before = (await svc.publish_rules(owner))[0]
    try:
        yield (await svc.save_publish_rules(owner, score, require_eval=required))[0]
    finally:
        await svc.save_publish_rules(owner, before.min_eval_score, require_eval=before.require_eval)


async def _edit(scope, assistant, definition: Definition) -> None:
    async with scope.scope(scope.acme) as uow:
        await uow.assistants.update(assistant.id, assistant.name, None, definition)


async def test_publish_promote_versions_restore_export(scope):
    svc: AssistantPublishing = AssistantPublishingService(scope.scope)
    owner, member, other = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye"), scope.actor(scope.globex)
    async with made(scope) as m, _rules(svc, owner, None, False):
        a = await m.new()
        check = await svc.publish_check(owner, a.id)
        assert (check.has_changes, check.rules, check.needs_approval, check.can_publish) == (True, [], False, True)
        with pytest.raises(AppError) as e:
            await svc.promote(owner, a.id)
        assert _code(e) == ("environment_empty", 409)

        t = await svc.publish(owner, a.id, "Teste", target="test")
        assert (t.test_version, t.published_version) == (1, None)
        with pytest.raises(AppError) as e:
            await svc.publish(owner, a.id, "Teste", target="test")
        assert _code(e) == ("nothing_to_publish", 409)
        promote = await svc.promote_check(owner, a.id)
        assert (promote.has_changes, promote.rules) == (True, [])
        p = await svc.promote(owner, a.id)
        assert (p.published_version, p.test_version, p.has_unpublished_changes) == (1, 1, False)
        assert not (await svc.promote_check(owner, a.id)).has_changes
        for call, code in ((svc.promote(owner, a.id), ("nothing_to_publish", 409)),
                           (svc.publish(owner, a.id, "Aynı"), ("nothing_to_publish", 409)),
                           (svc.publish(owner, a.id, "x", target="canli"), ("validation_error", 422)),
                           (svc.publish(owner, a.id, None), ("validation_error", 422))):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == code

        await _edit(scope, a, NEW)
        assert (await svc.publish_check(owner, a.id)).has_changes
        v2 = await svc.publish(owner, a.id, "İkinci")
        assert (v2.published_version, v2.test_version, v2.definition) == (2, 2, NEW)
        got, versions = await svc.versions(owner, a.id)
        assert got.id == a.id and [v.version for v in versions] == [2, 1]
        first = await svc.version(owner, a.id, 1)
        assert (first.definition, first.note, first.published_by) == (DEF, "Teste", "kc-acme")
        with pytest.raises(AppError) as e:
            await svc.version(owner, a.id, 9)
        assert _code(e) == ("not_found", 404)

        r = await svc.restore(owner, a.id, 1, None)
        assert (r.published_version, r.definition, r.has_unpublished_changes) == (3, DEF, False)
        assert (await svc.version(owner, a.id, 3)).note == "v1 sürümüne geri dönüldü"
        with pytest.raises(AppError) as e:
            await svc.restore(owner, a.id, 9, None)
        assert _code(e) == ("not_found", 404)

        await _edit(scope, a, NEW)                                         # taslak yayından farklı
        assert (await svc.export_source(owner, a.id, None))[1:] == (DEF, 3)       # yayındaki
        assert (await svc.export_source(owner, a.id, 2, "destek talebi"))[1:] == (NEW, 2)
        with pytest.raises(AppError) as e:
            await svc.export_source(owner, a.id, 9)
        assert _code(e) == ("not_found", 404)
        draft_only = await m.new(definition=NEW)
        assert (await svc.export_source(owner, draft_only.id, None))[1:] == (NEW, None)   # yayın yok: taslak

        for call, code in ((svc.publish(member, a.id, "x"), ("forbidden", 403)),
                           (svc.restore(member, a.id, 1, None), ("forbidden", 403)),
                           (svc.export_source(member, a.id, None), ("forbidden", 403)),
                           (svc.publish(other, a.id, "x"), ("assistant_not_found", 404)),
                           (svc.versions(other, a.id), ("assistant_not_found", 404)),
                           (svc.promote_check(other, a.id), ("assistant_not_found", 404))):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == code


async def test_write_connections_round_trip_and_restore_exactly(scope):
    """ARC: boş liste "alan yok" ile karışmaz; geri dönüş eski sürümün saklı değerini aynen getirir (acil dönüş)."""
    svc: AssistantPublishing = AssistantPublishingService(scope.scope)
    owner = scope.actor()
    async with made(scope) as m, _rules(svc, owner, None, False):
        values = (None, (), ("ik",))
        defs = [Definition("strong", "Yazar", (), mcp=("ik", "crm"), mcp_write=v != (), mcp_write_connections=v)
                for v in values]
        a = await m.new(definition=defs[0], publish=True)
        for d in defs[1:]:
            await _edit(scope, a, d)
            await svc.publish(owner, a.id, "Yazma izni")
        for number, (value, definition) in enumerate(zip(values, defs, strict=True), start=1):
            assert (await svc.version(owner, a.id, number)).definition == definition
            restored = await svc.restore(owner, a.id, number, None)
            assert restored.definition.mcp_write_connections == value and restored.definition == definition


async def test_published_model_follows_production_version(scope):
    """GR adım 7: kaydın `published_model`'i üretimdeki sürümün model rolü (vitrin `image_input`); yayınsız ve
    yalnızca testteki asistanda None, taslak değişikliği yayına kadar etkilemez."""
    svc: AssistantPublishing = AssistantPublishingService(scope.scope)
    owner = scope.actor()
    async with made(scope) as m, _rules(svc, owner, None, False):
        a = await m.new()
        assert a.published_model is None
        assert (await svc.publish(owner, a.id, "Teste", target="test")).published_model is None
        assert (await svc.promote(owner, a.id)).published_model == DEF.model
        await _edit(scope, a, NEW)
        got, _ = await svc.versions(owner, a.id)
        assert (got.definition.model, got.published_model) == (NEW.model, DEF.model)
        assert (await svc.publish(owner, a.id, "İkinci")).published_model == NEW.model


async def test_publish_rules(scope):
    svc: AssistantPublishing = AssistantPublishingService(scope.scope)
    owner, member = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye")
    rules, four_eyes = await svc.publish_rules(owner)
    assert four_eyes.any is False and rules.min_eval_score in (None, 80)
    other_before = (await svc.publish_rules(scope.actor(scope.globex)))[0]
    async with made(scope) as m, _rules(svc, owner, 90, True) as saved:
        a = await m.new()
        assert (saved.min_eval_score, saved.require_eval, saved.changed_by) == (90, True, "kc-acme")
        assert (await svc.publish_rules(owner))[0] == saved
        assert (await svc.publish_rules(scope.actor(scope.globex)))[0] == other_before    # kurum başına
        check = await svc.publish_check(owner, a.id)
        assert [(r.rule, r.ok) for r in check.rules] == [("require_eval", False), ("min_eval_score", False)]
        assert not check.can_publish
        with pytest.raises(AppError) as e:
            await svc.publish(owner, a.id, "Kuralsız")
        assert _code(e) == ("publish_rule_failed", 409)
        t = await svc.publish(owner, a.id, "Teste", target="test")          # test ortamına kural uygulanmaz
        assert t.test_version == 1
        with pytest.raises(AppError) as e:
            await svc.promote(owner, a.id)                                   # üretime alma kuralla
        assert _code(e) == ("publish_rule_failed", 409)
        for call, code in ((svc.save_publish_rules(owner, 150, require_eval=False), ("validation_error", 422)),
                           (svc.save_publish_rules(member, None, require_eval=False), ("forbidden", 403)),
                           (svc.publish_rules(member), ("forbidden", 403))):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == code
    assert (await svc.publish_rules(owner))[0].min_eval_score == rules.min_eval_score
