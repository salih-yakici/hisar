"""conversations sözleşmesi (ANAYASA §2, B2; M5): konuşmalar, Agent Protocol thread'leri, sohbet çağrısının biçimi,
ek, geri bildirim, soru konuları ve servis sözleşmeleri. Sözleşme paketi (M4 emsali): alt dosyalar aynı kurala
tabidir; diğer modüller yalnızca `modules.conversations.contract` import eder.
"""
from modules.conversations.contract.chat import (  # noqa: F401
    MAX_CONTENT,
    MAX_MESSAGES,
    PORTAL_ASSISTANT,
    ActionResult,
    AssistantGateway,
    ChatAnswer,
    ChatDelta,
    ChatEvent,
    ChatFile,
    ChatMessage,
    ChatProgress,
    ChatQueued,
    ChatSource,
    ChatStep,
    ChatUsage,
    ModelGateway,
    NotFound,
    PendingActionInfo,
    clean_messages,
)
from modules.conversations.contract.records import (  # noqa: F401
    GENERAL,
    ON_ASSISTANT_DELETED,
    ON_COLLECTION_DELETED,
    REASONS,
    TARGETS,
    Attachment,
    Candidate,
    Conversation,
    Feedback,
    FeedbackInput,
    QuestionInsightsView,
    QuestionSettings,
    Satisfaction,
    StoredMessage,
    Target,
)
from modules.conversations.contract.services import (  # noqa: F401
    Attachments,
    Chat,
    Conversations,
    ConversationsTablesFor,
    FeedbackLoop,
    QuestionInsights,
    StorageMasker,
)
from modules.conversations.contract.threads import (  # noqa: F401
    METADATA_MAX_CHARS,
    THREAD_SORTS,
    Thread,
    ThreadDeleted,
    Threads,
    clean_metadata,
)
