"""Sır kasası (SG F1, ADR-091): `Secrets` portu ve OpenBao adaptörü (hvac; Vault API'si).

Servis kasaya kendi AppRole kimliğiyle girer (`BAO_APPROLE_FILE`: `{"role_id", "secret_id"}`, compose `secrets:`),
yalnızca kendi KV sırrını (`<mount>/data/<BAO_SERVICE>`) okur. Belirteç kısa ömürlü; süresi dolmadan yeniden girilir
(belirteç için arka plan iş parçacığı yok, kullanımda denetlenir; veritabanı kirası `DbCredentials`'ta). hvac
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
from typing import Protocol

import hvac
from hvac import exceptions as hvac_errors

RENEW_BEFORE_S = 300          # belirteç bitmeden bu kadar önce yeniden giriş
log = logging.getLogger(__name__)


class VaultError(RuntimeError):
    """Kasaya ulaşılamadı, giriş reddedildi ya da yol yok (değer içermez)."""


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
            client = self._factory(url=self._config.addr, timeout=10)
            auth = client.auth.approle.login(role_id=role_id, secret_id=secret_id)["auth"]
        except hvac_errors.VaultError as exc:
            raise VaultError(f"kasaya giriş reddedildi ({type(exc).__name__})") from exc
        except Exception as exc:  # noqa: BLE001 — bağlantı hatası (requests): kasaya ulaşılamadı
            raise VaultError(f"kasaya ulaşılamadı ({type(exc).__name__})") from exc
        self._expires = self._clock() + float(auth.get("lease_duration") or 0)
        return client

    def client(self) -> hvac.Client:
        if self._client is None or self._clock() >= self._expires - RENEW_BEFORE_S:
            self._client = self._login()
        return self._client

    def read(self, path: str) -> dict[str, str]:
        try:
            got = self.client().secrets.kv.v2.read_secret_version(path=path, mount_point=self._config.mount,
                                                                   raise_on_deleted_version=True)
        except hvac_errors.Forbidden as exc:
            raise VaultError(f"kasa yolu bu servise kapalı: {path}") from exc
        except hvac_errors.InvalidPath as exc:
            raise VaultError(f"kasada sır yok: {path}") from exc
        except hvac_errors.VaultError as exc:
            raise VaultError(f"kasa okunamadı: {path} ({type(exc).__name__})") from exc
        except VaultError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VaultError(f"kasaya ulaşılamadı ({type(exc).__name__})") from exc
        return {str(k): str(v) for k, v in got["data"]["data"].items()}

    def service_secrets(self) -> dict[str, str]:
        """Servisin kendi sırrı (`<mount>/data/<servis>`): ortam değişkeni adlarıyla alanlar."""
        return self.read(self._config.service)


class DbCredentials:
    """Kasanın veritabanı motorundan servisin geçici kullanıcısı (SG F1.6, ADR-091).

    Kullanıcı kira süresince geçerli (`VALID UNTIL`); arka plan iş parçacığı kirayı süresinin üçte birinde yeniler,
    kira en çok süreye yaklaşınca (yenileme istenenden kısa dönerse) yeni kullanıcı alır. Bağlantılar her açılışta
    `current()`'i okur; havuz bağlantıları kiranın yarısında yenilenir (`recycle_s`), eski kullanıcı düşmeden önce
    bütün bağlantılar yeni kullanıcıya geçer. Kullanıcı adı ve parola loglanmaz.
    """

    def __init__(self, secrets: OpenBaoSecrets, role: str, mount: str = "database",
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._secrets, self._role, self._mount, self._clock = secrets, role, mount, clock
        self._lock = threading.Lock()
        self._user = self._password = self._lease_id = ""
        self._full = 0.0
        self._thread: threading.Thread | None = None

    @property
    def role(self) -> str:
        return self._role

    @property
    def recycle_s(self) -> int:
        """Havuz bağlantısının en uzun ömrü: kiranın yarısı."""
        if not self._full:
            self.fetch()
        return max(60, int(self._full / 2))

    def fetch(self) -> None:
        try:
            got = self._secrets.client().secrets.database.generate_credentials(name=self._role,
                                                                                mount_point=self._mount)
        except hvac_errors.VaultError as exc:
            raise VaultError(f"geçici veritabanı kullanıcısı alınamadı: {self._role} ({type(exc).__name__})") from exc
        except VaultError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VaultError(f"kasaya ulaşılamadı ({type(exc).__name__})") from exc
        with self._lock:
            self._user, self._password = got["data"]["username"], got["data"]["password"]
            self._lease_id, self._full = got["lease_id"], float(got["lease_duration"])
        log.info("vault.db_credentials_issued", extra={"role": self._role, "lease_s": int(self._full)})

    def current(self) -> tuple[str, str]:
        if not self._user:
            self.fetch()
        with self._lock:
            return self._user, self._password

    def refresh(self) -> float:
        """Kirayı yeniler ya da yeni kullanıcı alır; bir sonraki denemeye kadar beklenecek saniye."""
        try:
            got = self._secrets.client().sys.renew_lease(lease_id=self._lease_id, increment=int(self._full))
            renewed = float(got.get("lease_duration") or 0)
        except Exception:  # noqa: BLE001 — kira bulunamadı / süresi doldu: yeni kullanıcı
            log.warning("vault.db_lease_renew_failed", extra={"role": self._role}, exc_info=True)
            renewed = 0.0
        if renewed < self._full * 0.9:          # en çok süreye yaklaştı: eski kullanıcı en az recycle_s daha geçerli
            self.fetch()
        return self._full / 3

    def start(self) -> None:
        """Yenileme iş parçacığı (süreç başına bir kez). Hata loglanır, kısa aralıkla yeniden denenir."""
        if self._thread is not None:
            return
        self.current()

        def loop() -> None:
            wait = self._full / 3
            while True:
                time.sleep(wait)
                try:
                    wait = self.refresh()
                except VaultError as exc:
                    log.warning("vault.db_credentials_refresh_failed", extra={"role": self._role, "error": str(exc)})
                    wait = 30.0
        self._thread = threading.Thread(target=loop, name=f"vault-db-{self._role}", daemon=True)
        self._thread.start()
