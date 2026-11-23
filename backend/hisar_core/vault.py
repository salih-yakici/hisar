"""Sır kasası (SG F1, ADR-091): `Secrets` portu ve OpenBao adaptörü (hvac; Vault API'si).

Servis kasaya kendi AppRole kimliğiyle girer (`BAO_APPROLE_FILE`: `{"role_id", "secret_id"}`, compose `secrets:`),
yalnızca kendi KV sırrını (`<mount>/data/<BAO_SERVICE>`) okur. Belirteç kısa ömürlü; süresi dolmadan yeniden girilir
(belirteç için arka plan iş parçacığı yok, kullanımda denetlenir; veritabanı parolası `DbCredentials`'ta). hvac
eşzamanlıdır: açılışta, yenileme iş parçacığında ya da `asyncio.to_thread` ile. Değerler loglanmaz; hata iletisinde
yalnızca yol ve neden.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast

import hvac
from hvac import exceptions as hvac_errors

LOGIN_TIMEOUT_S = 10          # kasaya giriş isteği
RENEW_BEFORE_S = 300          # belirteç bitmeden bu kadar önce yeniden giriş
log = logging.getLogger("hisar.vault")


class VaultError(RuntimeError):
    """Kasaya ulaşılamadı, giriş reddedildi ya da yol yok (değer içermez)."""


# --- hvac'ın kullanılan uçları (kütüphane tiplenmemiş: yanıtlar JSON nesnesi) ----------------------------------
JsonObject = dict[str, Any]


class TransitApi(Protocol):
    def encrypt_data(self, *, name: str, plaintext: str, context: str, mount_point: str) -> JsonObject: ...
    def decrypt_data(self, *, name: str, ciphertext: str, context: str, mount_point: str) -> JsonObject: ...
    def rewrap_data(self, *, name: str, ciphertext: str, context: str, mount_point: str) -> JsonObject: ...
    def read_key(self, *, name: str, mount_point: str) -> JsonObject: ...
    def sign_data(self, *, name: str, hash_input: str, hash_algorithm: str, signature_algorithm: str,
                  mount_point: str, key_version: int) -> JsonObject: ...


class _KvV2Api(Protocol):
    def read_secret_version(self, *, path: str, mount_point: str, raise_on_deleted_version: bool) -> JsonObject: ...


class _KvApi(Protocol):
    @property
    def v2(self) -> _KvV2Api: ...


class _DatabaseApi(Protocol):
    def get_static_credentials(self, *, name: str, mount_point: str) -> JsonObject: ...


class SecretsEngines(Protocol):
    @property
    def kv(self) -> _KvApi: ...
    @property
    def transit(self) -> TransitApi: ...
    @property
    def database(self) -> _DatabaseApi: ...


class _AppRoleApi(Protocol):
    def login(self, *, role_id: str, secret_id: str) -> JsonObject: ...


class _AuthApi(Protocol):
    @property
    def approle(self) -> _AppRoleApi: ...


class _HvacClient(Protocol):
    @property
    def secrets(self) -> SecretsEngines: ...
    @property
    def auth(self) -> _AuthApi: ...


def engines(client: hvac.Client) -> SecretsEngines:
    """İstemcinin gizli motorları, kullanılan uçlarıyla tipli (hvac'ta tip bilgisi yok: dış kütüphane sınırı)."""
    return cast(_HvacClient, client).secrets


class Secrets(Protocol):
    def read(self, path: str) -> dict[str, str]:
        """KV sırrının alanları; yol servis politikasının dışındaysa `VaultError`."""
        ...


@dataclass(frozen=True)
class VaultConfig:
    addr: str
    approle_file: Path
    service: str
    mount: str = "hisar"

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> VaultConfig | None:
        """Üçü birlikte verilmişse kasa açık; hiçbiri yoksa kapalı (yerel test, CI); yarımı yapılandırma hatası."""
        env = dict(os.environ) if env is None else env
        values = {k: env.get(k, "").strip() for k in ("BAO_ADDR", "BAO_APPROLE_FILE", "BAO_SERVICE")}
        if not any(values.values()):
            return None
        missing = [k for k, v in values.items() if not v]
        if missing:
            raise VaultError(f"kasa yapılandırması eksik: {', '.join(missing)}")
        return cls(values["BAO_ADDR"], Path(values["BAO_APPROLE_FILE"]), values["BAO_SERVICE"],
                   env.get("BAO_MOUNT", "hisar").strip() or "hisar")


class OpenBaoSecrets:
    def __init__(self, config: VaultConfig, client_factory: Callable[..., hvac.Client] = hvac.Client,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._config, self._factory, self._clock = config, client_factory, clock
        self._client: hvac.Client | None = None
        self._expires = 0.0

    @property
    def service(self) -> str:
        return self._config.service

    def _login(self) -> hvac.Client:
        try:
            ident = json.loads(self._config.approle_file.read_text())
            role_id, secret_id = ident["role_id"], ident["secret_id"]
        except (OSError, ValueError, KeyError) as exc:
            raise VaultError(f"kasa kimlik dosyası okunamadı ({self._config.approle_file})") from exc
        try:
            client = self._factory(url=self._config.addr, timeout=LOGIN_TIMEOUT_S)
            auth = cast(_HvacClient, client).auth.approle.login(role_id=role_id, secret_id=secret_id)["auth"]
        except hvac_errors.VaultError as exc:
            raise VaultError(f"kasaya giriş reddedildi ({type(exc).__name__})") from exc
        except Exception as exc:
            raise VaultError(f"kasaya ulaşılamadı ({type(exc).__name__})") from exc
        self._expires = self._clock() + float(auth.get("lease_duration") or 0)
        return client

    def client(self) -> hvac.Client:
        if self._client is None or self._clock() >= self._expires - RENEW_BEFORE_S:
            self._client = self._login()
        return self._client

    def read(self, path: str) -> dict[str, str]:
        try:
            got = engines(self.client()).kv.v2.read_secret_version(path=path, mount_point=self._config.mount,
                                                                    raise_on_deleted_version=True)
        except hvac_errors.Forbidden as exc:
            raise VaultError(f"kasa yolu bu servise kapalı: {path}") from exc
        except hvac_errors.InvalidPath as exc:
            raise VaultError(f"kasada sır yok: {path}") from exc
        except hvac_errors.VaultError as exc:
            raise VaultError(f"kasa okunamadı: {path} ({type(exc).__name__})") from exc
        except VaultError:
            raise
        except Exception as exc:
            raise VaultError(f"kasaya ulaşılamadı ({type(exc).__name__})") from exc
        return {str(k): str(v) for k, v in got["data"]["data"].items()}

    def service_secrets(self) -> dict[str, str]:
        """Servisin kendi sırrı (`<mount>/data/<servis>`): ortam değişkeni adlarıyla alanlar."""
        return self.read(self._config.service)


class DbCredentials:
    """Servisin kalıcı veritabanı kullanıcısının güncel parolası (SR; kasanın sabit rolü `static-creds/<servis>`).

    Kasa parolayı belirli aralıkla döndürür (`ALTER ROLE … PASSWORD`), kullanıcıyı silmez: açık bağlantılar düşmez,
    yalnızca yeni bağlantı güncel parolayı ister. Parola bir sonraki döndürmeye kadar (kasanın bildirdiği `ttl`,
    gerçek saat) önbellekte; süre geçince `current()` yeniden okur, arka plan iş parçacığı döndürmeden hemen sonra
    okur. Yeni bağlantı reddedilirse (`reread()`) parola yeniden okunur, değiştiyse bir kez daha denenir. Kasaya
    ulaşılamazsa eldeki parola kullanılır (döndürmeyi kasa yaptığı için o da durmuştur). Değerler loglanmaz.
    """

    MIN_WAIT_S = 5.0          # döndürme anında okunan eski parola: kasayı sıkıştırmadan kısa aralıkla yeniden

    def __init__(self, secrets: OpenBaoSecrets, role: str, mount: str = "database",
                 clock: Callable[[], float] = time.time) -> None:
        self._secrets, self._role, self._mount, self._clock = secrets, role, mount, clock
        self._lock = threading.Lock()
        self._user = self._password = ""
        self._next = 0.0
        self._thread: threading.Thread | None = None

    @property
    def role(self) -> str:
        return self._role

    def fetch(self) -> bool:
        """Kasadan okur; parola değiştiyse True."""
        try:
            got = engines(self._secrets.client()).database.get_static_credentials(name=self._role,
                                                                                   mount_point=self._mount)
        except hvac_errors.VaultError as exc:
            raise VaultError(f"veritabanı parolası okunamadı: {self._role} ({type(exc).__name__})") from exc
        except VaultError:
            raise
        except Exception as exc:
            raise VaultError(f"kasaya ulaşılamadı ({type(exc).__name__})") from exc
        data = got["data"]
        user, password = str(data["username"]), str(data["password"])
        with self._lock:
            changed = bool(self._password) and password != self._password
            self._user, self._password = user, password
            self._next = self._clock() + max(float(data.get("ttl") or 0), self.MIN_WAIT_S)
        if changed:
            log.info("vault.db_password_rotated", extra={"role": self._role})
        return changed

    def current(self) -> tuple[str, str]:
        if not self._user or self._clock() >= self._next:
            try:
                self.fetch()
            except VaultError as exc:
                if not self._user:
                    raise
                log.warning("vault.db_password_read_failed", extra={"role": self._role, "error": str(exc)})
        with self._lock:
            return self._user, self._password

    def reread(self) -> bool:
        """Bağlantı reddedildi: parola yeniden okunur; değiştiyse True (bir kez daha denenir)."""
        try:
            return self.fetch()
        except VaultError as exc:
            log.warning("vault.db_password_read_failed", extra={"role": self._role, "error": str(exc)})
            return False

    def wait_s(self) -> float:
        """Arka plan okumasına kadar: döndürmeden hemen sonra."""
        return max(self._next - self._clock(), 0.0) + self.MIN_WAIT_S

    def start(self) -> None:
        """Okuma iş parçacığı (süreç başına bir kez). Hata loglanır, kısa aralıkla yeniden denenir."""
        if self._thread is not None:
            return
        self.current()

        def loop() -> None:
            while True:
                time.sleep(self.wait_s())
                try:
                    self.fetch()
                except VaultError as exc:
                    log.warning("vault.db_password_read_failed", extra={"role": self._role, "error": str(exc)})
                    time.sleep(30.0)
        self._thread = threading.Thread(target=loop, name=f"vault-db-{self._role}", daemon=True)
        self._thread.start()
