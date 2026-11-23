"""knowledge sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from tests.contracts.knowledge.fakes.collection_group_refs import FakeCollectionGroupRefs  # noqa: F401
from tests.contracts.knowledge.fakes.collections import FakeCollections, refresh_chunk_acl  # noqa: F401
from tests.contracts.knowledge.fakes.document_reader import FakeDocumentReader  # noqa: F401
from tests.contracts.knowledge.fakes.documents import FakeDocuments  # noqa: F401
from tests.contracts.knowledge.fakes.ingest_queue import FakeIngestQueue  # noqa: F401
from tests.contracts.knowledge.fakes.library import FakeLibrary, _Chunk, _Collection, _Document  # noqa: F401
from tests.contracts.knowledge.fakes.object_store import FakeObjectStore  # noqa: F401
from tests.contracts.knowledge.fakes.search_gateway import FakeSearchGateway  # noqa: F401
