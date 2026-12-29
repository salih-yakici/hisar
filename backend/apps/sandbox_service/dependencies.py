"""Oturum servisinin bağlaması (M1): agent-sandbox, kümede servis hesabıyla (küme istemcisi `in_cluster`)."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from apps.sandbox_service.config import SandboxSettings
from modules.sandbox.adapters.k8s_cluster import in_cluster
from modules.sandbox.domain.k8s import Images
from modules.sandbox.domain.spec import Limits
from modules.sandbox.services.agent_sessions import AgentSandboxSessions, Egress


@asynccontextmanager
async def agent_sandbox(settings: SandboxSettings, caps: Limits) -> AsyncGenerator[AgentSandboxSessions]:
    """Kümedeki oturum servisi: küme bağdaştırıcısı servis hesabıyla (`in_cluster`); imajlar, sınırlar, sıcak havuz
    ve ağ çıkışı ayardan."""
    images = Images(settings.sandbox_image, settings.sandboxd_image, settings.sandbox_runtime_class or None,
                    browser=settings.sandbox_browser_image or None)
    # Ağ çıkışı (ADR-053, M1 adım 4): kümedeki vekil; ikisi de tanımlı değilse oturum ağsız
    egress = Egress(settings.sandbox_egress_addr, settings.sandbox_egress_secret) \
        if settings.sandbox_egress_addr and settings.sandbox_egress_secret else None
    async with in_cluster() as cluster:
        yield AgentSandboxSessions(cluster, images, caps, settings.max_output_bytes, settings.max_file_bytes,
                                   pool=settings.sandbox_warm_pool, egress=egress,
                                   code_life_s=settings.max_code_life_s, open_max=settings.max_open_sessions)
