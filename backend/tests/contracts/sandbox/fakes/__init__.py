"""sandbox sözleşmesinin sahteleri (ANAYASA §9): bellek içi, gerçek uygulamanın (Postgres, nesne deposu, sandbox-service)
anlamıyla aynı."""
from tests.contracts.sandbox.fakes.domain_store import FakeDomainStore as FakeDomainStore
from tests.contracts.sandbox.fakes.sandbox_cluster import FakeSandboxCluster as FakeSandboxCluster
from tests.contracts.sandbox.fakes.sandbox_files import FakeSandboxFiles as FakeSandboxFiles
from tests.contracts.sandbox.fakes.sandbox_policy import FakeSandboxPolicy as FakeSandboxPolicy
from tests.contracts.sandbox.fakes.sandboxes import FakeSandboxes as FakeSandboxes
from tests.contracts.sandbox.fakes.sandboxes import OpenCall as OpenCall
