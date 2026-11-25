#!/usr/bin/env python3
"""Yerel test operatörü (BK adım 21, ANAYASA §13 › Ekran, docs/18 › Yerel test operatörü) ve TOTP kodu (RFC 6238).

  make kc-operator-test                  hisar-ops realm'inde test operatörü: parola + TOTP tohumu yerelde üretilir,
                                         Keycloak'un kendi içe aktarmasıyla (partialImport, `otp` kimlik bilgisi)
                                         kurulur, .env'e yazılır; her koşu yeniden üretir. Değer basılmaz.
  python3 totp_code.py copy password     test operatörünün parolası panoya (pbcopy)
  python3 totp_code.py copy code         o anki 6 haneli TOTP kodu panoya; ekranda yalnızca kalan saniye

Yalnızca yerel: Keycloak konteynerinde HISAR_ENV=local ve KC_HOSTNAME'in ana makinesi localhost / 127.0.0.1 değilse
komut reddeder (compose iç adı `keycloak` yerel sayılmaz; sunucuda da aynı ad var). Yalnızca standart kütüphane.
"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import shlex
import shutil
import string
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse

STEP = 30                                   # sn; realm-hisar-ops.json otpPolicyPeriod
DIGITS = 6                                  # otpPolicyDigits
SEED_LENGTH = 20                            # Keycloak'un kendi ürettiği tohum uzunluğu
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1"})
REALM = "hisar-ops"
USERNAME = "operator-test@hisar.local"
ENV_KEYS = {"password": "KC_OPERATOR_TEST_PASSWORD", "code": "KC_OPERATOR_TEST_TOTP_SECRET"}
ENV_FILE = Path(__file__).resolve().parent / ".env"
REFUSED = 3

# Keycloak konteynerinde: yönetici kimliği konteynerin ortamından (makinede okunmaz); içe aktarma gövdesi kcadm'ye
# doğrudan stdin'den (`-f -`), konteynerde dosyaya yazılmaz (süreç öldürülse de geride parola / tohum kalmaz)
_IMPORT = """set -euo pipefail
K=/opt/keycloak/bin/kcadm.sh; C=(--config /tmp/kcadm-operator-test.config)
trap 'rm -f /tmp/kcadm-operator-test.config' EXIT
"$K" config credentials "${C[@]}" --server http://localhost:8080 --realm master \
  --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" </dev/null >/dev/null 2>&1
