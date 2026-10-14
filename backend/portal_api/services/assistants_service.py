from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import UUID

from hisar_core.assistants import Definition, Skill, Template
from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from modules.evaluation.contract import LastEval
from modules.platform.contract import ApprovalRules, ChangeRequest, Proposal, change, digest
from modules.studio.contract import AssistantDeleted
from portal_api.domain.assistant import Assistant, clean_collection_ids, clean_description, clean_name, slug_base
from portal_api.domain.avatar import MAX_UPLOAD_BYTES, UPLOAD, clean_preset
from portal_api.domain.publish import (
    AssistantVersion,
    PublishRules,
    RuleResult,
    SkillUpdate,
    clean_note,
    clean_rules,
    skill_updates,
)
from portal_api.domain.publish import check as check_rules
from portal_api.ports import Notice, TenantScope, notify_job
from portal_api.services.four_eyes import decided_audit, definition_changes, widens_write
from portal_api.services.skills_service import available_skills

log = logging.getLogger("hisar.assistants")


@dataclass(frozen=True)
class PublishCheck:
    has_changes: bool
    last_eval: LastEval | None
    eval_matches_draft: bool
    rules: list[RuleResult]
    skill_updates: list[SkillUpdate] = field(default_factory=list)   # tanım aynı, seçili skill'in içeriği yeni
    needs_approval: bool = False          # dört göz (ADR-052): yayın başka bir yöneticinin onayına gider

    @property
    def can_publish(self) -> bool:
        return self.has_changes and all(r.ok for r in self.rules)


