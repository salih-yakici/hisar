"""GPU ön kontrolünün disk denetimleri (infra/gpu/preflight.sh, GD adım 3): kök dizinin sahibi root olmalı; model
klasörü kök dosya sisteminin kendisi (ya da ona giden bağ) olmamalı. Betik geçici bir `infra/gpu/` kopyasından koşar
(gerçek `.env.gpu` okunmaz); donanım ve ağ araçları PATH başındaki sahtelerle susturulur, ağ yok. Ölçüt satırın
varlığı / yokluğu; betiğin çıkış kodu sahte ortamda zaten 1'dir."""
import os
import re
import shutil
import subprocess

import pytest

from hisar_core.config import INFRA_DIR

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="bash yok")

# Donanım / ağ araçları hiçbir şey görmez; `stat -c %u /` kök dizinin sahibini ROOT_UID'den verir (varsayılan 0).
FAKES = {name: "#!/bin/sh\nexit 1\n" for name in
         ("nvidia-smi", "docker", "curl", "lsblk", "ss", "systemctl", "timedatectl")}
FAKES["stat"] = '#!/bin/sh\n[ "$*" = "-c %u /" ] && { echo "${ROOT_UID:-0}"; exit 0; }\nexit 1\n'
ANSI = re.compile(r"\x1b\[[0-9;]*m")


@pytest.fixture
def run(tmp_path):
    gpu = tmp_path / "infra" / "gpu"
    gpu.mkdir(parents=True)
    shutil.copy(INFRA_DIR / "gpu" / "preflight.sh", gpu / "preflight.sh")
    fakes = tmp_path / "bin"
    fakes.mkdir()
    for name, body in FAKES.items():
        (fakes / name).write_text(body, encoding="utf-8")
        (fakes / name).chmod(0o755)

    def _run(models_dir, root_uid: str | None = None) -> set[tuple[str, str]]:
        env = {"PATH": f"{fakes}{os.pathsep}{os.environ['PATH']}", "MODELS_DIR": str(models_dir),
               "HOME": str(tmp_path), "LC_ALL": "C.UTF-8"}
        if root_uid is not None:
            env["ROOT_UID"] = root_uid
        out = subprocess.run(["bash", str(gpu / "preflight.sh")], env=env, capture_output=True, text=True,
                             timeout=60, check=False).stdout
        lines = (ANSI.sub("", line).split(None, 1) for line in out.splitlines())
        return {(parts[0], parts[1]) for parts in lines if len(parts) == 2 and parts[0] in {"OK", "HATA", "UYARI"}}

    return _run


def _root_fs_error(lines, models_dir) -> bool:
    return ("HATA", f"{models_dir} kök dosya sisteminin kendisi: konteynerler bütün diski görür (docs/15 › Adım 1)") \
        in lines


def test_models_dir_on_root_itself_is_an_error(run):
    assert _root_fs_error(run("/"), "/")


def test_models_dir_linked_to_root_is_an_error(run, tmp_path):
    link = tmp_path / "link"
    link.symlink_to("/")
    assert _root_fs_error(run(link), link)


def test_separate_models_dir_passes(run, tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    lines = run(models)
    assert not _root_fs_error(lines, models)
    assert ("OK", f"{models} kök dosya sisteminden ayrı") in lines


ROOT_OWNER_ERROR = ("HATA", "/ sahibi root değil: root olmayan kullanıcı üst dizinleri değiştirebilir "
                            "(sudo chown root:root /; docs/15 › Adım 1)")


def test_root_owned_by_user_is_an_error(run, tmp_path):
    assert ROOT_OWNER_ERROR in run(tmp_path, root_uid="1000")


def test_root_owned_by_root_passes(run, tmp_path):
    lines = run(tmp_path, root_uid="0")
    assert ROOT_OWNER_ERROR not in lines
    assert ("OK", "/ sahibi root") in lines
