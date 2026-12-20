"""Sohbet resmi adaptörleri gerçek RustFS'te, kurulumla aynı politika dosyalarıyla (GR adım 4 politikaları, adım 6
adaptörleri; security koşul 7). Kurulum aracı ve oturum konteyneri `tests/core/test_objectstore.py`,
`tests/fixtures/rustfs.py`."""
import json
import secrets
from uuid import uuid4

import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from hisar_core.objectstore import S3Bucket, S3Config, StorageError
from modules.conversations.adapters.s3_images import S3ImageReader, S3ImageStore
from modules.conversations.contract import IMAGES_PREFIX, image_key, person_images_prefix
from tests.core.test_objectstore import _run_rc
from tests.fixtures.rustfs import ROOT_SECRET, ROOT_USER

IMAGE_USERS = {"portal-images": "conversations-portal", "agent-images": "conversations-agent",
               "ingest": "conversations-sweep"}


@pytest.fixture(scope="module")
def conversations_users(rustfs):
    """GR (K8, security koşul 7): `conversations` kovası ve üç kullanıcı, kurulumla aynı politika dosyalarıyla."""
    container, _ = rustfs
    secrets_ = {u: "k" + secrets.token_urlsafe(16) for u in IMAGE_USERS}
    lines = ["set -e; export HOME=/tmp", f"rc alias set yerel http://127.0.0.1:9000 {ROOT_USER} {ROOT_SECRET} >/dev/null",
             "rc bucket create -p yerel/conversations >/dev/null"]
    for user, policy in IMAGE_USERS.items():
        doc = json.dumps(json.loads((INFRA_DIR / "objectstore" / f"{policy}-policy.json").read_text()))
        lines += [f"printf '%s' '{doc}' > /tmp/{policy}.json", f"rc admin user add yerel {user} {secrets_[user]} >/dev/null",
                  f"rc admin policy create yerel {policy} /tmp/{policy}.json >/dev/null",
                  f"rc admin policy attach yerel {policy} --user {user} >/dev/null"]
    _run_rc(container, "\n".join([*lines, "echo tamam"]))
    return secrets_


async def test_chat_image_adapters_under_real_policies(rustfs, conversations_users):
    """Sohbet resmi adaptörleri kısıtlı kullanıcılarla: portal yazar / kişi önekini siler, okuyamaz, `images/` dışını
    ham istemciyle de listeleyemez; ajan yalnızca
    okur; süpürücü listeler / siler, okuyamaz ve yazamaz (security koşul 7; GR adım 4 politikaları, adım 6
    adaptörleri)."""
    _, endpoint = rustfs
    buckets = {u: S3Bucket(S3Config(endpoint, u, conversations_users[u]), "conversations") for u in IMAGE_USERS}
    root = S3Bucket(S3Config(endpoint, ROOT_USER, ROOT_SECRET), "conversations")
    portal, sweep = S3ImageStore(buckets["portal-images"]), S3ImageStore(buckets["ingest"])
    reader = S3ImageReader(buckets["agent-images"])
    tenant = uuid4()
    mine, theirs = image_key(tenant, "kc-ali", uuid4()), image_key(tenant, "kc-veli", uuid4())
    try:
        await root.put("disari/x", b"r", "text/plain")
        await portal.put(mine, b"1")
        await portal.put(theirs, b"2")
        with pytest.raises(AppError):
            await S3ImageReader(buckets["portal-images"]).read(tenant, mine)           # portal okuyamaz
        for prefix in ("", "disari/"):                     # adaptörün önek denetimi atlanır: politika engeller
            with pytest.raises(StorageError, match="AccessDenied"):
                [o async for o in buckets["portal-images"].list(prefix)]
        assert await reader.read(tenant, mine) == b"1"
        assert await reader.read(uuid4(), mine) is None                               # başka kurum: sorulmaz
        with pytest.raises(AppError):
            await S3ImageStore(buckets["agent-images"]).put(mine, b"x")                 # ajan yazamaz
        with pytest.raises(AppError):
            await S3ImageStore(buckets["agent-images"]).objects(IMAGES_PREFIX)          # ajan listeleyemez
        assert sorted(i.key for i in await sweep.objects(IMAGES_PREFIX)) == sorted([mine, theirs])
        with pytest.raises(AppError):
            await S3ImageReader(buckets["ingest"]).read(tenant, mine)                  # süpürücü okuyamaz
        with pytest.raises(AppError):
            await sweep.put(image_key(tenant, "kc-ali", uuid4()), b"x")                 # süpürücü yazamaz
        assert await portal.delete_prefix(person_images_prefix(tenant, "kc-ali")) == 1
        assert await reader.read(tenant, theirs) == b"2" and await reader.read(tenant, mine) is None
        await sweep.delete([theirs])
        assert [o.key async for o in root.list("")] == ["disari/x"]
    finally:
        await root.delete_prefix("")
        for b in (*buckets.values(), root):
            await b.aclose()
