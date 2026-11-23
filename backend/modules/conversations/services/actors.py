"""Kişinin kurum kullanıcı kimliği (DZ4 §F): conversations servislerinin tek okuması."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from modules.conversations.ports import ConversationsUnit


async def current_user_id(uow: ConversationsUnit, actor: Principal) -> UUID:
    """Kişinin `users.id`'si (platform sözleşmesi, aynı işlemde); kurum kullanıcısı değilse 403."""
    user = await uow.users.get_by_subject(actor.subject)
    if user is None:
        raise AppError("forbidden", 403, "Kurum kullanıcısı değil")
    return user.id
