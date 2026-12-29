"""Kod çalıştırma yük ve çökme denemesi (CAK adım 6): `make sandbox-load-check [n=30]`, sunucuda ana makinede.

Kendi deneme kurumunu (rastgele UUID, `kurum-<uuid>`) kullanır: `k8s_load_check.py`'yi agent-service'in içinde koşar,
sonra kümeden açık alan kalmadığına bakar, sandbox-service günlüğünden başarısız açılışların nedenlerini ve kota
redlerini sayar. Bitince, hata ve Ctrl-C dahil, yalnızca bu namespace'i siler. Süre: 30 işte yerelde 5 dakika.
Yalnızca standart kütüphane; compose komutu `COMPOSE` ortam değişkeninden (`k8s_escape_check.py` deseni).
"""
from __future__ import annotations

import json
import sys
import threading
import time
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from subprocess import TimeoutExpired, run

from k8s_escape_check import DELETE_TIMEOUT_S, KubectlStalledError, compose_exec, kubectl

SCRIPT = Path(__file__).with_name("k8s_load_check.py")
RUN_TIMEOUT_S = 3600
SAMPLE_S = 2.0
LEFT_WAIT_S = 120.0                  # son oturumların kapanması; sahipsiz alan 90 sn'de düşer
JOBS = 30


def log_events(text: str) -> list[dict]:
    """`kubectl logs` çıktısındaki JSON satırları (düz metin satırı atlanır)."""
    events = []
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def open_failures(events: list[dict]) -> Counter[str]:
    """sandbox-service günlüğündeki `sandbox.open_failed` nedenleri (canlı kurumlarınki dahil)."""
    return Counter(str(e.get("reason")) for e in events if e.get("event") == "sandbox.open_failed")


def full_answers(events: list[dict]) -> Counter[str]:
    """"Sınır dolu" yanıtları, sınıra göre: kurumun payı (`tenant`) | platformun tavanı (`platform`)."""
    return Counter(str(e.get("scope")) for e in events if e.get("event") == "sandbox.full")


def quota_refusals(events: list[dict], namespace: str) -> set[str]:
    """Denetleyici günlüğü: pod sayısı kotası dolu olduğu için geciken pod'lar (kapanan pod kotayı doldurur)."""
    return {str(e.get("name")) for e in events if e.get("namespace") == namespace
            and "exceeded quota" in str(e.get("error")) and "pods=" in str(e.get("error"))}


class Pods(threading.Thread):
    """Koşu boyunca kurumun pod'larını örnekler: en çok kaç pod vardı, silinen pod kaç saniyede gitti."""

    def __init__(self, namespace: str) -> None:
        super().__init__(daemon=True)
        self._namespace, self._done = namespace, threading.Event()
        self._leaving: dict[str, datetime] = {}
        self.peak, self.gone_s, self.failed = 0, [], 0

    def run(self) -> None:
        while not self._done.wait(SAMPLE_S):
            try:
                code, out = kubectl("-n", self._namespace, "get", "pods", "-o", "json", "--request-timeout=20s",
                                    timeout_s=40)
                pods = json.loads(out)["items"] if not code else None
            except (KubectlStalledError, ValueError, KeyError):
                pods = None
            if pods is None:
                self.failed += 1
            else:
                self.sample(pods, datetime.now(UTC))

    def sample(self, pods: list[dict], now: datetime) -> None:
        self.peak = max(self.peak, len(pods))
        for name in self._leaving.keys() - {p["metadata"]["name"] for p in pods}:
            self.gone_s.append((now - self._leaving.pop(name)).total_seconds())
        for meta in (p["metadata"] for p in pods):
            if deadline := meta.get("deletionTimestamp"):       # silme isteği = son an - tanınan süre
                grace = timedelta(seconds=meta.get("deletionGracePeriodSeconds") or 0)
                self._leaving.setdefault(meta["name"], datetime.fromisoformat(deadline) - grace)

    def finish(self) -> None:
        self._done.set()
        self.join(60)
        gone = sorted(self.gone_s)
        print(f"ölçüm  {'aynı anda en çok pod (hazır ve kapanan dahil)':<44} {self.peak}")
        print(f"ölçüm  {'silinen pod gidene kadar':<44} " + (
            f"{len(gone)} pod; orta {gone[len(gone) // 2]:.0f}, en çok {gone[-1]:.0f} sn (±{SAMPLE_S:.0f})"
            if gone else "örnek yok") + (f"; okunamayan örnek {self.failed}" if self.failed else ""))


def areas_left(namespace: str) -> int | None:
    """Açık claim sayısı; okunamazsa None (0 sayılmaz)."""
    code, out = kubectl("-n", namespace, "get", "sandboxclaims", "-o", "name", "--request-timeout=20s", timeout_s=40)
    if code:
        return None
    return sum(line.startswith("sandboxclaim") for line in out.splitlines())


def check_left(namespace: str) -> bool:
    started = time.monotonic()
    while (left := areas_left(namespace)) != 0 and time.monotonic() - started < LEFT_WAIT_S:
        time.sleep(3)
    print(f"{'tamam' if left == 0 else 'SAPMA'}  {'sonda açık alan 0':<44} "
          f"{'okunamadı' if left is None else left} ({time.monotonic() - started:.0f} sn sonra)")
    return left == 0


def report(namespace: str, since: datetime) -> None:
    stamp = f"--since-time={since.isoformat(timespec='seconds').replace('+00:00', 'Z')}"
    code, out = kubectl("-n", "hisar-sandbox", "logs", "-l", "app=sandbox-service", "--tail=-1", stamp)
    print(f"ölçüm  {'sandbox.open_failed (bozuk açılış dahil)':<44} "
          f"{'günlük okunamadı' if code else dict(open_failures(log_events(out)))}")
    print(f"ölçüm  {'sandbox.full (canlı kurumlar dahil)':<44} "
          f"{'günlük okunamadı' if code else dict(full_answers(log_events(out)))}")
    code, out = kubectl("-n", "agent-sandbox-system", "logs", "deploy/agent-sandbox-controller", "--tail=-1", stamp)
    print(f"ölçüm  {'pod kotası dolu olduğu için geciken pod':<44} "
          f"{'günlük okunamadı' if code else len(quota_refusals(log_events(out), namespace))}")


def main(argv: list[str]) -> int:
    jobs, tenant, since = int(argv[1]) if len(argv) > 1 else JOBS, uuid.uuid4(), datetime.now(UTC)
    namespace = f"kurum-{tenant.hex}"
    print(f"Deneme kurumu {namespace}, {jobs} iş")
    pods = Pods(namespace)
    try:
        pods.start()
        with SCRIPT.open() as script:
            code = run([*compose_exec()[:-1], "agent-service", "python", "-", str(tenant), str(jobs)], stdin=script,
                       timeout=RUN_TIMEOUT_S).returncode
        left = check_left(namespace)
        pods.finish()
        report(namespace, since)
    except (KubectlStalledError, TimeoutExpired) as exc:
        print(f"SAPMA  süresinde bitmedi: {exc}")
        return 1
    finally:
        kubectl("delete", "namespace", namespace, "--wait=false", "--ignore-not-found", "--request-timeout=50s",
                timeout_s=DELETE_TIMEOUT_S)
    ok = code == 0 and left
    print("SONUÇ: " + ("tamam" if ok else "SAPMA var"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
