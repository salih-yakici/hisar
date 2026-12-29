"""sandbox `SandboxFiles` (ANAYASA §9 sözleşme testi; DZ3 A1). Aynı testler sahteye (`FakeSandboxFiles`) ve gerçek
uygulamaya (`S3SandboxFiles` → gerçek nesne deposu RustFS, teste özel kova: tests/fixtures/rustfs.py; CI'da koşar).

Kullanıcı tarafı — conversations `AttachmentService` (kod çalıştırmaya yüklenen ekin ham dosyası), harness
`RunService` / `FilesService` ve portal gömme görünümü (üretilen dosyanın indirilmesi) şuna dayanır:
- yazılan dosya aynı anahtarla okunur (tek kova: ham ek ve üretilen dosya aynı anahtar uzayında, kiracı öneki
  çağıranda); aynı anahtara yazma üstüne yazar, anahtarlar birbirini etkilemez;
- olmayan anahtar okununca None (hata değil); silme sessizdir (yoksa da, iki kez de);
- depo erişilemezse yazma / okuma `storage_unavailable` (502), silme yine sessiz (süpürücü sonra siler);
- konuşma arşivleri (CAK) kimlikle silinir: yalnız verilen kurumun verilen konuşmaları; olmayan sorun değil, erişilemeyen
  depo `storage_unavailable` (çağıran sayar).
"""
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.objectstore import S3Bucket, S3Config
from modules.sandbox.adapters.s3_files import S3SandboxFiles
from modules.sandbox.contract import SandboxFiles, workspace_key
from tests.contracts.sandbox.fakes import FakeSandboxFiles
from tests.fixtures.rustfs import ROOT_USER


@pytest.fixture(params=["sahte", "rustfs"])
def files(request):
    """→ (dosya deposu, erişilemeyen depoyu veren bağlam yöneticisi)."""
    if request.param == "sahte":
        @asynccontextmanager
        async def broken():
            down = FakeSandboxFiles()
            down.down = True
            yield down
        return FakeSandboxFiles(), broken
    bucket = request.getfixturevalue("fresh_bucket")
    _, endpoint = request.getfixturevalue("rustfs")

    @asynccontextmanager
    async def broken():                                  # yanlış kimlik: depo isteği reddeder
        wrong = S3Bucket(S3Config(endpoint, ROOT_USER, "yanlis-gizli-anahtar"), bucket.bucket)
        try:
            yield S3SandboxFiles(wrong)
        finally:
            await wrong.aclose()
    return S3SandboxFiles(bucket), broken


async def test_written_file_reads_back_and_overwrites(files):
    store, _ = files
    s: SandboxFiles = store
    tenant = uuid4()
    raw, generated = f"attachments/{tenant}/{uuid4()}", f"generated/{tenant}/{uuid4()}"
    await s.put_raw(raw, b"bolge,tutar\n", "text/csv")
    assert await s.read_generated(raw) == b"bolge,tutar\n"            # tek anahtar uzayı
    await s.put_raw(raw, b"yeni", "text/csv")
    await s.put_raw(generated, b"XLSX", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert await s.read_generated(raw) == b"yeni" and await s.read_generated(generated) == b"XLSX"


async def test_missing_key_is_none_and_delete_is_quiet(files):
    store, _ = files
    s: SandboxFiles = store
    key = f"attachments/{uuid4()}/{uuid4()}"
    assert await s.read_generated(key) is None
    await s.delete_raw(key)                                           # yokken sessiz
    await s.put_raw(key, b"x", "text/plain")
    other = f"attachments/{uuid4()}/{uuid4()}"
    await s.put_raw(other, b"kalsin", "text/plain")
    await s.delete_raw(key)
    await s.delete_raw(key)                                           # ikinci kez de sessiz
    assert await s.read_generated(key) is None and await s.read_generated(other) == b"kalsin"


async def test_unreachable_store_fails_reads_and_writes_but_not_deletes(files):
    _, broken = files
    key = f"generated/{uuid4()}/x"
    async with broken() as s:
        for call in (s.put_raw(key, b"x", "text/plain"), s.read_generated(key)):
            with pytest.raises(AppError) as exc:
                await call
            assert (exc.value.code, exc.value.status) == ("storage_unavailable", 502)
        await s.delete_raw(key)


async def test_workspaces_are_deleted_by_tenant_and_conversation(files):
    store, broken = files
    s: SandboxFiles = store
    acme, globex, first, second = uuid4(), uuid4(), uuid4(), uuid4()
    for tenant, chat in ((acme, first), (acme, second), (globex, first)):
        await s.put_raw(workspace_key(tenant, chat), b"arsiv", "application/gzip")
    await s.delete_workspaces(acme, [first, uuid4()])                 # olmayan arşiv sorun değil
    await s.delete_workspaces(acme, [])
    assert await s.read_generated(workspace_key(acme, first)) is None
    assert await s.read_generated(workspace_key(acme, second)) == b"arsiv"
    assert await s.read_generated(workspace_key(globex, first)) == b"arsiv"       # başka kurumun kaydı durur
    async with broken() as down:
        with pytest.raises(AppError) as exc:
            await down.delete_workspaces(acme, [second])
        assert (exc.value.code, exc.value.status) == ("storage_unavailable", 502)
