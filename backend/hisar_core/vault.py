"""Sır kasası (SG F1, ADR-091): `Secrets` portu ve OpenBao adaptörü (hvac; Vault API'si).

Servis kasaya kendi AppRole kimliğiyle girer (`BAO_APPROLE_FILE`: `{"role_id", "secret_id"}`, compose `secrets:`),
yalnızca kendi KV sırrını (`<mount>/data/<BAO_SERVICE>`) okur. Belirteç kısa ömürlü; süresi dolmadan yeniden girilir
(arka plan iş parçacığı yok, kullanımda denetlenir). hvac eşzamanlıdır: açılışta ya da `asyncio.to_thread` ile.
Değerler loglanmaz; hata iletisinde yalnızca yol ve neden.
"""
from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import hvac
from hvac import exceptions as hvac_errors

RENEW_BEFORE_S = 300          # belirteç bitmeden bu kadar önce yeniden giriş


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
