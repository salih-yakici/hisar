"""Nesne deposu istemcisinin sözleşmesi — gerçek RustFS'e karşı (compose'taki özetli imaj, testcontainers).

Politika dosyaları da (infra/objectstore) gerçekten uygulanır: kısıtlı kullanıcı yetkisi olmayan kovaya yazamaz.
"""
import json
import re
import secrets
import time
import urllib.request

import pytest
from aiobotocore.session import get_session
from testcontainers.core.container import DockerContainer

from hisar_core.config import INFRA_DIR
from hisar_core.objectstore import S3Bucket, S3Config, StorageError

ROOT_USER, ROOT_SECRET = "kok", secrets.token_urlsafe(16)
IMAGE = re.search(r"image:\s*(rustfs/rustfs:\S+)", (INFRA_DIR / "compose.yml").read_text()).group(1)
RC_IMAGE = re.search(r"image:\s*&rc-image\s+(rustfs/rc:\S+)|image:\s*(rustfs/rc:\S+)",
                     (INFRA_DIR / "compose.yml").read_text())


def _rc_image() -> str:
    return next(g for g in RC_IMAGE.groups() if g)


@pytest.fixture(scope="module")
def rustfs():
    container = (DockerContainer(IMAGE).with_env("RUSTFS_ACCESS_KEY", ROOT_USER)
                 .with_env("RUSTFS_SECRET_KEY", ROOT_SECRET).with_env("RUSTFS_VOLUMES", "/data")
                 .with_exposed_ports(9000))
    with container:
        endpoint = f"{container.get_container_host_ip()}:{container.get_exposed_port(9000)}"
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://{endpoint}/health", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        yield container, endpoint


async def _admin(endpoint: str):
    return get_session().create_client("s3", endpoint_url=f"http://{endpoint}", region_name="us-east-1",
                                       aws_access_key_id=ROOT_USER, aws_secret_access_key=ROOT_SECRET)


@pytest.fixture
async def bucket(rustfs):
    _, endpoint = rustfs
    name = f"deneme-{secrets.token_hex(4)}"
    async with await _admin(endpoint) as s3:
        await s3.create_bucket(Bucket=name)
    b = S3Bucket(S3Config(endpoint, ROOT_USER, ROOT_SECRET), name)
    yield b
    await b.aclose()


async def test_put_get_modified_and_missing(bucket):
    await bucket.put("t/1/a.txt", b"merhaba", "text/plain")
    assert await bucket.get("t/1/a.txt") == b"merhaba"
    assert (await bucket.modified("t/1/a.txt")) is not None
    assert await bucket.get("t/1/yok.txt") is None
    assert await bucket.modified("t/1/yok.txt") is None


async def test_put_accepts_file_object(bucket, tmp_path):
    path = tmp_path / "x.bin"
    path.write_bytes(b"0123456789")
    with path.open("rb") as f:
        f.read(3)                                         # konum ne olursa olsun baştan yazılır
        await bucket.put("dosya", f, "application/octet-stream", size=10)
    assert await bucket.get("dosya") == b"0123456789"


async def test_list_pages_and_delete_prefix_in_batches(bucket):
    keys = [f"p/{i:05d}" for i in range(1105)]             # > 1.000: sayfalama ve parçalı silme
    for k in keys:
        await bucket.put(k, b"x", "text/plain")
    await bucket.put("baska/1", b"x", "text/plain")
    listed = [o.key async for o in bucket.list("p/")]
    assert listed == keys
    assert await bucket.delete_prefix("p/") == 1105
    assert [o.key async for o in bucket.list("p/")] == []
    assert await bucket.get("baska/1") == b"x"


@pytest.fixture(scope="module")
def portal_docs_user(rustfs):
    """Kovalar + kısıtlı kullanıcı, kurulumla aynı araçla (rc) ve aynı politika dosyasıyla."""
    container, _ = rustfs
    secret = secrets.token_urlsafe(16)
    policy = json.dumps(json.loads((INFRA_DIR / "objectstore" / "documents-portal-policy.json").read_text()))
    script = f"""set -e; export HOME=/tmp
        rc alias set yerel http://127.0.0.1:9000 {ROOT_USER} {ROOT_SECRET} >/dev/null
        for b in documents sandbox; do rc bucket create -p yerel/$b >/dev/null; done
        printf '%s' '{policy}' > /tmp/p.json
        rc admin user add yerel portal-docs {secret} >/dev/null
        rc admin policy create yerel documents-portal /tmp/p.json >/dev/null
        rc admin policy attach yerel documents-portal --user portal-docs >/dev/null; echo tamam"""
    rc = (DockerContainer(_rc_image())
          .with_kwargs(network_mode=f"container:{container.get_wrapped_container().id}", entrypoint=["/bin/sh", "-c"])
          .with_command([script]))
    with rc:
        for _ in range(60):
            rc.get_wrapped_container().reload()
            if rc.get_wrapped_container().status == "exited":
                break
            time.sleep(0.5)
        assert b"tamam" in rc.get_logs()[0], rc.get_logs()
    return secret


async def test_restricted_user_cannot_write_foreign_bucket(rustfs, portal_docs_user):
    """Politika dosyası gerçekten uygulanır: portal-docs yalnızca doküman kovasına yazar (security Z7)."""
    _, endpoint = rustfs
    docs = S3Bucket(S3Config(endpoint, "portal-docs", portal_docs_user), "documents")
    sandbox = S3Bucket(S3Config(endpoint, "portal-docs", portal_docs_user), "sandbox")
    try:
        await docs.put("t/x/c/y/d/z/v1", b"ok", "text/plain")
        with pytest.raises(StorageError):
            await sandbox.put("attachments/x", b"no", "text/plain")
    finally:
        await docs.aclose()
        await sandbox.aclose()
