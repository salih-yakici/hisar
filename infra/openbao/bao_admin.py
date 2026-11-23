"""OpenBao yönetimi (SG F1, ADR-091): `make bao-*` hedefleri bunu çağırır. Komutlar kapsayıcıdaki `bao` CLI'ına
`docker compose exec` ile gider; kök belirteci ortamdan geçer (komut satırına yazılmaz), hiçbir sır ekrana basılmaz.

  init           ilk kurulum: kurtarma anahtarları + kök belirteci → infra/secrets/openbao-init.json (600)
  bootstrap      services.toml'a göre motorlar, servis politikaları ve AppRole'ler (yeniden uygulanabilir); eksik servis
                 kimlik dosyalarını yazar (infra/secrets/approle/<servis>.json)
  import         uygulama sırlarını (hisar/shared) eksikse bir kez üretir, servis sırlarını şablonlarla .env +
                 shared'den kasaya yazar (yeniden uygulanabilir; var olan uygulama sırrı yeniden üretilmez)
  rotate AD      bir uygulama sırrını yeniler ve servis sırlarını yeniden yazar (sonra make up-app)
  set AD         isteğe bağlı uygulama sırrını stdin'den yazar (make marketplace-keys, make ingest-key)
  env-prune      uygulama sırlarını .env'den siler (önce kasada olduklarını doğrular)
  identities     bütün servis kimliklerinin gizli değerini yeniler (servisler yeniden başlatılır)
  root-revoke    kök belirtecini iptal eder (dosyadaki kurtarma anahtarları kalır)
  root-generate  kurtarma anahtarlarıyla yeni kök belirteci üretir (dosyaya yazar)
  snapshot       gömülü depolamanın anlık görüntüsü → infra/backups/openbao-<zaman>.snap
  seal-export    kilit anahtarının parolayla şifreli emaneti → infra/secrets/openbao-seal-<tarih>.enc (çevrimdışına)
  restore-verify son anlık görüntüyü emanetteki anahtarla geçici kasada açar (tatbikat; canlıya dokunmaz)
  with-db-creds -- KOMUT
                 yalnızca yerel (HISAR_ENV=local): `live-tests` kimliğiyle geçici veritabanı kullanıcısı alır, KOMUT'u
                 DATABASE_URL ortamıyla çalıştırır (parola basılmaz), bitince belirteci ve kullanıcıyı iptal eder
                 (make test-live)

seal-export / restore-verify `cryptography` ister: Makefile backend ortamıyla çalıştırır (uv run). Parola
`BAO_SEAL_PASSPHRASE`'ten ya da sorulur; ekrana basılmaz.
"""
from __future__ import annotations

import base64
import json
import os
import re
import secrets
import shlex
import subprocess
import sys
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
MIN_SNAPSHOT_BYTES = 1024          # daha küçük anlık görüntü bozuk / boş sayılır
MIN_PASSPHRASE_CHARS = 16
SEAL_KEY_BYTES = 32                # mühür anahtarı (AES-256)
INFRA = HERE.parent
APPROLE_DIR = INFRA / "secrets" / "approle"
ENV_FILE = INFRA / ".env"
_TEMPLATE = re.compile(r"\$\{([A-Z][A-Z0-9_]*)(?::-([^}]*))?\}")
INIT_FILE = Path(os.environ.get("BAO_INIT_FILE", INFRA / "secrets" / "openbao-init.json"))  # deneme kurulumu ayrı dosya
# Sunucuda kalan yerel kimlikler (yedek, sır yazıcı): kurulum dosyası (kurtarma anahtarları, acil durum kimliği)
# çevrimdışına taşınırken bunlar make bao-snapshot ve make env-sync için kalır. Yalnızca kapsayıcının içinden geçerli.
LOCAL_FILE = Path(os.environ.get("BAO_LOCAL_FILE", INFRA / "secrets" / "openbao-local.json"))
SERVICES = HERE / "services.toml"
POLICY_PREFIX = "svc-"
RECOVERY_SHARES, RECOVERY_THRESHOLD = 3, 2


def load_services(path: Path = SERVICES) -> tuple[dict, dict[str, dict]]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    services = data.get("services", {})
    for name, keys in data.get("transit", {}).items():
        services[name]["transit"] = keys
    for table, field in (("transit_sign", "transit_sign"), ("transit_public", "transit_public")):
        for name, keys in data.get(table, {}).items():
            services[name][field] = keys
    return data["settings"], services


TRANSIT_MOUNT = "transit"


def transit_keys(services: dict) -> list[str]:
    return sorted({k for spec in services.values() for k in spec.get("transit", [])})


def sign_keys(services: dict) -> list[str]:
    return sorted({k for spec in services.values() for k in (*spec.get("transit_sign", []),
                                                               *spec.get("transit_public", []))})


def sign_key_types(path: Path = SERVICES) -> dict[str, str]:
    return tomllib.loads(path.read_text(encoding="utf-8")).get("transit_key_types", {})


