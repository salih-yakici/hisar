"""Nesne deposu (RustFS) anahtarları (docs/02 › Göç 0008). Dosya adı anahtarda YOK: kullanıcı girdisi yol olmasın."""
from uuid import UUID

OBJECT_KEY_PARTS = 7         # t/<t>/c/<c>/d/<d>/v<n> (`object_key`)


def tenant_prefix(tenant_id: UUID) -> str:
    return f"t/{tenant_id}/c/"


def collection_prefix(tenant_id: UUID, collection_id: UUID) -> str:
    return f"{tenant_prefix(tenant_id)}{collection_id}/"


def document_prefix(tenant_id: UUID, collection_id: UUID, document_id: UUID) -> str:
    return f"{collection_prefix(tenant_id, collection_id)}d/{document_id}/"


def object_key(tenant_id: UUID, collection_id: UUID, document_id: UUID, version: int) -> str:
    return f"{document_prefix(tenant_id, collection_id, document_id)}v{version}"
