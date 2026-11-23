"""Kasa okuyucu yan konteyner (DZ3 C8, ADR-091): kasaya kendisi erişmeyen servisin (voice-agent, watermark) sırları.

`secrets-<servis>` konteyneri backend imajıyla koşar (`python -m hisar_core.vault_files <dizin>`): servisin AppRole
kimliğiyle (`VaultConfig.from_env`) yalnızca o servisin KV sırrını okur, her alanı paylaşımlı tmpfs birimine `<ALAN>`
adlı dosya olarak yazar (diskte sır yok), sonra `ready` işaretini koyar ve **ayakta kalır**: Docker'ın yerel birim
sürücüsü tmpfs'i son kullanan konteyner çıkınca ayırır, yan konteyner birimi tutar. `REFRESH_S`'de bir yeniden okur;
değişen alan atomik yazılır (geçici dosya + yeniden adlandırma). Servis değeri `<ALAN>_FILE`'dan yalnızca açılışta
okur: döndürmeden sonra servis yeniden başlatılır (docs/18 › Değiştirme). Değerler loglanmaz.

Süreç değil, modül bilmeyen çekirdek aracıdır: `modules` / `apps` import etmez, ortamı yalnızca `vault.py` okur.
"""
from __future__ import annotations

import argparse
import logging
import os
import re
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol

from hisar_core.log import configure_logging
from hisar_core.vault import OpenBaoSecrets, VaultConfig, VaultError

REFRESH_S = 60.0                # döndürülen değerin dosyaya ulaşma süresi (en çok)
READY = "ready"                 # bütün alanlar yazıldı; yan konteynerin sağlık denetimi buna bakar
FILE_MODE = 0o400               # servis aynı kullanıcıyla (uid 10001) okur
FIELD = re.compile(r"[A-Z][A-Z0-9_]*")
log = logging.getLogger("hisar.vault")


class ServiceSecrets(Protocol):
    def service_secrets(self) -> dict[str, str]: ...


def _write(path: Path, value: str) -> None:
    temp = path.with_name(f".{path.name}.tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, FILE_MODE)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(value)
    temp.replace(path)


def write_files(values: Mapping[str, str], target: Path) -> list[str]:
    """Alanları `target/<ALAN>` dosyalarına yazar; kasada artık olmayan alanın dosyası silinir. Değişen alan adları
    döner (değer değil). Ad ortam değişkeni biçiminde değilse yazılmaz (dosya yolu kasadan gelmez)."""
    bad = sorted(name for name in values if not FIELD.fullmatch(name))
    if bad:
        raise VaultError(f"kasa alan adı dosya adı olamaz: {', '.join(bad)}")
    changed: list[str] = []
    for name, value in sorted(values.items()):
        path = target / name
        if not path.is_file() or path.read_text(encoding="utf-8") != value:
            _write(path, value)
            changed.append(name)
    for path in target.iterdir():
        if FIELD.fullmatch(path.name) and path.name not in values:
            path.unlink()
            changed.append(path.name)
    (target / READY).touch()
    return changed


def refresh(secrets: ServiceSecrets, target: Path) -> list[str]:
    return write_files(secrets.service_secrets(), target)


def serve(secrets: ServiceSecrets, target: Path, sleep: Callable[[float], None] = time.sleep) -> None:
    """İlk okuma başarısızsa süreç hatayla çıkar (konteyner yeniden başlar, servis sağlıklı yan konteyneri bekler);
    sonraki okumada kasaya ulaşılamazsa eldeki dosyalar kalır, hata loglanır ve bir sonraki turda yeniden denenir."""
    log.info("vault_files.ready", extra={"service_fields": refresh(secrets, target)})
    while True:
        sleep(REFRESH_S)
        try:
            changed = refresh(secrets, target)
        except VaultError:
            log.warning("vault_files.refresh_failed", exc_info=True)
            continue
        if changed:
            log.info("vault_files.changed", extra={"service_fields": changed})


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Servisin kasa sırlarını tmpfs birimine dosya olarak yazar.")
    parser.add_argument("target", type=Path, help="paylaşımlı tmpfs biriminin bağlandığı dizin")
    args = parser.parse_args(argv)
    config = VaultConfig.from_env()
    if config is None:
        raise SystemExit("HATA: kasa yapılandırması yok (BAO_ADDR, BAO_APPROLE_FILE, BAO_SERVICE)")
    configure_logging(f"vault-files-{config.service}")
    serve(OpenBaoSecrets(config), args.target)


if __name__ == "__main__":
    main()
