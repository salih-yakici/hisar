"""Sahte sandbox'ların çalışma alanı arşivi: gerçeğin (`WorkspaceArchives`, GNU tar) kuralları bellekteki dosyalarla.
Gerçek `tar` komutları `tests/modules/sandbox/test_workspace_archive.py`'de konteynerde sınanır."""
from __future__ import annotations

import io
import tarfile

PLATFORM = ("input", "skills", ".hisar")


def pack_files(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for path, data in files.items():
            if path.split("/")[0] not in PLATFORM:
                info = tarfile.TarInfo(path)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


def unpack_into(files: dict[str, bytes], data: bytes, room: int | None = None) -> bool:
    """Var olanın üstüne yazmaz; bozuk ya da `room` baytına sığmayan arşivde False."""
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            for member in tar.getmembers():
                source = tar.extractfile(member)
                if source is None or member.name.split("/")[0] in PLATFORM:
                    continue
                files.setdefault(member.name, source.read())
    except (tarfile.TarError, OSError, EOFError):
        return False
    return room is None or sum(map(len, files.values())) <= room
