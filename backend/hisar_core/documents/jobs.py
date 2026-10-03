"""İndeksleme işi sözleşmesi: portal-api kuyruğa atar, ingest-worker çalıştırır (docs/14:
deterministik iş kimliği — aynı sürüm iki kez kuyruğa girmez)."""
from uuid import UUID

INGEST_FUNCTION = "ingest_document"
QUEUE_KEY = "arq:queue"


def ingest_job_id(document_id: UUID, version: int) -> str:
    return f"ingest:{document_id}:{version}"
