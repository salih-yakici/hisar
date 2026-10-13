"""İndeksleme işi sözleşmesi: portal-api kuyruğa koyar, ingest-worker yürütür (ANAYASA §5, §8; H17).

İş kimliği deterministik: aynı sürüm iki kez kuyruğa girmez. Kuyruk kiracı başına bölümlü: bir kurumun toplu
yüklemesi diğerlerini bekletmez.
"""
from uuid import UUID

from hisar_core.jobs import Job

INGEST_APP = "hisar-ingest"
INGEST_QUEUE = "ingest"
INGEST_WORKFLOW = "knowledge.ingest"


def ingest_job_id(document_id: UUID, version: int) -> str:
    return f"ingest:{document_id}:{version}"


def ingest_job(tenant_id: UUID, document_id: UUID, version: int) -> Job:
    return Job(app=INGEST_APP, queue=INGEST_QUEUE, workflow=INGEST_WORKFLOW,
               job_id=ingest_job_id(document_id, version), args=(tenant_id, document_id, version),
               partition=str(tenant_id))