def render_policy(service: str, settings: dict, spec: dict) -> str:
    """Servisin politikası: yalnızca kendi KV sırrını okur; veritabanı kullanıyorsa kendi kalıcı kullanıcısının
    güncel parolasını okur (SR)."""
    mount = settings["mount"]
    policy = (f"# Üretildi: infra/openbao/services.toml › {service} (elle düzenleme; bao_admin.py bootstrap)\n"
              f'path "{mount}/data/{service}" {{\n  capabilities = ["read"]\n}}\n')
    for key in spec.get("transit", []):
        policy += (f'path "{TRANSIT_MOUNT}/encrypt/{key}" {{\n  capabilities = ["update"]\n}}\n'
                   f'path "{TRANSIT_MOUNT}/decrypt/{key}" {{\n  capabilities = ["update"]\n}}\n'
                   f'path "{TRANSIT_MOUNT}/rewrap/{key}" {{\n  capabilities = ["update"]\n}}\n')
    for key in spec.get("transit_sign", []):
        policy += (f'path "{TRANSIT_MOUNT}/sign/{key}" {{\n  capabilities = ["update"]\n}}\n'
                   f'path "{TRANSIT_MOUNT}/keys/{key}" {{\n  capabilities = ["read"]\n}}\n')
    for key in spec.get("transit_public", []):
        policy += f'path "{TRANSIT_MOUNT}/keys/{key}" {{\n  capabilities = ["read"]\n}}\n'
    if spec.get("env", {}).get("DATABASE_ROLE"):
        policy += f'path "{DB_MOUNT}/static-creds/{service}" {{\n  capabilities = ["read"]\n}}\n'
    return policy


DB_MOUNT, DB_CONFIG = "database", "hisar"
DB_ROLES = HERE / "db-roles.toml"


def load_db_roles(path: Path = DB_ROLES) -> dict[str, list[str]]:
    return tomllib.loads(path.read_text(encoding="utf-8"))["processes"]


def db_user(service: str) -> str:
    """Sürecin kalıcı Postgres kullanıcısı (SR; make db-module-roles kurar, backend/scripts/db_roles.py)."""
    return "hisar_svc_" + service.replace("-", "_")


def _psql(sql: str) -> None:
    """Süper kullanıcıyla postgres kapsayıcısında; SQL stdin'den (parola komut satırına ve loga düşmez)."""
    compose = shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))
    subprocess.run([*compose, "exec", "-T", "postgres", "sh", "-c",
                    'psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d "$POSTGRES_DB"'],
                   input=sql.encode(), check=True, cwd=INFRA, stdout=subprocess.DEVNULL)


def _database(bao: Bao, settings: dict, services: dict) -> list[str]:
    """Veritabanı motoru (F1.6): yönetim rolü hisar_vault (make db-module-roles kurar); parolası bir kez üretilip
    kasaya verilir ve kasa hemen döndürür (rotate-root) — parolayı yalnızca kasa bilir. SR: servis başına sabit rol
    (kalıcı `hisar_svc_<servis>`, üyelikleri db-roles.toml'dan); kasa parolayı `db_rotation_period`'da bir döndürür,
    kullanıcıyı silmez. Tablodan çıkan servisin sabit rolü silinir."""
    env = read_env()
    if not bao.run("read", f"{DB_MOUNT}/config/{DB_CONFIG}", check=False).strip():
        password = secrets.token_urlsafe(32)
        _psql(f"ALTER ROLE hisar_vault WITH PASSWORD '{password}';")
        bao.run("write", f"{DB_MOUNT}/config/{DB_CONFIG}", "plugin_name=postgresql-database-plugin",
                f"connection_url=postgresql://{{{{username}}}}:{{{{password}}}}@postgres:5432/{env['POSTGRES_DB']}"
                "?sslmode=disable", "username=hisar_vault", "password=-", "allowed_roles=*",
                "password_authentication=scram-sha-256", stdin=password)
        bao.run("write", "-f", f"{DB_MOUNT}/rotate-root/{DB_CONFIG}")
    processes = load_db_roles()
    wanted = [s for s, spec in services.items() if spec.get("env", {}).get("DATABASE_ROLE")]
    missing = [s for s in wanted if s not in processes]
    if missing:
        raise SystemExit(f"HATA: db-roles.toml'da yok: {', '.join(missing)} (python -m scripts.db_roles toml)")
    listed = bao.run("list", "-format=json", f"{DB_MOUNT}/roles", check=False)
    for role in (json.loads(listed) if listed.strip() else []):    # eski geçici kullanıcı şablonları (F1.6): sabit
        bao.run("delete", f"{DB_MOUNT}/roles/{role}")              # rol aynı adı alamaz; verilmiş kullanıcılar
    period = settings["db_rotation_period"]                         # kiraları dolunca düşer
    for service in wanted:                       # SR: kalıcı kullanıcı, parolasını kasa döndürür (yazınca hemen)
        bao.run("write", f"{DB_MOUNT}/static-roles/{service}", f"db_name={DB_CONFIG}",
                f"username={db_user(service)}", f"rotation_period={period}")
    listed = bao.run("list", "-format=json", f"{DB_MOUNT}/static-roles", check=False)
    for role in (json.loads(listed) if listed.strip() else []):
        if role not in wanted:
            bao.run("delete", f"{DB_MOUNT}/static-roles/{role}")
    return wanted



