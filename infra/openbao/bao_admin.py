"""OpenBao yönetimi (SG F1, ADR-091): `make bao-*` hedefleri bunu çağırır. Komutlar kapsayıcıdaki `bao` CLI'ına
`docker compose exec` ile gider; kök belirteci ortamdan geçer (komut satırına yazılmaz), hiçbir sır ekrana basılmaz.

  init           ilk kurulum: kurtarma anahtarları + kök belirteci → infra/secrets/openbao-init.json (600)
  bootstrap      services.toml'a göre motorlar, servis politikaları ve AppRole'ler (yeniden uygulanabilir)
  root-revoke    kök belirtecini iptal eder (dosyadaki kurtarma anahtarları kalır)
  root-generate  kurtarma anahtarlarıyla yeni kök belirteci üretir (dosyaya yazar)
  snapshot       gömülü depolamanın anlık görüntüsü → infra/backups/openbao-<zaman>.snap
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
INFRA = HERE.parent
INIT_FILE = Path(os.environ.get("BAO_INIT_FILE", INFRA / "secrets" / "openbao-init.json"))  # deneme kurulumu ayrı dosya
SERVICES = HERE / "services.toml"
POLICY_PREFIX = "svc-"
RECOVERY_SHARES, RECOVERY_THRESHOLD = 3, 2


def load_services(path: Path = SERVICES) -> tuple[dict, dict[str, dict]]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return data["settings"], data.get("services", {})


def render_policy(service: str, settings: dict, spec: dict) -> str:
    """Servisin politikası: yalnızca kendi KV sırrını okur."""
    mount = settings["mount"]
    return (f"# Üretildi: infra/openbao/services.toml › {service} (elle düzenleme; bao_admin.py bootstrap)\n"
            f'path "{mount}/data/{service}" {{\n  capabilities = ["read"]\n}}\n')


def role_args(service: str, settings: dict) -> list[str]:
    net = settings["network"]
    return [f"token_policies={POLICY_PREFIX}{service}", f"token_ttl={settings['token_ttl']}",
            f"token_max_ttl={settings['token_max_ttl']}", f"secret_id_bound_cidrs={net}",
            f"token_bound_cidrs={net}", "secret_id_ttl=0", "token_type=service"]


class Bao:
    def __init__(self, token: str | None = None) -> None:
        self._compose = shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))
        self._token = token

    def run(self, *args: str, stdin: str | None = None, check: bool = True) -> str:
        env = dict(os.environ)
        cmd = [*self._compose, "exec", "-T"]
        if self._token:
            env["BAO_TOKEN"] = self._token
            cmd += ["-e", "BAO_TOKEN"]
        r = subprocess.run([*cmd, "openbao", "bao", *args], input=stdin, capture_output=True, text=True, env=env,
                           check=False, cwd=INFRA)
        if check and r.returncode != 0:
            raise SystemExit(f"HATA: bao {args[0]} {args[1] if len(args) > 1 else ''}: {r.stderr.strip()[:300]}")
        return r.stdout

    def json(self, *args: str) -> dict:
        return json.loads(self.run(*args, "-format=json") or "{}")


def _write_init(data: dict) -> None:
    INIT_FILE.parent.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(INIT_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)


def _read_init() -> dict:
    if not INIT_FILE.exists():
        raise SystemExit(f"HATA: {INIT_FILE.name} yok (make bao-init)")
    return json.loads(INIT_FILE.read_text())


def _root() -> str:
    token = _read_init().get("root_token") or ""
    if not token:
        raise SystemExit("HATA: kök belirteci iptal edilmiş; make bao-root (kurtarma anahtarlarıyla)")
    return token


def init() -> None:
    if INIT_FILE.exists():
        raise SystemExit(f"HATA: {INIT_FILE.name} zaten var; kasa kurulmuş")
    status = json.loads(Bao().run("status", "-format=json", check=False) or "{}")
    if status.get("initialized"):
        raise SystemExit("HATA: kasa kurulmuş ama kurulum dosyası yok; kurtarma anahtarlarıyla make bao-root")
    out = Bao().json("operator", "init", f"-recovery-shares={RECOVERY_SHARES}",
                     f"-recovery-threshold={RECOVERY_THRESHOLD}")
    _write_init({"recovery_keys_b64": out["recovery_keys_b64"], "root_token": out["root_token"]})
    print(f">> Kasa kuruldu. Kurtarma anahtarları ({RECOVERY_THRESHOLD}/{RECOVERY_SHARES}) ve kök belirteci: "
          f"infra/secrets/openbao-init.json (600). Anahtarları çevrimdışı sakla; sonra make bao-bootstrap.")


def bootstrap() -> None:
    bao = Bao(_root())
    settings, services = load_services()
    if "to-stdout/" not in bao.json("audit", "list"):                     # bao.hcl'de tanımlı (2.x API'yi reddeder)
        raise SystemExit("HATA: denetim kaydı etkin değil (bao.hcl audit bloğu; kapsayıcıyı yeniden başlat)")
    mounts = bao.json("secrets", "list")
    for path, kind in ((f"{settings['mount']}/", "kv-v2"), ("transit/", "transit"), ("database/", "database")):
        if path not in mounts:
            bao.run("secrets", "enable", f"-path={path.rstrip('/')}", kind)
    if "approle/" not in bao.json("auth", "list"):
        bao.run("auth", "enable", "approle")
    for service, spec in services.items():
        bao.run("policy", "write", f"{POLICY_PREFIX}{service}", "-", stdin=render_policy(service, settings, spec))
        bao.run("write", f"auth/approle/role/{service}", *role_args(service, settings))
    stale_policies = [p for p in bao.json("policy", "list")
                      if p.startswith(POLICY_PREFIX) and p[len(POLICY_PREFIX):] not in services]
    for p in stale_policies:
        bao.run("policy", "delete", p)
    roles = bao.run("list", "-format=json", "auth/approle/role", check=False)
    for role in (json.loads(roles) if roles.strip() else []):
        if role not in services and role != BREAK_GLASS:
            bao.run("delete", f"auth/approle/role/{role}")
    print(f">> Kasa hazır: {len(services)} servis politikası ve AppRole; KV `{settings['mount']}/`, transit, "
          f"veritabanı motoru, denetim kaydı.")


# OpenBao 2.6+: kök üretme ucu kimlik ister (kimliksiz uç kapalı). Kök iptal edilmeden önce yalnızca bu uca yetkili
# acil durum kimliği kurulur; yine kurtarma anahtarlarının yeter sayısı gerekir. Yalnızca kapsayıcının içinden.
BREAK_GLASS = "break-glass"
BREAK_GLASS_POLICY = """# Üretildi: bao_admin.py (acil durum: yalnızca kurtarma anahtarlarıyla kök üretme)
path "sys/generate-root-token/attempt" {
  capabilities = ["create", "read", "update", "delete", "sudo"]
}
path "sys/generate-root-token/update" {
  capabilities = ["create", "update", "sudo"]
}
"""


def _break_glass(bao: Bao) -> dict:
    bao.run("policy", "write", BREAK_GLASS, "-", stdin=BREAK_GLASS_POLICY)
    bao.run("write", f"auth/approle/role/{BREAK_GLASS}", f"token_policies={BREAK_GLASS}", "token_ttl=15m",
            "token_max_ttl=1h", "secret_id_ttl=0", "secret_id_bound_cidrs=127.0.0.1/32",
            "token_bound_cidrs=127.0.0.1/32", "token_no_default_policy=true")
    role_id = bao.json("read", f"auth/approle/role/{BREAK_GLASS}/role-id")["data"]["role_id"]
    secret_id = bao.json("write", "-f", f"auth/approle/role/{BREAK_GLASS}/secret-id")["data"]["secret_id"]
    return {"role_id": role_id, "secret_id": secret_id}


def root_revoke() -> None:
    bao = Bao(_root())
    data = _read_init()
    data["break_glass"] = _break_glass(bao)
    _write_init(data)                                   # önce kimlik, sonra iptal: kasa yönetimsiz kalmaz
    bao.run("token", "revoke", "-self")
    data["root_token"] = ""
    _write_init(data)
    print(">> Kök belirteci iptal edildi (acil durum kimliği kurulum dosyasında). Yeniden gerekince: make bao-root")


def root_generate() -> None:
    data = _read_init()
    glass = data.get("break_glass") or {}
    if not glass:
        raise SystemExit("HATA: acil durum kimliği yok (kök iptal edilmeden önce make bao-root-revoke kurar)")
    login = json.loads(Bao().run("write", "-format=json", "auth/approle/login", f"role_id={glass['role_id']}",
                                 "secret_id=-", stdin=glass["secret_id"]))
    bao = Bao(login["auth"]["client_token"])
    otp = bao.run("operator", "generate-root", "-generate-otp").strip()
    nonce, encoded = bao.json("operator", "generate-root", "-init", f"-otp={otp}")["nonce"], ""
    for key in data["recovery_keys_b64"][:RECOVERY_THRESHOLD]:
        step = json.loads(bao.run("operator", "generate-root", f"-nonce={nonce}", "-format=json", "-", stdin=key))
        encoded = step.get("encoded_token") or encoded
    token = bao.run("operator", "generate-root", f"-decode={encoded}", f"-otp={otp}").strip()
    data["root_token"] = token
    _write_init(data)
    print(">> Yeni kök belirteci kurulum dosyasında. İş bitince make bao-root-revoke")


def snapshot() -> None:
    bao = Bao(_root())
    bao.run("operator", "raft", "snapshot", "save", "/tmp/hisar.snap")
    out = INFRA / "backups" / f"openbao-{time.strftime('%Y%m%d-%H%M%S')}.snap"
    out.parent.mkdir(exist_ok=True)
    compose = shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))
    with open(out, "wb") as f:
        subprocess.run([*compose, "exec", "-T", "openbao", "cat", "/tmp/hisar.snap"], stdout=f, check=True, cwd=INFRA)
    bao.run("operator", "raft", "snapshot", "inspect", "/tmp/hisar.snap")
    subprocess.run([*compose, "exec", "-T", "openbao", "rm", "-f", "/tmp/hisar.snap"], check=True, cwd=INFRA)
    os.chmod(out, 0o600)
    print(f">> Anlık görüntü: {out.relative_to(INFRA)} (şifreli; kilit anahtarı OLMADAN açılmaz — anahtarı ayrı sakla)")


COMMANDS = {"init": init, "bootstrap": bootstrap, "root-revoke": root_revoke, "root-generate": root_generate,
            "snapshot": snapshot}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        raise SystemExit(f"kullanım: bao_admin.py {{{'|'.join(COMMANDS)}}}")
    COMMANDS[sys.argv[1]]()
