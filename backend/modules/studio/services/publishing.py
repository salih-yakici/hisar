"""Asistan yaşam döngüsü (ADR-043, ADR-047): taslak → sürüm → yayın (üretim / test), üretime alma, sürümler, geri
dönüş ve kurumun yayın kuralları. Dört göz (ADR-052) platformun onay sözleşmesiyle: bayrak açıksa (ya da yayın yazma
iznini genişletiyorsa) işlem uygulanmaz, istek olur; onaylanan istek buraya `approved` ile döner.

Kaynak kademesi (YT3 K8): yayın, üretime alma ve geri dönüş `düzenler` kademesi ya da `studio.assistants.publish`;
sürümleri okumak `görür`. Kullanamayan için asistan yok (404). Dört göz akışı aynen."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from hisar_core.resource_access import Level
from modules.platform.contract import (
    ApprovalRules,
    ChangeKind,
    ChangeRequest,
    ChangeStatus,
    Notice,
    Proposal,
    change,
    decided_audit,
    digest,
    notify_job,
)
from modules.studio.contract import (
    Assistant,
    AssistantVersion,
    Definition,
    PublishCheck,
    PublishRules,
    Skill,
    SkillUpdate,
    require_level,
)
from modules.studio.domain.assistant import found
from modules.studio.domain.four_eyes import definition_changes, widens_write
from modules.studio.domain.publish import (
    check as check_rules,
)
from modules.studio.domain.publish import (
    clean_note,
    clean_rules,
    require_fresh,
    require_rules,
    skill_updates,
)
from modules.studio.ports import StudioScope, StudioUnit
from modules.studio.services.checks import require_collections
from modules.studio.services.skills import available_skills


class AssistantPublishingService:
    def __init__(self, scope: StudioScope, skills: dict[str, Skill] | None = None) -> None:
        self._scope, self._skills = scope, skills or {}

    # --- yaşam döngüsü (ADR-043): taslak → sürüm → yayın; geri dönüş; kurumun yayın kuralları -----------------
    async def publish_check(self, actor: Principal, assistant_id: UUID) -> PublishCheck:
        """Yayın penceresi: değişiklik var mı, son değerlendirme bu taslakla mı, kurallar geçiyor mu."""
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT, publish=True)
            last = await uow.evals.latest_done(assistant_id)
            rules = await uow.publish_rules.get()
            four_eyes = await uow.approvals.rules()
            updates = await self._skill_updates(uow, assistant)
            current = await uow.assistants.version(assistant_id, assistant.published_version) \
                if assistant.published_version else None
        results = check_rules(rules, assistant.draft_fingerprint, last)
        approval = four_eyes.publish or (
            four_eyes.write and widens_write(current.definition if current else None, assistant.definition))
        return PublishCheck(assistant.has_unpublished_changes or bool(updates), last,
                            last is not None and last.fingerprint == assistant.draft_fingerprint, results, updates,
                            approval)

    async def publish(self, actor: Principal, assistant_id: UUID, note: str | None,
                      target: str = "all", approved: ChangeRequest | None = None) -> Assistant:
        """Taslağı yeni sürüm olarak yayınlar. Skill metinleri sürüme sabitlenir. `target` (ADR-047): all → üretim
        ve test (kurumun yayın kuralları uygulanır); test → yalnızca test ortamı (kural "Üretime al"da).
        Dört göz (ADR-052): bayrak açıksa (ya da yazma iznini genişletiyorsa) istek olur; `approved` onaylanmış
        istektir — taslak istekten sonra değiştiyse geçersiz."""
        if target not in ("all", "test"):
            raise AppError("validation_error", 422, "Yayın hedefi: all ya da test")
        note = clean_note(note)
        pending = None
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT, publish=True)
            updates = await self._skill_updates(uow, assistant)
            current_version = assistant.test_version if target == "test" else assistant.published_version
            current = await uow.assistants.version(assistant_id, current_version) if current_version else None
            if target == "test":
                if current is not None and current.fingerprint == assistant.draft_fingerprint and not updates:
                    raise AppError("nothing_to_publish", 409, "Taslak test sürümüyle aynı; yayınlanacak değişiklik yok")
            else:
                if not assistant.has_unpublished_changes and not updates:
                    raise AppError("nothing_to_publish", 409,
                                   "Taslak yayındaki sürümle aynı; yayınlanacak değişiklik yok")
                require_rules(check_rules(await uow.publish_rules.get(), assistant.draft_fingerprint,
                                           await uow.evals.latest_done(assistant_id)))
            four_eyes = await uow.approvals.rules()
            before = current.definition if current else None
            if approved is not None:
                require_fresh(approved, assistant.draft_fingerprint)
            elif four_eyes.publish or (four_eyes.write and widens_write(before, assistant.definition)):
                pending = await uow.approvals.propose(actor.subject, Proposal(
                    ChangeKind.ASSISTANT_PUBLISH, str(assistant_id), assistant.name,
                    {"assistant_id": str(assistant_id), "note": note, "target": target}, assistant.draft_fingerprint,
                    definition_changes(before, assistant.definition, current.collection_ids if current else (),
                                       assistant.collection_ids), note))
            if pending is None:
                if approved is not None:                 # karar değişiklikle aynı işlemde (CY2 K6)
                    await uow.approvals.decide(approved.id, ChangeStatus.APPROVED, actor.subject, None)
                version = await uow.assistants.add_version(
                    assistant_id, assistant.definition, assistant.collection_ids,
                    await self._skill_snapshot(uow, assistant.definition), assistant.draft_fingerprint, note,
                    actor.subject, target)
                await uow.audit.append("assistant.published", resource=str(assistant_id), actor_type="user",
                                       detail={"version": version, "target": target,
                                               **(decided_audit(actor, approved) if approved
                                                  else {"by": actor.subject})})
                return found(await uow.assistants.get(assistant_id))
        raise pending

    async def promote_check(self, actor: Principal, assistant_id: UUID) -> PublishCheck:
        """"Üretime al" penceresi (ADR-047): test sürümü üretimden farklı mı, kurallar test sürümüyle geçiyor mu."""
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT, publish=True)
            tested = await uow.assistants.version(assistant_id, assistant.test_version) \
                if assistant.test_version else None
            last = await uow.evals.latest_done(assistant_id)
            rules = await uow.publish_rules.get()
            four_eyes = await uow.approvals.rules()
            production = await uow.assistants.version(assistant_id, assistant.published_version) \
                if assistant.published_version else None
        print_ = tested.fingerprint if tested else ""
        approval = four_eyes.publish or bool(tested and four_eyes.write and widens_write(
            production.definition if production else None, tested.definition))
        return PublishCheck(tested is not None and assistant.test_version != assistant.published_version, last,
                            last is not None and last.fingerprint == print_, check_rules(rules, print_, last),
                            needs_approval=approval)

    async def promote(self, actor: Principal, assistant_id: UUID, approved: ChangeRequest | None = None) -> Assistant:
        """Test sürümünü üretime alır (yeni sürüm açmaz); kurumun yayın kuralları test sürümüyle denetlenir.
        Dört göz (ADR-052): `publish` ile aynı."""
        pending = None
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT, publish=True)
            if assistant.test_version is None:
                raise AppError("environment_empty", 409, "Test ortamında sürüm yok; önce teste yayınla")
            if assistant.test_version == assistant.published_version:
                raise AppError("nothing_to_publish", 409, "Test sürümü zaten üretimde")
            tested = await uow.assistants.version(assistant_id, assistant.test_version)
            assert tested is not None
            require_rules(check_rules(await uow.publish_rules.get(), tested.fingerprint,
                                       await uow.evals.latest_done(assistant_id)))
            four_eyes = await uow.approvals.rules()
            production = await uow.assistants.version(assistant_id, assistant.published_version) \
                if assistant.published_version else None
            before = production.definition if production else None
            pointer = f"{assistant.test_version}:{assistant.published_version}"
            if approved is not None:
                require_fresh(approved, pointer)
            elif four_eyes.publish or (four_eyes.write and widens_write(before, tested.definition)):
                pending = await uow.approvals.propose(actor.subject, Proposal(
                    ChangeKind.ASSISTANT_PROMOTE, str(assistant_id), assistant.name,
                    {"assistant_id": str(assistant_id), "version": assistant.test_version}, pointer,
                    [change("version", assistant.published_version, assistant.test_version),
                     *definition_changes(before, tested.definition, production.collection_ids if production else (),
                                         tested.collection_ids)]))
            if pending is None:
                if approved is not None:                 # karar değişiklikle aynı işlemde (CY2 K6)
                    await uow.approvals.decide(approved.id, ChangeStatus.APPROVED, actor.subject, None)
                await uow.assistants.point(assistant_id, assistant.test_version, test=False, production=True)
                await uow.audit.append("assistant.promoted", resource=str(assistant_id), actor_type="user",
                                       detail={"version": assistant.test_version,
                                               "previous": assistant.published_version,
                                               **(decided_audit(actor, approved) if approved
                                                  else {"by": actor.subject})})
                return found(await uow.assistants.get(assistant_id))
        raise pending

    async def versions(self, actor: Principal, assistant_id: UUID) -> tuple[Assistant, list[AssistantVersion]]:
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.VIEW)
            return assistant, await uow.assistants.versions(assistant_id)

    async def version(self, actor: Principal, assistant_id: UUID, version: int) -> AssistantVersion:
        async with self._scope(actor.tenant_id) as uow:
            require_level(actor, await uow.assistants.get(assistant_id), Level.VIEW)
            result = await uow.assistants.version(assistant_id, version)
        if result is None:
            raise AppError("not_found", 404, "Sürüm bulunamadı")
        return result

    async def export_source(self, actor: Principal, assistant_id: UUID, version: int | None,
                            reason: str | None = None) -> tuple[Assistant, Definition, int | None]:
        """Şablon dışa aktarmanın kaynağı (SD): verilen sürüm, yoksa yayındaki, o da yoksa taslak. Kurumun kendi işlemi
        (owner / admin); denetim kaydında yalnızca asistan ve sürüm. `reason`: operatör komutunun gerekçesi (kurumun
        izni; SD eki) — kurumun kendi kaydında görünür."""
        actor.require(Perm.ASSISTANTS_PUBLISH)
        async with self._scope(actor.tenant_id) as uow:
            assistant = found(await uow.assistants.get(assistant_id))
            chosen = version if version is not None else assistant.published_version
            definition = assistant.definition
            if chosen is not None:
                found_version = await uow.assistants.version(assistant_id, chosen)
                if found_version is None:
                    raise AppError("not_found", 404, "Sürüm bulunamadı")
                definition = found_version.definition
            await uow.audit.append("assistant.template_exported", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "version": chosen,
                                           **({"reason": reason} if reason else {})})
        return assistant, definition, chosen

    async def restore(self, actor: Principal, assistant_id: UUID, version: int, note: str | None) -> Assistant:
        """Eski sürüme dönüş: o sürümün içeriği YENİ sürüm olarak yayınlanır (geçmiş doğrusal) ve taslak da ona
        eşitlenir. Acil geri dönüş olduğu için yayın kuralları uygulanmaz (içerik zaten bir kez yayınlanmıştı)."""
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT, publish=True)
            old = await uow.assistants.version(assistant_id, version)
            if old is None:
                raise AppError("not_found", 404, "Sürüm bulunamadı")
            await require_collections(uow, old.collection_ids)
            await uow.assistants.update(assistant_id, assistant.name, assistant.description, old.definition)
            await uow.assistants.set_collections(assistant_id, old.collection_ids)
            # Eski sürüm skill'leriyle birlikte döner (o sürümün anlık görüntüsü); göçle gelen v1'de canlı depo
            snapshot = old.skills_snapshot if old.skills_snapshot is not None else \
                await self._skill_snapshot(uow, old.definition)
            new = await uow.assistants.add_version(
                assistant_id, old.definition, old.collection_ids, snapshot, old.fingerprint,
                clean_note(note or f"v{version} sürümüne geri dönüldü"), actor.subject)
            four_eyes = await uow.approvals.rules()
            # Acil geri dönüş dört gözden muaf (ADR-043/052): denetimde işaretli, diğer yöneticilere e-posta
            await uow.audit.append("assistant.restored", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "from": version, "version": new,
                                           **({"four_eyes_bypass": True} if four_eyes.any else {})})
            if four_eyes.any:                # diğer yöneticilere e-posta, geri dönüşle aynı transaction'da
                for u in await uow.users.list():
                    if u.can(Perm.APPROVALS_REVIEW) and u.subject != actor.subject:
                        await uow.jobs.enqueue(notify_job(actor.tenant_id, Notice.RESTORE_NOTICE,
                                                          f"{assistant_id}:{version}", u.id))
            restored = found(await uow.assistants.get(assistant_id))
        return restored

    async def publish_rules(self, actor: Principal) -> tuple[PublishRules, ApprovalRules]:
        """Yayın kuralları (studio) ve dört göz bayrakları (platform onay sözleşmesi) birlikte."""
        actor.require(Perm.ASSISTANTS_PUBLISH)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.publish_rules.get(), await uow.approvals.rules()

    async def save_publish_rules(self, actor: Principal, min_eval_score: int | None,
                                 *, require_eval: bool, flags: dict[str, bool] | None = None,
                                 approved: ChangeRequest | None = None) -> tuple[PublishRules, ApprovalRules]:
        """Dört göz bayrakları (ADR-052) platformun onay sözleşmesinde; açmak için kurumda en az iki owner/admin olmalı
        (sözleşme denetler). Herhangi bir bayrak açıkken kuralların kendisini değiştirmek de onaya gider (tek yönetici
        bayrağı kapatıp atlayamasın)."""
        actor.require(Perm.ASSISTANTS_PUBLISH)
        score, required = clean_rules(min_eval_score, require_eval=require_eval)
        pending = None
        async with self._scope(actor.tenant_id) as uow:
            current, four_eyes = await uow.publish_rules.get(), await uow.approvals.rules()
            old_flags = four_eyes.flags()
            new_flags = old_flags | {k: bool(v) for k, v in (flags or {}).items() if k in old_flags}
            state = {"min_eval_score": current.min_eval_score, "require_eval": current.require_eval, **old_flags}
            wanted = {"min_eval_score": score, "require_eval": required, **new_flags}
            if approved is not None:
                require_fresh(approved, digest(state))
            elif four_eyes.any and wanted != state:
                pending = await uow.approvals.propose(actor.subject, Proposal(
                    ChangeKind.PUBLISH_RULES, "publish_rules", "Yayın kuralları", wanted, digest(state),
                    [change(k, state[k], wanted[k]) for k in wanted if state[k] != wanted[k]]))
            if pending is None:
                if approved is not None:                 # karar değişiklikle aynı işlemde (CY2 K6)
                    await uow.approvals.decide(approved.id, ChangeStatus.APPROVED, actor.subject, None)
                await uow.publish_rules.save(score, require_eval=required, actor=actor.subject)
                saved = await uow.approvals.save_rules(new_flags, actor.subject)
                await uow.audit.append("tenant.publish_rules_changed", actor_type="user",
                                       detail={"min_eval_score": score, "require_eval": required,
                                               **{f"four_eyes_{k}": v for k, v in new_flags.items()},
                                               **(decided_audit(actor, approved) if approved
                                                  else {"by": actor.subject})})
                return (await uow.publish_rules.get(), saved)
        raise pending

    async def _skill_snapshot(self, uow: StudioUnit, definition: Definition) -> dict[str, dict[str, Any]]:
        """Yayına kopyalanan skill içerikleri (ADR-043/045): skill sonra değişse de yayın değişmez."""
        available = await available_skills(uow, self._skills)
        return {s: available[s].snapshot() for s in definition.skills if s in available}

    async def _skill_updates(self, uow: StudioUnit, assistant: Assistant) -> list[SkillUpdate]:
        if assistant.published_version is None:
            return []
        published = await uow.assistants.version(assistant.id, assistant.published_version)
        return skill_updates(assistant.definition.skills, await available_skills(uow, self._skills),
                             published.skills_snapshot if published else None)