"$K" create partialImport "${C[@]}" -r hisar-ops -f - >/dev/null
"""


def totp(key: bytes, at: float, digits: int = DIGITS, step: int = STEP, digest: str = "sha1") -> str:
    """RFC 6238: HOTP(K, floor(t / adım)); dinamik kesme RFC 4226 § 5.3."""
    mac = hmac.new(key, struct.pack(">Q", int(at // step)), digest).digest()
    offset = mac[-1] & 0x0F
    value = struct.unpack(">I", mac[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10**digits).zfill(digits)


def remaining(at: float, step: int = STEP) -> int:
    """Kodun geçerli kalacağı saniye (pencere sınırına kadar)."""
    return step - int(at) % step


def refusal(hisar_env: str, kc_hostname: str) -> str | None:
    """İki koşuldan biri sağlanmazsa ret gerekçesi; ikisi de sağlanırsa None."""
    if hisar_env != "local":
        return f"HISAR_ENV={hisar_env or '?'} (yalnızca local)"
    host = urlparse(kc_hostname).hostname
    if host not in LOCAL_HOSTS:
        return f"Keycloak adresi {host or '?'} (yalnızca localhost / 127.0.0.1)"
    return None


def import_body(password: str, seed: str) -> dict:
    """partialImport gövdesi: kalıcı parola, `otp` kimlik bilgisi, platform-operator; var olan test hesabının yerine."""
    otp = {"subType": "totp", "digits": DIGITS, "counter": 0, "period": STEP, "algorithm": "HmacSHA1"}
    return {"ifResourceExists": "OVERWRITE", "users": [{
        "username": USERNAME, "email": USERNAME, "emailVerified": True, "enabled": True,
        "firstName": "Yerel", "lastName": "Test Operatörü", "requiredActions": [],
        "realmRoles": ["platform-operator"],
        "credentials": [
            {"type": "password", "value": password, "temporary": False},
            {"type": "otp", "userLabel": "yerel-test", "secretData": json.dumps({"value": seed}),
             "credentialData": json.dumps(otp)},
        ],
    }]}


def new_seed() -> str:
    """Keycloak tohumu: HMAC anahtarı tohumun UTF-8 baytlarıdır (doğrulayıcıya Base32'si gider)."""
    return "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(SEED_LENGTH))


def write_env(path: Path, values: dict[str, str]) -> None:
    """Anahtarların satırı değiştirilir ya da sona eklenir; dosya ekrana yazılmaz. Atomik: aynı dizinde 600 izinli
    geçici dosya, sonra `os.replace` (yarım yazılmış .env kalmaz)."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    kept = [line for line in lines if not any(line.startswith(f"{key}=") for key in values)]
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".env.", suffix=".tmp")     # mkstemp: izin 600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write("\n".join([*kept, *(f"{k}={v}" for k, v in values.items())]) + "\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def env_value(path: Path, key: str) -> str:
    """Yalnızca istenen anahtar; son tanım geçerli (Compose gibi)."""
    found = ""
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        if line.startswith(f"{key}="):
            found = line.split("=", 1)[1]
    return found


def _keycloak(compose: list[str], script: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run([*compose, "exec", "-T", "keycloak", "bash", "-c", script], input=stdin, text=True,
                          capture_output=True, check=False, timeout=120)


def _provision(_argv: list[str]) -> int:
    compose = shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))
    probe = _keycloak(compose, 'printf "%s\\n%s\\n" "${HISAR_ENV:-}" "${KC_HOSTNAME:-}"')
    if probe.returncode != 0:
        print(f"HATA: Keycloak konteynerine ulaşılamadı (make up): {probe.stderr.strip()[-300:]}", file=sys.stderr)
        return 1
    hisar_env, _, kc_hostname = probe.stdout.rstrip("\n").partition("\n")
    reason = refusal(hisar_env, kc_hostname)
    if reason:
        print(f"RET: test operatörü yalnızca yerel yığında açılır — {reason}", file=sys.stderr)
        return REFUSED
    password, seed = secrets.token_urlsafe(24), new_seed()
    done = _keycloak(compose, _IMPORT, json.dumps(import_body(password, seed)))
    if done.returncode != 0:
        print(f"HATA: içe aktarma başarısız (çıkış {done.returncode}); .env değişmedi", file=sys.stderr)
        return 1
    write_env(ENV_FILE, {ENV_KEYS["password"]: password, ENV_KEYS["code"]: seed})
    print(f">> {REALM}: {USERNAME} hazır (platform-operator, parola + TOTP); parola ve tohum .env'de, basılmadı")
    print(">> giriş: python3 totp_code.py copy password, ardından copy code (panoya)")
    return 0


def _copy(argv: list[str]) -> int:
    what = next(iter(argv[2:]), "")
    if what not in ENV_KEYS:
        print("kullanım: totp_code.py copy password|code", file=sys.stderr)
        return 2
    value = env_value(ENV_FILE, ENV_KEYS[what])
    if not value:
        print("HATA: test operatörü yok (make kc-operator-test)", file=sys.stderr)
        return 1
    if shutil.which("pbcopy") is None:
        print("HATA: pano aracı (pbcopy) yok; değer ekrana basılmaz", file=sys.stderr)
        return 1
    now = time.time()
    subprocess.run(["pbcopy"], input=totp(value.encode(), now) if what == "code" else value, text=True, check=True,
                   timeout=10)
    print(f">> panoya kopyalandı{f' (kod {remaining(now)} sn geçerli)' if what == 'code' else ''}")
    return 0


COMMANDS = {"provision": _provision, "copy": _copy}


def main(argv: list[str]) -> int:
    command = COMMANDS.get(argv[1] if len(argv) > 1 else "")
    if command is None:
        print(__doc__, file=sys.stderr)
        return 2
    return command(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
