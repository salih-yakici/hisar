"""Yeniden başlatma tatbikatı (SG F2 P3, geçişin kabul ölçütü): `make drill-restart t=<kurum> a=<asistan>`.

1. Koşu sürerken runs-worker ve agent-service yeniden başlatılır; koşu checkpoint'ten tamamlanmalı. Not: kesilen model
   çağrısı ağ geçidinde sürer; tek akışlı model sunucusunda (yerel Ollama) kurtarılan koşunun çağrısı onun arkasında
   bekleyip `model_timeout` alabilir — kabul ölçütü sunucuda (vLLM, eşzamanlı) koşulur.
2. Kasa (openbao) yeniden başlatılır; uygulama servisleri sağlıklı kalmalı, veritabanına kasanın geçici
   kullanıcılarıyla bağlanmayı sürdürmeli (portal-api ve ops-api üzerinden sorgu).
Her madde `tamam` / `SAPMA` yazar; bir SAPMA varsa çıkış kodu 1. Değer (anahtar, parola) basılmaz.
"""
from __future__ import annotations

import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMPOSE = ["docker", "compose", "--env-file", ".env", "-f", "compose.yml"]
APP = ["portal-api", "ops-api", "agent-service", "runs-worker", "rag-service", "voice-service", "ingest-worker"]
results: list[bool] = []


def expect(label: str, *, ok: bool, detail: str = "") -> None:
    results.append(ok)
    print(f"{'tamam' if ok else 'SAPMA'}  {label:<44} {detail}"[:160], flush=True)


def sh(*args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([*COMPOSE, *args], input=stdin, capture_output=True, text=True)


def healthy(services: list[str], timeout_s: int = 240) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        out = sh("ps", *services, "--format", "{{.Service}} {{.Status}}").stdout.splitlines()
        if len(out) == len(services) and all("(healthy)" in line for line in out):
            return True
        time.sleep(3)
    return False


def tenant_id(slug: str) -> str:
    out = subprocess.run(["make", "-s", "tenant-list"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        parts = line.split()
        if parts and parts[0] == slug:
            return parts[-1]
    raise SystemExit(f"kurum bulunamadı: {slug}")


def run_drill(tid: str, assistant: str) -> None:
    proc = subprocess.Popen([*COMPOSE, "exec", "-T", "portal-api", "python", "-", tid, assistant],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    proc.stdin.write((HERE / "drill_run.py").read_text())
    proc.stdin.close()
    lines: list[str] = []
    running = threading.Event()

    def read() -> None:
        for line in proc.stdout:
            line = line.strip()
            if line.startswith(("koşu", "durum", "SONUÇ")):
                lines.append(line)
                print("   ", line, flush=True)
                if line in ("durum running", "durum queued"):
                    running.set()
    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    started = running.wait(timeout=180)
    expect("koşu başladı", ok=started, detail=lines[-1] if lines else "")
    if started:
        time.sleep(3)                                   # model çağrısı başlamış olsun
        restarted = sh("restart", "runs-worker", "agent-service").returncode == 0
        expect("koşu sürerken runs-worker + agent-service", ok=restarted and healthy(["runs-worker", "agent-service"]))
    proc.wait(timeout=1200)
    reader.join(timeout=5)
    final = next((x for x in reversed(lines) if x.startswith("SONUÇ")), "SONUÇ yok")
    expect("koşu checkpoint'ten tamamlandı", ok=final == "SONUÇ completed", detail=final)


def vault_drill() -> None:
    expect("kasa yeniden başladı", ok=sh("restart", "openbao").returncode == 0 and healthy(["openbao"], 120))
    expect("uygulama servisleri sağlıklı", ok=healthy(APP, 300))
    probe = ("import asyncio\nfrom sqlalchemy import text\nfrom hisar_core.db import make_engine\n"
             "async def m():\n    e = make_engine()\n    async with e.connect() as c:\n"
             "        print('db', (await c.execute(text('SELECT 1'))).scalar())\n    await e.dispose()\n"
             "asyncio.run(m())\n")
    out = sh("exec", "-T", "portal-api", "python", "-", stdin=probe).stdout
    expect("portal-api veritabanı (kasa kimliği)", ok="db 1" in out)
    listed = subprocess.run(["make", "-s", "tenant-list"], capture_output=True, text=True)
    expect("ops-api veritabanı (kasa kimliği)", ok=listed.returncode == 0 and "active" in listed.stdout)


if __name__ == "__main__":
    match sys.argv[1:]:
        case [tenant, assistant]:
            run_drill(tenant_id(tenant), assistant)
        case _:
            raise SystemExit("kullanım: make drill-restart t=<kurum kısa adı> a=<yayımlanmış asistan>")
    vault_drill()
    print(f"\n{sum(results)}/{len(results)} tamam")
    sys.exit(0 if all(results) else 1)
