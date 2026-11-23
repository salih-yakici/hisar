"""Oturum servisinin bağlaması (M1): agent-sandbox, kümede servis hesabıyla."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from k8s_agent_sandbox.async_sandbox_client import AsyncSandboxClient
from k8s_agent_sandbox.models import SandboxdInClusterConnectionConfig
from kubernetes_asyncio import client as k8s_client
from kubernetes_asyncio import config as k8s_config

from apps.sandbox_service.config import SandboxSettings
from modules.sandbox.adapters.k8s_cluster import K8sSandboxCluster
from modules.sandbox.domain.k8s import Images
from modules.sandbox.domain.spec import Limits
from modules.sandbox.services.agent_sessions import AgentSandboxSessions, Egress


@asynccontextmanager
async def agent_sandbox(settings: SandboxSettings, caps: Limits) -> AsyncGenerator[AgentSandboxSessions]:
    """Küme içinde servis hesabıyla; `sandboxd`'ye sandbox'ın pod IP'sinden (şablonun ağ politikası yalnızca bu
    sürecin pod'unu kabul eder). Claim'leri servis yönetir: SDK'nın çıkışta silmesi kapalı."""
    k8s_config.load_incluster_config()
    async with k8s_client.ApiClient() as api:
        sandboxes = AsyncSandboxClient(SandboxdInClusterConnectionConfig(mode="in-cluster-pod-ip"), cleanup=False,
                                       api_client=api)
        images = Images(settings.sandbox_image, settings.sandboxd_image, settings.sandbox_runtime_class or None,
                        browser=settings.sandbox_browser_image or None)
        # Ağ çıkışı (ADR-053, M1 adım 4): kümedeki vekil; ikisi de tanımlı değilse oturum ağsız
        egress = Egress(settings.sandbox_egress_addr, settings.sandbox_egress_secret) \
            if settings.sandbox_egress_addr and settings.sandbox_egress_secret else None
        try:
            yield AgentSandboxSessions(K8sSandboxCluster(api, sandboxes), images, caps, settings.max_output_bytes,
                                       settings.max_file_bytes, pool=settings.sandbox_warm_pool, egress=egress)
        finally:
            await sandboxes.close()
