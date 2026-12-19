"""docgen-service süreç testlerinin ortak parçaları: bellek içi nesne deposu ve şablon kayıtları, test imza anahtarları
(`docgen-portal`, `docgen-agent`, `docgen-runs` ve yabancı), uygulama (ASGI) ve HTTP istemcileri."""
from __future__ import annotations

import hashlib
import json
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from apps.docgen_service import main
from apps.docgen_service.config import DocgenSettings
from apps.docgen_service.dependencies import DocgenServices, build
from hisar_core.config import INFRA_DIR
from hisar_core.job_token import JOB_TOKEN_HEADER, JobTokens, JobTokenVerifier
from hisar_core.limits import Limit, load_defaults
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.docgen.adapters.http_files import HttpTemplateFiles
from modules.docgen.adapters.http_renderer import HttpPresentationRenderer
from modules.docgen.adapters.http_transport import HttpDocgenTransport
from modules.docgen.contract import DOCGEN_TOKEN_AUDIENCE, DOCGEN_TOKEN_SIGNERS
from modules.docgen.ports import TemplateRecord

DEFAULTS = load_defaults(INFRA_DIR / "limits.toml")
SIGNERS = (*DOCGEN_TOKEN_SIGNERS.values(), "yabanci")
_KEYS = {n: rsa.generate_private_key(public_exponent=65537, key_size=2048) for n in SIGNERS}
TOKENS = {"portal-api": "belirtec-portal", "agent-service": "belirtec-agent", "runs-worker": "belirtec-runs"}
BASE = "http://docgen-service"


def _sign(name: str):
    async def sign(claims: dict) -> str:
        return jwt.encode(claims, _KEYS[name], algorithm="RS256", headers={"kid": f"{name}-v1"})
    return sign


def job_tokens(name: str, audience: str = DOCGEN_TOKEN_AUDIENCE) -> JobTokens:
    return JobTokens(_sign(name), name, audience)


def verifier() -> JobTokenVerifier:
    keys = [{**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(_KEYS[n].public_key())), "kid": f"{n}-v1",
             "alg": "RS256", "use": "sig"} for n in DOCGEN_TOKEN_SIGNERS.values()]
    return JobTokenVerifier({"keys": keys}, DOCGEN_TOKEN_AUDIENCE, frozenset(DOCGEN_TOKEN_SIGNERS.values()))


class MemoryObjects:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.types: dict[str, str] = {}

    async def put(self, key, data, content_type):
        self.objects[key], self.types[key] = data, content_type

    async def get(self, key):
        return self.objects.get(key)

    async def delete(self, key):
        self.objects.pop(key, None)


@dataclass
class MemoryRecords:
    """Kurum → şablon kayıtları (RLS'in anlamı: kurum yalnızca kendi kayıtlarını görür)."""
    rows: dict[UUID, list[TemplateRecord]] = field(default_factory=dict)

    def add(self, tenant: UUID, objects: MemoryObjects, data: bytes, *, default: bool = False,
            logo: bytes | None = None) -> TemplateRecord:
        template_id = uuid4()
        key = f"docgen/{tenant}/{template_id}"
        objects.objects[key] = data
        logo_key = None
        if logo is not None:
            logo_key = f"docgen/{tenant}/{uuid4()}"
            objects.objects[logo_key] = logo
        now = datetime.now(UTC)
        record = TemplateRecord(id=template_id, name="Kurum", is_default=default, object_key=key, logo_key=logo_key,
                                inventory={}, size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                                created_by=None, created_at=now, updated_at=now)
        self.rows.setdefault(tenant, []).append(record)
        return record

    def __call__(self, tenant: UUID):
        mine = self.rows.get(tenant, [])

        class Repo:
            async def get(self, template_id):
                return next((r for r in mine if r.id == template_id), None)

            async def get_default(self):
                return next((r for r in mine if r.is_default), None)

        @asynccontextmanager
        async def scope():
            yield Repo()
        return scope()


def limits(**overrides: int):
    values = {**DEFAULTS, **{Limit(k): v for k, v in overrides.items()}}

    async def effective(_tenant):
        return values
    return effective


@dataclass
class World:
    objects: MemoryObjects
    records: MemoryRecords
    services: DocgenServices
    app: object


def world(settings: DocgenSettings | None = None, **limit_overrides: int) -> World:
    settings = settings or DocgenSettings()
    objects, records = MemoryObjects(), MemoryRecords()
    app = main.create_app()
    app.state.service_tokens = dict(TOKENS)
    services = build(settings, records, objects, limits(**limit_overrides), DEFAULTS, verifier=verifier())
    app.state.services = services
    return World(objects, records, services, app)


def client(w: World) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=w.app), base_url=BASE)


async def headers(caller: str, tenant: UUID, signer: str | None = None) -> dict[str, str]:
    token = await job_tokens(signer or DOCGEN_TOKEN_SIGNERS[caller]).for_tenant(tenant)
    return {SERVICE_TOKEN_HEADER: TOKENS[caller], JOB_TOKEN_HEADER: token}


def transport(w: World, caller: str) -> HttpDocgenTransport:
    http = httpx.AsyncClient(transport=httpx.ASGITransport(app=w.app))
    return HttpDocgenTransport(http, BASE, TOKENS[caller], job_tokens(DOCGEN_TOKEN_SIGNERS[caller]), timeout_s=30)


def files(w: World) -> HttpTemplateFiles:
    return HttpTemplateFiles(transport(w, "portal-api"))


def renderer(w: World, caller: str = "agent-service") -> HttpPresentationRenderer:
    return HttpPresentationRenderer(transport(w, caller))
