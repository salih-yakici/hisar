"""Kuyruk boşaltma komutları (ADR-096; `update.sh` "Kuyruk boşaltma", `make jobs-drain` / `make jobs-resume`).

Yeni backend imajından tek seferlik konteynerde koşar (`compose run --rm ops-api`): çalışan ops-api eski koddur.

  python -m apps.ops_api.cli jobs drain [--timeout <sn>]
  python -m apps.ops_api.cli jobs resume-schedules        # adlar stdin'den, satır başına bir

`drain`: etkin zamanlamaları duraklatır ve adlarını stdout'a tek JSON satırı olarak hemen yazar (update.sh durum
dosyasına, `infra/.drain-state.json`); çalışan işçiler bekleyen ve süren işleri bitirir. Kuyruk boşalınca 0. Süre
dolarsa kalan işler (girdisiz, §2) listelenir, zamanlamalar sürdürülür, çıkış 1. İlerleme stderr'e.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime

from dbos import WorkflowStatus

from hisar_core import durable
from hisar_core.drain import DbosDrain

ID_PREFIX = 12          # raporda iş kimliğinin öneki (kimlik içerik taşımaz ama satır kısa kalsın)


def describe(job: WorkflowStatus) -> str:
    """Kalan işin rapor satırı: iş akışı, kuyruk, durum, kimlik öneki; gecikmeli işte başlama zamanı (operatör
    pencereyi buna göre seçer)."""
    line = f"  {job.name}  kuyruk={job.queue_name or '-'}  {job.status}  {job.workflow_id[:ID_PREFIX]}"
    if job.status == "DELAYED" and job.delay_until_epoch_ms:
        start = datetime.fromtimestamp(job.delay_until_epoch_ms / 1000, UTC)
        line += f"  başlama={start:%Y-%m-%d %H:%M} UTC"
    return line


async def drain(drainer: DbosDrain, timeout_s: float) -> int:
    paused = await drainer.pause_schedules()
    print(json.dumps({"paused_schedules": paused}), flush=True)
    print(f">> {len(paused)} zamanlama duraklatıldı; kuyruk boşalıyor (en çok {int(timeout_s)} sn)", file=sys.stderr)
    left = await drainer.wait(timeout_s)
    if not left:
        print(">> kuyruk boş", file=sys.stderr)
        return 0
    print(f"HATA: süre doldu, {len(left)} iş kaldı:", file=sys.stderr)
    for job in left:
        print(describe(job), file=sys.stderr)
    still = await drainer.resume_schedules(paused)
    print(f">> zamanlamalar sürdürüldü{f' (duraklı kalan: {still})' if still else ''}", file=sys.stderr)
    return 1


async def resume(drainer: DbosDrain, names: list[str]) -> int:
    still = await drainer.resume_schedules(names)
    if still:
        print(f"HATA: {len(still)} zamanlama hâlâ duraklı: {', '.join(still)}", file=sys.stderr)
        return 1
    print(f">> {len(names)} zamanlama sürdürüldü; hepsi etkin", file=sys.stderr)
    return 0


async def run_jobs_command(args: argparse.Namespace) -> int:
    client = durable.make_client()
    try:
        drainer = DbosDrain(client)
        if args.jobs_command == "drain":
            return await drain(drainer, args.timeout)
        return await resume(drainer, [n.strip() for n in sys.stdin if n.strip()])
    finally:
        client.destroy()