def read_env(path: Path = ENV_FILE) -> dict[str, str]:
    """`.env` değerleri (satır sonu yorumu atılır); yalnızca şablon doldurmak için."""
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"^([A-Z][A-Z0-9_]*)=(\S*)", line):
            values[m.group(1)] = m.group(2)
    return values


def render_env(templates: dict[str, str], env: dict[str, str]) -> dict[str, str]:
    """`${AD}` / `${AD:-varsayılan}` doldurur; tanımsız ad hata (eksik sır sessizce boş gitmesin), boş sonuç atlanır."""
    def value(field: str, m: re.Match) -> str:
        name, default = m.group(1), m.group(2)
        if env.get(name, "") != "":
            return env[name]
        if default is not None:
            return default
        raise SystemExit(f"HATA: {field} için .env'de {name} yok (make env-sync)")

    out = {}
    for field, template in templates.items():
        rendered = _TEMPLATE.sub(lambda m, f=field: value(f, m), template)
        if rendered:
            out[field] = rendered
    return out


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


def _read_local() -> dict:
    return json.loads(LOCAL_FILE.read_text()) if LOCAL_FILE.exists() else {}


def _write_local(data: dict) -> None:
    LOCAL_FILE.parent.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(LOCAL_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    os.chmod(LOCAL_FILE, 0o600)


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
    _engines(bao, settings)
    _policies_and_roles(bao, settings, services)
    db_roles = _database(bao, settings, services)
    _transit_keys(bao, services)
    written = _identities(bao, services, only_missing=True)
    _local_identities(bao)
    print(f">> Kasa hazır: {len(services)} servis politikası ve AppRole; KV `{settings['mount']}/`, transit "
          f"({len(transit_keys(services))} anahtar), veritabanı motoru ({len(db_roles)} sabit rol), "
          f"denetim kaydı. Yeni kimlik dosyası: {', '.join(written) or 'yok'}.")


def _engines(bao: Bao, settings: dict) -> None:
    mounts = bao.json("secrets", "list")
    for path, kind in ((f"{settings['mount']}/", "kv-v2"), ("transit/", "transit"), ("database/", "database")):
        if path not in mounts:
            bao.run("secrets", "enable", f"-path={path.rstrip('/')}", kind)
    if "approle/" not in bao.json("auth", "list"):
        bao.run("auth", "enable", "approle")


def _policies_and_roles(bao: Bao, settings: dict, services: dict) -> None:
    """Servis başına politika ve AppRole; artık servisin politikası ve rolü silinir (yerel roller kalır)."""
    for service, spec in services.items():
        bao.run("policy", "write", f"{POLICY_PREFIX}{service}", "-", stdin=render_policy(service, settings, spec))
        bao.run("write", f"auth/approle/role/{service}", *role_args(service, settings))
    stale_policies = [p for p in bao.json("policy", "list")
                      if p.startswith(POLICY_PREFIX) and p[len(POLICY_PREFIX):] not in services]
    for p in stale_policies:
        bao.run("policy", "delete", p)
    roles = bao.run("list", "-format=json", "auth/approle/role", check=False)
    for role in (json.loads(roles) if roles.strip() else []):
        if role not in services and role not in LOCAL_ROLES:
            bao.run("delete", f"auth/approle/role/{role}")


def _transit_keys(bao: Bao, services: dict) -> None:
    for key in transit_keys(services):                                  # F1.7: anahtar kasadan çıkmaz, türetilmiş
        if not bao.run("read", f"{TRANSIT_MOUNT}/keys/{key}", check=False).strip():   # (bağlam = kayıt kimliği)
            bao.run("write", f"{TRANSIT_MOUNT}/keys/{key}", "type=aes256-gcm96", "derived=true")
    types = sign_key_types()
    for key in sign_keys(services):                                     # YT1: imza anahtarı, açık anahtar okunur
        if not bao.run("read", f"{TRANSIT_MOUNT}/keys/{key}", check=False).strip():
            bao.run("write", f"{TRANSIT_MOUNT}/keys/{key}", f"type={types.get(key, 'rsa-2048')}")


def _local_identities(bao: Bao) -> None:
    data = _read_init()
    for old in ("backup", "writer"):                                    # eski yer: kurulum dosyası
        data.pop(old, None)
    _write_init(data)
    local = {"backup": _local_identity(bao, BACKUP),                    # make bao-snapshot kök olmadan
             "writer": _local_identity(bao, WRITER)}                    # make env-sync / bao-import kök olmadan
    if wants_live_tests(read_env()):                                    # make test-live; sunucuda kurulmaz
        local["live_tests"] = _local_identity(bao, LIVE_TESTS, ttl=LIVE_TESTS_TTL, max_ttl=LIVE_TESTS_TTL)
    _write_local(local)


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


BACKUP = "backup"
BACKUP_POLICY = """# Üretildi: bao_admin.py (yedek: yalnızca gömülü depolamanın anlık görüntüsü)
path "sys/storage/raft/snapshot" {
  capabilities = ["read"]
}
"""
# Sır yazıcı (SG F1.4): `make env-sync` / `make bao-import` kök olmadan servis sırlarını yazar; okuyamaz, politika
# ya da kimlik değiştiremez.
WRITER = "secrets-writer"
WRITER_POLICY = """# Üretildi: bao_admin.py (sır yazıcı: yalnızca servis sırlarını yazar, okumaz)
path "@MOUNT@/data/*" {
  capabilities = ["create", "update"]
}
path "@MOUNT@/data/shared" {
  capabilities = ["read", "create", "update"]
}
path "transit/keys/*" {
  capabilities = ["read"]
}
path "sys/internal/ui/mounts/@MOUNT@" {
  capabilities = ["read"]
}
"""
# Canlı testler (yalnızca yerel, HISAR_ENV=local): portal-api'nin veritabanı kullanıcısının güncel parolasını okur
# (RLS'e tabi, süper kullanıcı değil); başka hiçbir yol yok. Belirteç en çok 1 saat yaşar; revoke-self: iş bitince
# belirteç hemen iptal edilir (varsayılan politika yok).
# Sunucuda kurulmaz; LOCAL_ROLES'ta olması yalnızca bootstrap'ın var olan rolü silmeye kalkmaması içindir.
LIVE_TESTS = "live-tests"
LIVE_TESTS_TTL = "1h"
LIVE_TESTS_DB_ROLE = "portal-api"
LIVE_TESTS_POLICY = f"""# Üretildi: bao_admin.py (canlı testler, yalnızca yerel: portal-api'nin veritabanı kullanıcısı)
path "{DB_MOUNT}/static-creds/{LIVE_TESTS_DB_ROLE}" {{
  capabilities = ["read"]
}}
path "auth/token/revoke-self" {{
  capabilities = ["update"]
}}
"""
LOCAL_ROLES = {BREAK_GLASS: BREAK_GLASS_POLICY, BACKUP: BACKUP_POLICY, WRITER: WRITER_POLICY,  # yalnızca kapsayıcıdan
               LIVE_TESTS: LIVE_TESTS_POLICY}


def wants_live_tests(env: dict[str, str]) -> bool:
    """Canlı test kimliği yalnızca `.env`'de açıkça HISAR_ENV=local ise (varsayılana güvenilmez)."""
    return env.get("HISAR_ENV") == "local"


def _local_identity(bao: Bao, name: str, ttl: str = "15m", max_ttl: str = "1h") -> dict:
    mount = load_services()[0]["mount"]
    bao.run("policy", "write", name, "-", stdin=LOCAL_ROLES[name].replace("@MOUNT@", mount))
    bao.run("write", f"auth/approle/role/{name}", f"token_policies={name}", f"token_ttl={ttl}",
            f"token_max_ttl={max_ttl}", "secret_id_ttl=0", "secret_id_bound_cidrs=127.0.0.1/32",
            "token_bound_cidrs=127.0.0.1/32", "token_no_default_policy=true")
    role_id = bao.json("read", f"auth/approle/role/{name}/role-id")["data"]["role_id"]
    secret_id = bao.json("write", "-f", f"auth/approle/role/{name}/secret-id")["data"]["secret_id"]
    return {"role_id": role_id, "secret_id": secret_id}


def _break_glass(bao: Bao) -> dict:
    return _local_identity(bao, BREAK_GLASS)


def _login(identity: dict) -> Bao:
    login = json.loads(Bao().run("write", "-format=json", "auth/approle/login", f"role_id={identity['role_id']}",
                                 "secret_id=-", stdin=identity["secret_id"]))
    return Bao(login["auth"]["client_token"])


def _identities(bao: Bao, services: dict, *, only_missing: bool) -> list[str]:
    """Servis kimlik dosyaları (compose `secrets:` → /run/secrets/approle). Dizin 700 (host'ta yalnızca sahibi),
    dosya 644 (kapsayıcının kullanıcısı okuyabilsin; bağlama dizin iznini aşar)."""
    APPROLE_DIR.mkdir(parents=True, mode=0o700, exist_ok=True)
    os.chmod(APPROLE_DIR, 0o700)
    written = []
    for service in services:
        path = APPROLE_DIR / f"{service}.json"
        if only_missing and path.exists():
            continue
        role_id = bao.json("read", f"auth/approle/role/{service}/role-id")["data"]["role_id"]
        secret_id = bao.json("write", "-f", f"auth/approle/role/{service}/secret-id")["data"]["secret_id"]
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        with os.fdopen(fd, "w") as f:
            json.dump({"role_id": role_id, "secret_id": secret_id}, f)
        os.chmod(path, 0o644)
        written.append(service)
    return written


def _writer() -> Bao:
    """Kök varsa kök (ilk kurulum), yoksa sır yazıcı kimliği (kök iptal edildikten sonra env-sync)."""
    if INIT_FILE.exists() and (root := _read_init().get("root_token")):
        return Bao(root)
    writer = _read_local().get("writer")
    if not writer:
        raise SystemExit(f"HATA: sır yazıcı kimliği yok ({LOCAL_FILE.name}; make bao-bootstrap kurar)")
    return _login(writer)


SHARED = "shared"
LEGACY_ENV = ("RAG_SERVICE_TOKEN", "SANDBOX_SERVICE_TOKEN", "WATERMARK_TOKEN",   # F1.4 öncesi
              "DATABASE_URL", "HISAR_APP_PASSWORD",                              # hisar_app girişsiz (F1.6)
              "KC_ADMIN_CLIENT_SECRET",                                          # kod okumuyor (YT1)
              "API_SECRETS_KEY", "RUNS_KEY_SECRET", "VOICE_BATCH_KEY_SECRET")    # kasada transit (F1.7)


def load_shared(path: Path = SERVICES) -> tuple[list[str], list[str]]:
    data = tomllib.loads(path.read_text(encoding="utf-8")).get("shared", {})
    return data.get("names", []), data.get("optional", [])


def _read_shared(bao: Bao, mount: str) -> dict[str, str]:
    out = bao.run("kv", "get", "-format=json", f"-mount={mount}", SHARED, check=False)
    try:
        return dict(json.loads(out)["data"]["data"])
    except (ValueError, KeyError, TypeError):
        return {}


def seed_shared(current: dict[str, str], names: list[str], env: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """Eksik uygulama sırrı: `.env`'de gerçek değer varsa o (ilk geçiş, var olan şifreli veri okunur kalsın), yoksa
    rastgele. Var olan değere dokunulmaz — kazara yeniden üretim yok."""
    out, added = dict(current), []
    for name in names:
        if out.get(name):
            continue
        value = env.get(name, "")
        out[name] = value if value and "degistir" not in value else secrets.token_hex(32)
        added.append(name)
    return out, added


PREVIOUS = "_PREVIOUS"


def with_previous(templates: dict[str, str], values: dict[str, str], rendered: dict[str, str]) -> dict[str, str]:
    """Döndürme örtüşmesi (SG F2 P2): çağrılan servis belirteci kendi adıyla tutar (`RAG_TOKEN_PORTAL =
    "${RAG_TOKEN_PORTAL}"`); önceki değer varsa yanına `<AD>_PREVIOUS` yazılır, çağrılan ikisini de kabul eder.
    Çağıranın alanı başka adla tutar (`RAG_SERVICE_TOKEN`), ona yalnızca yeni değer gider."""
    out = dict(rendered)
    for field, template in templates.items():
        if template == f"${{{field}}}" and values.get(field + PREVIOUS):
            out[field + PREVIOUS] = values[field + PREVIOUS]
    return out


def _write_services(bao: Bao, settings: dict, services: dict, values: dict[str, str]) -> None:
    for service, spec in services.items():
        rendered = with_previous(spec.get("env", {}), values, render_env(spec.get("env", {}), values))
        bao.run("kv", "put", f"-mount={settings['mount']}", service, "-", stdin=json.dumps(rendered))
        print(f"   {service}: {len(rendered)} alan")


def import_secrets() -> None:
    bao = _writer()
    settings, services = load_services()
    names, optional = load_shared()
    env = read_env()
    current = _read_shared(bao, settings["mount"])
    for name in optional:                                   # ilk geçiş: .env'deki isteğe bağlı değer kasaya taşınır
        if not current.get(name) and env.get(name):
            current[name] = env[name]
    shared, added = seed_shared(current, names, env)
    if added or shared != _read_shared(bao, settings["mount"]):
        bao.run("kv", "put", f"-mount={settings['mount']}", SHARED, "-", stdin=json.dumps(shared))
    print(f"   uygulama sırları (`{settings['mount']}/{SHARED}`): {len(shared)}; yeni: {', '.join(added) or 'yok'}")
    _write_services(bao, settings, services, {**env, **shared})
    print(f">> {len(services)} servisin sırları kasada (`{settings['mount']}/<servis>`). Servisler: make up-app")


def rotate(name: str) -> None:
    names, _ = load_shared()
    if name not in names:
        raise SystemExit(f"HATA: {name} kasanın ürettiği bir uygulama sırrı değil (services.toml [shared] names). "
                         "Üçüncü taraf değeri .env'de değiştir, make bao-import, ilgili servisi yeniden başlat.")
    bao = _writer()
    settings, services = load_services()
    shared = _read_shared(bao, settings["mount"])
    overlap = "_TOKEN_" in name and bool(shared.get(name))
    if overlap:                 # servis belirteci: eski değer bir süre geçerli kalır (P2), şifreleme sırrında değil
        shared[name + PREVIOUS] = shared[name]
    shared[name] = secrets.token_hex(32)
    bao.run("kv", "put", f"-mount={settings['mount']}", SHARED, "-", stdin=json.dumps(shared))
    _write_services(bao, settings, services, {**read_env(), **shared})
    users = sorted(s for s, spec in services.items() if any(f"${{{name}" in v for v in spec.get("env", {}).values()))
    print(f">> {name} yenilendi (değer basılmadı). Etkilenen servisler: {', '.join(users)} — make up-app")
    if overlap:
        print(f">> Eski değer de geçerli (örtüşme). Servisler yenisiyle açılınca: make secret-retire name={name}")


def retire(name: str) -> None:
    """Örtüşmeyi bitirir (SG F2 P2): önceki değer kasadan ve servis kayıtlarından silinir."""
    bao = _writer()
    settings, services = load_services()
    shared = _read_shared(bao, settings["mount"])
    if shared.pop(name + PREVIOUS, None) is None:
        raise SystemExit(f"HATA: {name} için eski değer yok (örtüşme zaten bitmiş)")
    bao.run("kv", "put", f"-mount={settings['mount']}", SHARED, "-", stdin=json.dumps(shared))
    _write_services(bao, settings, services, {**read_env(), **shared})
    print(f">> {name}: eski değer silindi. Çağrılan servis yeniden başlayınca yalnızca yenisi geçer — make up-app")


def set_optional(name: str) -> None:
    _, optional = load_shared()
    if name not in optional:
        raise SystemExit(f"HATA: {name} isteğe bağlı uygulama sırrı değil (services.toml [shared] optional)")
    value = sys.stdin.read().strip()
    if not value:
        raise SystemExit("HATA: değer stdin'den gelmedi")
    bao = _writer()
    settings, services = load_services()
    shared = _read_shared(bao, settings["mount"])
    shared[name] = value
    bao.run("kv", "put", f"-mount={settings['mount']}", SHARED, "-", stdin=json.dumps(shared))
    _write_services(bao, settings, services, {**read_env(), **shared})
    print(f">> {name} kasada (değer basılmadı) — make up-app")


def jwks(*names: str) -> None:
    """İmza anahtarlarının açık anahtarları tek JWKS olarak (sır değil; Keycloak istemcisine ya da sandbox-service'e
    yazılır; birden çok anahtar birleşir, SG F2 K3). `cryptography` ister: Makefile backend ortamıyla çalıştırır."""
    from cryptography.hazmat.primitives.serialization import load_pem_public_key

    def b64(i: int) -> str:
        return base64.urlsafe_b64encode(i.to_bytes((i.bit_length() + 7) // 8, "big")).decode().rstrip("=")
    keys = []
    for key in names:
        data = json.loads(_writer().run("read", "-format=json", f"{TRANSIT_MOUNT}/keys/{key}"))["data"]
        for version, info in sorted(data["keys"].items(), key=lambda kv: int(kv[0])):
            n = load_pem_public_key(info["public_key"].encode()).public_numbers()
            keys.append({"kty": "RSA", "n": b64(n.n), "e": b64(n.e), "kid": f"{key}-v{version}", "use": "sig",
                         "alg": "RS256"})
    sys.stdout.write(json.dumps({"keys": keys}, separators=(",", ":")))


def env_prune() -> None:
    """Uygulama sırlarını .env'den siler; önce her birinin kasada olduğu doğrulanır (yoksa hiçbir şey silinmez)."""
    names, optional = load_shared()
    bao = _writer()
    settings, _ = load_services()
    shared = _read_shared(bao, settings["mount"])
    missing = [n for n in names if not shared.get(n)]
    if missing:
        raise SystemExit(f"HATA: kasada yok, silinmedi: {', '.join(missing)} (önce make bao-import)")
    drop = set(names) | {n for n in optional if shared.get(n)} | set(LEGACY_ENV)
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [line for line in lines if not (m := re.match(r"^([A-Z][A-Z0-9_]*)=", line)) or m.group(1) not in drop]
    removed = sorted({m.group(1) for line in lines if (m := re.match(r"^([A-Z][A-Z0-9_]*)=", line))} & drop)
    ENV_FILE.write_text("".join(kept), encoding="utf-8")
    os.chmod(ENV_FILE, 0o600)
    print(f">> .env'den silinenler: {', '.join(removed) or 'yok'} (değerler kasada `{settings['mount']}/{SHARED}`)")


def identities() -> None:
    bao = Bao(_root())
    _, services = load_services()
    written = _identities(bao, services, only_missing=False)
    print(f">> {len(written)} servis kimliği yenilendi (eski gizli değerler geçerli kalır; make up-app)")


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
    bao = _login(glass)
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
    backup = _read_local().get("backup")
    if not backup:
        raise SystemExit("HATA: yedek kimliği yok (make bao-bootstrap kurar)")
    bao = _login(backup)
    bao.run("operator", "raft", "snapshot", "save", "/tmp/hisar.snap")
    out = INFRA / "backups" / f"openbao-{time.strftime('%Y%m%d-%H%M%S')}.snap"
    out.parent.mkdir(exist_ok=True)
    compose = shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))
    with open(out, "wb") as f:
        subprocess.run([*compose, "exec", "-T", "openbao", "cat", "/tmp/hisar.snap"], stdout=f, check=True, cwd=INFRA)
    subprocess.run([*compose, "exec", "-T", "openbao", "rm", "-f", "/tmp/hisar.snap"], check=True, cwd=INFRA)
    os.chmod(out, 0o600)
    if out.stat().st_size < MIN_SNAPSHOT_BYTES:
        raise SystemExit(f"HATA: anlık görüntü boş ya da eksik: {out.name}")
    print(f">> Anlık görüntü: {out.relative_to(INFRA)} (şifreli; kilit anahtarı OLMADAN açılmaz — anahtarı ayrı sakla)")


SEAL_KEY_ID = "hisar-seal-1"              # bao.hcl current_key_id ile aynı
VERIFY = ["docker", "compose", "-f", str(HERE / "verify.compose.yml")]


def _passphrase(*, confirm: bool) -> str:
    import getpass
    value = os.environ.get("BAO_SEAL_PASSPHRASE") or getpass.getpass("Emanet parolası: ")
    if confirm and not os.environ.get("BAO_SEAL_PASSPHRASE") and getpass.getpass("Tekrar: ") != value:
        raise SystemExit("HATA: parolalar uyuşmadı")
    if len(value) < MIN_PASSPHRASE_CHARS:
        raise SystemExit("HATA: emanet parolası en az 16 karakter olmalı")
    return value


def _kdf(passphrase: str, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    return Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(passphrase.encode())


def seal_escrow(key: bytes, passphrase: str) -> dict:
    """Kilit anahtarının emaneti: scrypt + AES-GCM; bağlam anahtar kimliği. Parmak izi doğrulama içindir."""
    import base64
    import hashlib

    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt, nonce = os.urandom(16), os.urandom(12)
    sealed = AESGCM(_kdf(passphrase, salt)).encrypt(nonce, key, SEAL_KEY_ID.encode())
    enc = {k: base64.b64encode(v).decode() for k, v in (("salt", salt), ("nonce", nonce), ("ct", sealed))}
    return {"v": 1, "key_id": SEAL_KEY_ID, "kdf": "scrypt-n17-r8-p1", **enc,
            "fingerprint": hashlib.sha256(key).hexdigest()[:16]}


def open_escrow(escrow: dict, passphrase: str) -> bytes:
    import base64
    import hashlib

    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    try:
        key = AESGCM(_kdf(passphrase, base64.b64decode(escrow["salt"]))).decrypt(
            base64.b64decode(escrow["nonce"]), base64.b64decode(escrow["ct"]), escrow["key_id"].encode())
    except InvalidTag:
        raise SystemExit("HATA: emanet çözülemedi (parola yanlış ya da dosya bozuk)") from None
    if hashlib.sha256(key).hexdigest()[:16] != escrow["fingerprint"]:
        raise SystemExit("HATA: emanetin parmak izi tutmuyor")
    return key


def _live_seal_key() -> bytes:
    compose = shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))
    r = subprocess.run([*compose, "run", "--rm", "--no-deps", "-T", "--entrypoint", "cat", "openbao-seal-init",
                        "/openbao/seal/key"], capture_output=True, check=False, cwd=INFRA)
    if r.returncode != 0 or len(r.stdout) != SEAL_KEY_BYTES:
        raise SystemExit("HATA: kilit anahtarı okunamadı (baoseal volume'u; make up)")
    return r.stdout


def seal_export() -> None:
    escrow = seal_escrow(_live_seal_key(), _passphrase(confirm=True))
    out = INIT_FILE.parent / f"openbao-seal-{time.strftime('%Y%m%d')}.enc"
    out.parent.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(escrow, f, indent=2)
    print(f">> Emanet: {out.relative_to(INFRA)} (parmak izi {escrow['fingerprint']}). İki ayrı çevrimdışı yere taşı; "
          f"parolayı dosyayla aynı yerde tutma. Sonra make bao-restore-verify.")


def _verify(*args: str, stdin: bytes | None = None, check: bool = True) -> str:
    r = subprocess.run([*VERIFY, *args], input=stdin, capture_output=True, check=False, cwd=HERE)
    if check and r.returncode != 0:
        raise SystemExit(f"HATA: tatbikat ({' '.join(args[:2])}): {r.stderr.decode(errors='replace').strip()[:300]}")
    return r.stdout.decode(errors="replace")


def restore_verify() -> None:
    snaps = sorted((INFRA / "backups").glob("openbao-*.snap"))
    escrows = sorted(INIT_FILE.parent.glob("openbao-seal-*.enc"))
    if not snaps or not escrows:
        raise SystemExit("HATA: anlık görüntü (make bao-snapshot) ya da emanet (make bao-seal-export) yok")
    glass = _read_init().get("break_glass") or {}
    key = open_escrow(json.loads(escrows[-1].read_text()), _passphrase(confirm=False))
    try:
        _verify("--profile", "load", "run", "--rm", "-T", "seal-load", stdin=key)
        _verify("up", "-d", "openbao")

        def bao(*a: str, **kw) -> str:
            return _verify("exec", "-T", "openbao", "bao", *a, **kw)
        for _ in range(30):
            if '"initialized"' in bao("status", "-format=json", check=False):
                break
            time.sleep(1)
        temp = json.loads(bao("operator", "init", "-format=json", "-recovery-shares=1", "-recovery-threshold=1"))
        _verify("exec", "-T", "openbao", "sh", "-c", "cat > /tmp/restore.snap", stdin=snaps[-1].read_bytes())
        r = subprocess.run([*VERIFY, "exec", "-T", "-e", "BAO_TOKEN", "openbao", "bao", "operator", "raft", "snapshot",
                            "restore", "-force", "/tmp/restore.snap"], capture_output=True, check=False, cwd=HERE,
                           env={**os.environ, "BAO_TOKEN": temp["root_token"]})
        if r.returncode != 0:
            raise SystemExit(f"HATA: anlık görüntü geri yüklenemedi: {r.stderr.decode(errors='replace')[:300]}")
        time.sleep(3)
        status = json.loads(bao("status", "-format=json", check=False) or "{}")
        if status.get("sealed", True):
            raise SystemExit("HATA: geri yüklenen kasa emanetteki anahtarla açılmadı")
        ok = "kilit açık"
        if glass:
            login = bao("write", "-format=json", "auth/approle/login", f"role_id={glass['role_id']}", "secret_id=-",
                        stdin=glass["secret_id"].encode(), check=False)
            ok += ", acil durum kimliğiyle giriş " + ("başarılı" if '"client_token"' in login else "BAŞARISIZ")
        print(f">> Tatbikat: {snaps[-1].name} + {escrows[-1].name} → {ok}.")
    finally:
        _verify("down", "-v", "--remove-orphans", check=False)


def with_db_creds(*command: str) -> int:
    """Canlı testler (yalnızca yerel): `live-tests` kimliğiyle portal-api'nin veritabanı kullanıcısının güncel
    parolasını okur, komutu DATABASE_URL ortamıyla çalıştırır; değer hiçbir yere basılmaz. Bitince belirteç iptal
    edilir."""
    from urllib.parse import quote

    env = read_env()
    if not wants_live_tests(env):
        raise SystemExit("HATA: yalnızca yerel yığında (.env HISAR_ENV=local)")
    identity = _read_local().get("live_tests")
    if not identity:
        raise SystemExit(f"HATA: live-tests kimliği yok ({LOCAL_FILE.name}; make bao-root, make bao-bootstrap, "
                         "make bao-root-revoke)")
    bao = _login(identity)
    try:
        creds = bao.json("read", f"{DB_MOUNT}/static-creds/{LIVE_TESTS_DB_ROLE}")["data"]
        url = (f"postgresql+psycopg://{quote(creds['username'], safe='')}:{quote(creds['password'], safe='')}"
               f"@localhost:5432/{env['POSTGRES_DB']}")
        return subprocess.run(command, env={**os.environ, "DATABASE_URL": url}, check=False).returncode
    finally:
        bao.run("token", "revoke", "-self", check=False)


COMMANDS = {"init": init, "bootstrap": bootstrap, "root-revoke": root_revoke, "root-generate": root_generate,
            "import": import_secrets, "identities": identities, "snapshot": snapshot, "seal-export": seal_export,
            "restore-verify": restore_verify, "env-prune": env_prune}
NAMED = {"rotate": rotate, "retire": retire, "set": set_optional, "jwks": jwks}           # ad alan komutlar

if __name__ == "__main__":
    match sys.argv[1:]:
        case ["with-db-creds", "--", first, *rest]:
            sys.exit(with_db_creds(first, *rest))
        case ["jwks", first, *rest]:
            jwks(first, *rest)
        case [command, name] if command in NAMED:
            NAMED[command](name)
        case [command] if command in COMMANDS:
            COMMANDS[command]()
        case _:
            raise SystemExit(f"kullanım: bao_admin.py {{{'|'.join(COMMANDS)}}} | {{{'|'.join(NAMED)}}} <AD> | "
                             "with-db-creds -- KOMUT")
