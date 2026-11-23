"""Gerçek nesne deposu (RustFS, compose'taki özetli imaj; testcontainers): nesne deposu istemcisinin testleri
(tests/core/test_objectstore.py) ve knowledge sözleşme testlerinin ham dosya tarafı (`S3ObjectStore`) aynı oturum
konteynerini paylaşır. Her test kendi kovasını (`fresh_bucket`) ya da önekini kullanır; konteyner temizlenmez."""
import re
import secrets
import time
import urllib.request

import pytest
from aiobotocore.session import get_session
from testcontainers.core.container import DockerContainer

from hisar_core.config import INFRA_DIR
from hisar_core.objectstore import S3Bucket, S3Config

ROOT_USER, ROOT_SECRET = "kok", "k" + secrets.token_urlsafe(16)    # "-" ile başlarsa rc bayrak sanır
IMAGE = re.search(r"image:\s*(rustfs/rustfs:\S+)", (INFRA_DIR / "compose.yml").read_text()).group(1)


@pytest.fixture(scope="session")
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


def admin_client(endpoint: str):
    return get_session().create_client("s3", endpoint_url=f"http://{endpoint}", region_name="us-east-1",
                                       aws_access_key_id=ROOT_USER, aws_secret_access_key=ROOT_SECRET)


@pytest.fixture
async def fresh_bucket(rustfs):
    """Teste özel boş kova (kök kullanıcıyla)."""
    _, endpoint = rustfs
    name = f"deneme-{secrets.token_hex(4)}"
    async with admin_client(endpoint) as s3:
        await s3.create_bucket(Bucket=name)
    b = S3Bucket(S3Config(endpoint, ROOT_USER, ROOT_SECRET), name)
    yield b
    await b.aclose()
