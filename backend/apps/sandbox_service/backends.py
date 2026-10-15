"""Oturum servisinin bağlaması (M1 adım 3): `SANDBOX_BACKEND` — docker (bugünkü yol) | agent-sandbox (kümede)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from k8s_agent_sandbox import AsyncSandboxClient
from k8s_agent_sandbox.models import SandboxdInClusterConnectionConfig
from kubernetes_asyncio import client as k8s_client
from kubernetes_asyncio import config as k8s_config

from modules.sandbox.adapters.docker_api import DockerApi
from modules.sandbox.adapters.k8s_cluster import K8sSandboxCluster
from modules.sandbox.domain.k8s import Images
from modules.sandbox.domain.spec import Limits
from modules.sandbox.services.agent_sessions import AgentSandboxSessions, Egress
from modules.sandbox.services.sessions import EgressConfig, SessionService


@asynccontextmanager
async def docker(settings, caps: Limits, transport: httpx.AsyncBaseTransport | None) -> AsyncIterator[SessionService]:
    runtime = "runc" if settings.sandbox_dev_runc else "runsc"
    async with httpx.AsyncClient(base_url=settings.docker_api_url, timeout=30.0, transport=transport) as client:
        egress = (EgressConfig(settings.sandbox_network, settings.sandbox_egress_addr,
                               settings.sandbox_egress_secret) if settings.egress_enabled else None)
        yield SessionService(DockerApi(client), settings.sandbox_image, runtime, caps,
                             settings.max_output_bytes, settings.max_file_bytes, egress)


@asynccontextmanager
async def agent_sandbox(settings, caps: Limits) -> AsyncIterator[AgentSandboxSessions]:
    """Küme içinde servis hesabıyla; `sandboxd`'ye sandbox'ın pod IP'sinden (şablonun ağ politikası yalnızca bu
    sürecin pod'unu kabul eder). Claim'leri servis yönetir: SDK'nın çıkışta silmesi kapalı."""
    k8s_config.load_incluster_config()
    async with k8s_client.ApiClient() as api:
        sandboxes = AsyncSandboxClient(SandboxdInClusterConnectionConfig(mode="in-cluster-pod-ip"), cleanup=False,
                                       api_client=api)
        images = Images(settings.sandbox_image, settings.sandboxd_image, settings.sandbox_runtime_class or None)
        # Ağ çıkışı (ADR-053, M1 adım 4): kümedeki vekil; ikisi de tanımlı değilse oturum ağsız
        egress = Egress(settings.sandbox_egress_addr, settings.sandbox_egress_secret) \
            if settings.sandbox_egress_addr and settings.sandbox_egress_secret else None
        try:
            yield AgentSandboxSessions(K8sSandboxCluster(api, sandboxes), images, caps, settings.max_output_bytes,
                                       settings.max_file_bytes, pool=settings.sandbox_warm_pool, egress=egress)
        finally:
            await sandboxes.close()