class AssistantsService:
    """Katalog ve kiracının asistanları (docs/03 › Asistanlar). Herkes listeler ve sohbet eder;
    oluşturma, düzenleme, silme owner/admin. Şablon kopyalanır: şablon sonradan değişse de asistan değişmez."""

    def __init__(self, scope: TenantScope, catalog: dict[str, Template],
                 skills: dict[str, Skill] | None = None,
                 normalize_avatar: Callable[[bytes], tuple[bytes, str]] | None = None,
                 assistant_models: Callable[[UUID], frozenset[str]] | None = None) -> None:
        """`normalize_avatar`: yüklenen görseli doğrulayıp 256×256 WebP'ye çeviren işlev (ADR-039, Pillow).
        `assistant_models`: kiracı → seçebileceği roller (inference `available_models`, H18)."""
        self._scope, self._catalog, self._skills = scope, catalog, skills or {}
        self._normalize = normalize_avatar
        self._roles = assistant_models or (lambda tenant_id: None)

    def catalog(self) -> list[Template]:
        return list(self._catalog.values())

    @property
    def templates(self) -> dict[str, Template]:
        return self._catalog

    async def list(self, actor: Principal) -> list[Assistant]:
        async with self._scope(actor.tenant_id) as uow:
            found = await uow.assistants.list()
        if actor.role in (Role.OWNER, Role.ADMIN):
            return found
        return [a for a in found if a.published_version is not None]    # üye yalnızca yayındakini görür (ADR-043)

    async def get(self, actor: Principal, assistant_id: UUID) -> Assistant:
        async with self._scope(actor.tenant_id) as uow:
            return _found(await uow.assistants.get(assistant_id))

    async def create(self, actor: Principal, template_slug: str | None, name: str, collection_ids: list[UUID],
                     description: str | None, user_id: UUID | None, definition: Definition | None = None) -> Assistant:
        """Hızlı oluşturma (şablon olduğu gibi) ya da adım adım form (özelleştirilmiş tanım). Şablonsuz
        (boş asistan) yalnızca tanımla."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        template = self._catalog.get(template_slug) if template_slug is not None else None
        if template_slug is not None and template is None:
            raise AppError("template_not_found", 404, "Şablon bulunamadı")
        if template is None and definition is None:
            raise AppError("validation_error", 422, "Şablonsuz asistan için tanım (model, talimat) gerekli")
        name, description = clean_name(name), clean_description(description)
        ids = clean_collection_ids(collection_ids)
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            if await uow.assistants.count() >= limits[Limit.ASSISTANTS_PER_TENANT]:
                raise AppError("assistant_limit_reached", 409,
                               f"Asistan sınırı ({limits[Limit.ASSISTANTS_PER_TENANT]}) dolu")
            await _require_collections(uow, ids)
            if definition is None:
                assert template is not None                   # yukarıda denetlendi
                definition = template.definition
            definition = definition.validated(limits[Limit.TOOLS_PER_ASSISTANT],
                                              frozenset(await available_skills(uow, self._skills)),
                                              await _approved_mcp(uow),
                                              (await uow.effective_limits())[Limit.MCP_PER_ASSISTANT],
                                              self._roles(actor.tenant_id))
            await _check_auto_tools(uow, definition)
            slug = _unique_slug(slug_base(name), await uow.assistants.slugs_like(slug_base(name)))
            await _check_delegates(uow, definition, slug)
            assistant_id = await uow.assistants.create(
                slug, name, description or (template.description if template else None),
                template.slug if template else None, template.version if template else None, definition, user_id)
            await uow.assistants.set_collections(assistant_id, ids)
            await uow.audit.append("assistant.created", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "template": template.slug if template else None,
                                           "collections": len(ids)})
            created = await uow.assistants.get(assistant_id)
        return _found(created)

    async def update(self, actor: Principal, assistant_id: UUID, name: str, description: str | None,
                     definition: Definition, collection_ids: list[UUID]) -> Assistant:
        actor.require_role(Role.OWNER, Role.ADMIN)
        name, description = clean_name(name), clean_description(description)
        ids = clean_collection_ids(collection_ids)
        async with self._scope(actor.tenant_id) as uow:
            current = _found(await uow.assistants.get(assistant_id))
            definition = definition.validated((await uow.effective_limits())[Limit.TOOLS_PER_ASSISTANT],
                                              frozenset(await available_skills(uow, self._skills)),
                                              await _approved_mcp(uow),
                                              (await uow.effective_limits())[Limit.MCP_PER_ASSISTANT],
                                              self._roles(actor.tenant_id))
            await _check_auto_tools(uow, definition)
            await _check_delegates(uow, definition, current.slug)
            await _require_collections(uow, ids)
            await uow.assistants.update(assistant_id, name, description, definition)
            await uow.assistants.set_collections(assistant_id, ids)
            await uow.audit.append("assistant.updated", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "prompt_changed":
                                           definition.system_prompt != current.definition.system_prompt,
                                           "tools": list(definition.tools), "collections": len(ids)})
            updated = await uow.assistants.get(assistant_id)
        return _found(updated)

    # --- yaşam döngüsü (ADR-043): taslak → sürüm → yayın; geri dönüş; kurumun yayın kuralları -----------------
    async def publish_check(self, actor: Principal, assistant_id: UUID) -> PublishCheck:
        """Yayın penceresi: değişiklik var mı, son değerlendirme bu taslakla mı, kurallar geçiyor mu."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            assistant = _found(await uow.assistants.get(assistant_id))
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
        actor.require_role(Role.OWNER, Role.ADMIN)
        if target not in ("all", "test"):
            raise AppError("validation_error", 422, "Yayın hedefi: all ya da test")
        note = clean_note(note)
        pending = None
        async with self._scope(actor.tenant_id) as uow:
            assistant = _found(await uow.assistants.get(assistant_id))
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
                _require_rules(check_rules(await uow.publish_rules.get(), assistant.draft_fingerprint,
                                           await uow.evals.latest_done(assistant_id)))
            four_eyes = await uow.approvals.rules()
            before = current.definition if current else None
            if approved is not None:
                _require_fresh(approved, assistant.draft_fingerprint)
            elif four_eyes.publish or (four_eyes.write and widens_write(before, assistant.definition)):
                pending = await uow.approvals.propose(actor.subject, Proposal(
                    "assistant_publish", str(assistant_id), assistant.name,
                    {"assistant_id": str(assistant_id), "note": note, "target": target}, assistant.draft_fingerprint,
                    definition_changes(before, assistant.definition, current.collection_ids if current else (),
                                       assistant.collection_ids), note))
            if pending is None:
                version = await uow.assistants.add_version(
                    assistant_id, assistant.definition, assistant.collection_ids,
                    await self._skill_snapshot(uow, assistant.definition), assistant.draft_fingerprint, note,
                    actor.subject, target)
                await uow.audit.append("assistant.published", resource=str(assistant_id), actor_type="user",
                                       detail={"version": version, "target": target,
                                               **(decided_audit(actor, approved) if approved
                                                  else {"by": actor.subject})})
                result = _found(await uow.assistants.get(assistant_id))
        if pending is not None:
            raise pending
        return result

    async def promote_check(self, actor: Principal, assistant_id: UUID) -> PublishCheck:
        """"Üretime al" penceresi (ADR-047): test sürümü üretimden farklı mı, kurallar test sürümüyle geçiyor mu."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            assistant = _found(await uow.assistants.get(assistant_id))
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
        actor.require_role(Role.OWNER, Role.ADMIN)
        pending = None
        async with self._scope(actor.tenant_id) as uow:
            assistant = _found(await uow.assistants.get(assistant_id))
            if assistant.test_version is None:
                raise AppError("environment_empty", 409, "Test ortamında sürüm yok; önce teste yayınla")
            if assistant.test_version == assistant.published_version:
                raise AppError("nothing_to_publish", 409, "Test sürümü zaten üretimde")
            tested = await uow.assistants.version(assistant_id, assistant.test_version)
            assert tested is not None
            _require_rules(check_rules(await uow.publish_rules.get(), tested.fingerprint,
                                       await uow.evals.latest_done(assistant_id)))
            four_eyes = await uow.approvals.rules()
            production = await uow.assistants.version(assistant_id, assistant.published_version) \
                if assistant.published_version else None
            before = production.definition if production else None
            pointer = f"{assistant.test_version}:{assistant.published_version}"
            if approved is not None:
                _require_fresh(approved, pointer)
            elif four_eyes.publish or (four_eyes.write and widens_write(before, tested.definition)):
                pending = await uow.approvals.propose(actor.subject, Proposal(
                    "assistant_promote", str(assistant_id), assistant.name,
                    {"assistant_id": str(assistant_id), "version": assistant.test_version}, pointer,
                    [change("version", assistant.published_version, assistant.test_version),
                     *definition_changes(before, tested.definition, production.collection_ids if production else (),
                                         tested.collection_ids)]))
            if pending is None:
                await uow.assistants.point(assistant_id, assistant.test_version, test=False, production=True)
                await uow.audit.append("assistant.promoted", resource=str(assistant_id), actor_type="user",
                                       detail={"version": assistant.test_version,
                                               "previous": assistant.published_version,
                                               **(decided_audit(actor, approved) if approved
                                                  else {"by": actor.subject})})
                result = _found(await uow.assistants.get(assistant_id))
        if pending is not None:
            raise pending
        return result

    async def versions(self, actor: Principal, assistant_id: UUID) -> tuple[Assistant, list[AssistantVersion]]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            assistant = _found(await uow.assistants.get(assistant_id))
            return assistant, await uow.assistants.versions(assistant_id)

    async def version(self, actor: Principal, assistant_id: UUID, version: int) -> AssistantVersion:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.assistants.get(assistant_id))
            found = await uow.assistants.version(assistant_id, version)
        if found is None:
            raise AppError("not_found", 404, "Sürüm bulunamadı")
        return found

    async def restore(self, actor: Principal, assistant_id: UUID, version: int, note: str | None) -> Assistant:
        """Eski sürüme dönüş: o sürümün içeriği YENİ sürüm olarak yayınlanır (geçmiş doğrusal) ve taslak da ona
        eşitlenir. Acil geri dönüş olduğu için yayın kuralları uygulanmaz (içerik zaten bir kez yayınlanmıştı)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            assistant = _found(await uow.assistants.get(assistant_id))
            old = await uow.assistants.version(assistant_id, version)
            if old is None:
                raise AppError("not_found", 404, "Sürüm bulunamadı")
            await _require_collections(uow, old.collection_ids)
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
                    if u.role in (Role.OWNER, Role.ADMIN) and u.subject != actor.subject:
                        await uow.jobs.enqueue(notify_job(actor.tenant_id, Notice.RESTORE_NOTICE,
                                                          f"{assistant_id}:{version}", u.id))
            restored = _found(await uow.assistants.get(assistant_id))
        return restored

    async def publish_rules(self, actor: Principal) -> tuple[PublishRules, ApprovalRules]:
        """Yayın kuralları (studio) ve dört göz bayrakları (platform onay sözleşmesi) birlikte."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.publish_rules.get(), await uow.approvals.rules()

    async def save_publish_rules(self, actor: Principal, min_eval_score: int | None,
                                 require_eval: bool, flags: dict[str, bool] | None = None,
                                 approved: ChangeRequest | None = None) -> tuple[PublishRules, ApprovalRules]:
        """Dört göz bayrakları (ADR-052) platformun onay sözleşmesinde; açmak için kurumda en az iki owner/admin olmalı
        (sözleşme denetler). Herhangi bir bayrak açıkken kuralların kendisini değiştirmek de onaya gider (tek yönetici
        bayrağı kapatıp atlayamasın)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        score, required = clean_rules(min_eval_score, require_eval)
        pending = None
        async with self._scope(actor.tenant_id) as uow:
            current, four_eyes = await uow.publish_rules.get(), await uow.approvals.rules()
            old_flags = four_eyes.flags()
            new_flags = old_flags | {k: bool(v) for k, v in (flags or {}).items() if k in old_flags}
            state = {"min_eval_score": current.min_eval_score, "require_eval": current.require_eval, **old_flags}
            wanted = {"min_eval_score": score, "require_eval": required, **new_flags}
            if approved is not None:
                _require_fresh(approved, digest(state))
            elif four_eyes.any and wanted != state:
                pending = await uow.approvals.propose(actor.subject, Proposal(
                    "publish_rules", "publish_rules", "Yayın kuralları", wanted, digest(state),
                    [change(k, state[k], wanted[k]) for k in wanted if state[k] != wanted[k]]))
            if pending is None:
                await uow.publish_rules.save(score, required, actor.subject)
                saved = await uow.approvals.save_rules(new_flags, actor.subject)
                await uow.audit.append("tenant.publish_rules_changed", actor_type="user",
                                       detail={"min_eval_score": score, "require_eval": required,
                                               **{f"four_eyes_{k}": v for k, v in new_flags.items()},
                                               **(decided_audit(actor, approved) if approved
                                                  else {"by": actor.subject})})
                result = (await uow.publish_rules.get(), saved)
        if pending is not None:
            raise pending
        return result

    async def _skill_snapshot(self, uow, definition: Definition) -> dict[str, dict]:
        """Yayına kopyalanan skill içerikleri (ADR-043/045): skill sonra değişse de yayın değişmez."""
        available = await available_skills(uow, self._skills)
        return {s: available[s].snapshot() for s in definition.skills if s in available}

    async def _skill_updates(self, uow, assistant: Assistant) -> list[SkillUpdate]:
        if assistant.published_version is None:
            return []
        published = await uow.assistants.version(assistant.id, assistant.published_version)
        return skill_updates(assistant.definition.skills, await available_skills(uow, self._skills),
                             published.skills_snapshot if published else None)

    # --- avatar (ADR-039) -------------------------------------------------------------------------------
    async def set_avatar_preset(self, actor: Principal, assistant_id: UUID, preset: str) -> Assistant:
        actor.require_role(Role.OWNER, Role.ADMIN)
        value = clean_preset(preset)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.assistants.get(assistant_id))
            await uow.assistants.set_avatar(assistant_id, value)
            await uow.audit.append("assistant.avatar_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"kind": "preset"})
            return _found(await uow.assistants.get(assistant_id))

    async def upload_avatar(self, actor: Principal, assistant_id: UUID, data: bytes) -> Assistant:
        actor.require_role(Role.OWNER, Role.ADMIN)
        if len(data) > MAX_UPLOAD_BYTES:
            raise AppError("avatar_too_large", 413, "Görsel en fazla 1 MB olabilir")
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.assistants.get(assistant_id))
        if self._normalize is None:
            raise AppError("avatar_invalid", 422, "Görsel yükleme bu kurulumda kapalı")
        image, sha = await asyncio.to_thread(self._normalize, data)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.assistants.get(assistant_id))
            await uow.assistants.save_avatar_image(assistant_id, image, sha)
            await uow.assistants.set_avatar(assistant_id, UPLOAD)
            await uow.audit.append("assistant.avatar_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"kind": "upload", "bytes": len(image)})
            return _found(await uow.assistants.get(assistant_id))

    async def reset_avatar(self, actor: Principal, assistant_id: UUID) -> Assistant:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.assistants.get(assistant_id))
            await uow.assistants.set_avatar(assistant_id, None)
            await uow.audit.append("assistant.avatar_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"kind": "default"})
            return _found(await uow.assistants.get(assistant_id))

    async def avatar_image(self, actor: Principal, assistant_id: UUID) -> tuple[bytes, str]:
        """Kurumun herkesi görür (asistanla sohbet eden herkes avatarı görür)."""
        async with self._scope(actor.tenant_id) as uow:
            found = await uow.assistants.avatar_image(assistant_id)
        if found is None:
            raise AppError("not_found", 404, "Avatar yok")
        return found

    async def delete(self, actor: Principal, assistant_id: UUID) -> None:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            current = _found(await uow.assistants.get(assistant_id))
            await uow.assistants.delete(assistant_id)
            # Konuşmalar ve geri bildirimler (conversations) olayla, aynı transaction'da (FK yerine, HS)
            await uow.events.publish(AssistantDeleted(actor.tenant_id, assistant_id))
            await uow.audit.append("assistant.deleted", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "slug": current.slug})


