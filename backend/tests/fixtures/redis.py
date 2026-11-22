"""Gerçek Redis (testcontainers, compose'taki özetli imaj): kira kapısı, çağrı anahtarı önbelleği, hız sınırı ve
oturum depolarının sözleşme testleri (ANAYASA §9) aynı oturum konteynerini paylaşır. Her test kendi önekini ya da
rastgele kimliğini kullanır; konteyner temizlenmez."""
import asyncio
import re

import pytest
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisDown
from testcontainers.core.container import DockerContainer

from hisar_core.config import INFRA_DIR

IMAGE = re.search(r"image:\s*(redis:\S+)", (INFRA_DIR / "compose.yml").read_text()).group(1)


@pytest.fixture(scope="session")
def redis_url():
    with DockerContainer(IMAGE).with_exposed_ports(6379) as container:
        yield f"redis://{container.get_container_host_ip()}:{container.get_exposed_port(6379)}/0"


@pytest.fixture
async def redis(redis_url):
    client = Redis.from_url(redis_url)
    for _ in range(100):                                    # konteyner ayağa kalkana kadar
        try:
            await client.ping()
            break
        except RedisDown:
            await asyncio.sleep(0.1)
    yield client
    await client.aclose()
