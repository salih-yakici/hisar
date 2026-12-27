"""`ConversationsTablesFor`'un uygulaması: çağıranın açık transaction'ında conversations tabloları (portalın kiracı
işlemi)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from modules.conversations.adapters.pg_attachments import PgAttachmentRepository
from modules.conversations.adapters.pg_conversations import PgConversationRepository
from modules.conversations.adapters.pg_feedback import PgFeedbackRepository
from modules.conversations.adapters.pg_group_refs import PgProjectGroupRefs
from modules.conversations.adapters.pg_project_prompts import PgProjectPromptRepository
from modules.conversations.adapters.pg_project_shares import PgProjectShareRepository
from modules.conversations.adapters.pg_projects import PgProjectRepository
from modules.conversations.adapters.pg_questions import PgQuestionInsightRepository


class PgConversationsTables:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self.conversations = PgConversationRepository(session, tenant_id)
        self.attachments = PgAttachmentRepository(session, tenant_id)
        self.feedback = PgFeedbackRepository(session, tenant_id)
        self.questions = PgQuestionInsightRepository(session, tenant_id)
        self.projects = PgProjectRepository(session, tenant_id)
        self.project_prompts = PgProjectPromptRepository(session, tenant_id)
        self.project_shares = PgProjectShareRepository(session, tenant_id)
        self.group_refs = PgProjectGroupRefs(session, tenant_id)