def _found(assistant: Assistant | None) -> Assistant:
    if assistant is None:
        raise AppError("not_found", 404, "Asistan bulunamadı")
    return assistant


async def _require_collections(uow, ids: tuple[UUID, ...]) -> None:
    """Bağlanacak koleksiyonlar bu kiracıda olmalı (FK de engeller; burada anlamlı hata için)."""
    for cid in ids:
        if await uow.collections.get(cid) is None:
            raise AppError("collection_not_found", 404, "Bağlanacak koleksiyon bulunamadı")


def _unique_slug(base: str, taken: set[str]) -> str:
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


def _require_rules(results: list[RuleResult]) -> None:
    failed = [r for r in results if not r.ok]
    if failed:
        raise AppError("publish_rule_failed", 409, " ".join(r.detail for r in failed),
                       [{"field": r.rule, "issue": "failed"} for r in failed])


async def _check_delegates(uow, definition: Definition, own_slug: str) -> None:
    """Alt asistanlar (ADR-047): kurumda, yayınlanmış, kendisi değil, sayı sınırında; iki yönlü bağ yok (B, A'yı
    çağırıyorsa A, B'yi çağıramaz). Daha uzun döngü çalışmada zincirle kesilir (ADR-054)."""
    if not definition.delegates:
        return
    cap = (await uow.effective_limits())[Limit.DELEGATES_PER_ASSISTANT]
    if len(definition.delegates) > cap:
        raise AppError("validation_error", 422, f"En fazla {cap} alt asistan")
    by_slug = {a.slug: a for a in await uow.assistants.list()}
    for d in definition.delegates:
        found = by_slug.get(d.assistant)
        if d.assistant == own_slug or found is None or found.published_version is None:
            raise AppError("delegate_invalid", 422,
                           f"Alt asistan kurumda yayınlanmış başka bir asistan olmalı: {d.assistant}")
        published = await uow.assistants.version(found.id, found.published_version)
        if published is not None and any(x.assistant == own_slug for x in published.definition.delegates):
            raise AppError("delegate_cycle", 422, f"{found.name} zaten bu asistana soruyor; iki yönlü bağ olmaz")


