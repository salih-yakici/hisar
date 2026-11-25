"""knowledge sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from tests.contracts.knowledge.fakes.collection_group_refs import FakeCollectionGroupRefs as FakeCollectionGroupRefs
from tests.contracts.knowledge.fakes.collections import FakeCollections as FakeCollections
from tests.contracts.knowledge.fakes.collections import refresh_chunk_acl as refresh_chunk_acl
from tests.contracts.knowledge.fakes.document_reader import FakeDocumentReader as FakeDocumentReader
from tests.contracts.knowledge.fakes.documents import FakeDocuments as FakeDocuments
from tests.contracts.knowledge.fakes.ingest_queue import FakeIngestQueue as FakeIngestQueue
from tests.contracts.knowledge.fakes.library import FakeLibrary as FakeLibrary
from tests.contracts.knowledge.fakes.library import _Chunk as _Chunk
from tests.contracts.knowledge.fakes.library import _Collection as _Collection
from tests.contracts.knowledge.fakes.library import _Document as _Document
from tests.contracts.knowledge.fakes.object_store import FakeObjectStore as FakeObjectStore
from tests.contracts.knowledge.fakes.search_gateway import FakeSearchGateway as FakeSearchGateway