async def _check_auto_tools(uow, definition: Definition) -> None:
    """API'de otomatik yazma (ADR-046): liste yalnızca seçili bağlantıların kurumca açılmış yazma araçlarından."""
    if definition.api_write != "auto":
        return
    allowed = {t for c in await uow.mcp.list() if c.slug in definition.mcp for t in c.write_tools}
    unknown = [t for t in definition.api_auto_tools if t not in allowed]
    if unknown or not definition.api_auto_tools:
        raise AppError("validation_error", 422, "Otomatik yazma için seçili bağlantıların yazma araçlarından en az "
                       "birini seç" + (f"; tanınmayan: {', '.join(unknown)}" if unknown else ""))


async def _approved_mcp(uow) -> frozenset[str]:
    """Asistana yalnızca onaylı MCP bağlantıları verilebilir (ADR-021)."""
    return frozenset(c.slug for c in await uow.mcp.list() if c.status == "approved")


def _require_fresh(request: ChangeRequest, fingerprint: str) -> None:
    """Onaylanan istek, istek anındaki hedefe uygulanır; hedef değiştiyse geçersiz (yeniden istenmeli)."""
    if request.fingerprint != fingerprint:
        raise AppError("change_request_stale", 409, "Hedef istekten sonra değişti; isteği yeniden gönder")
