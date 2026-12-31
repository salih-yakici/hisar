"""Sandbox kaçış denemeleri, Kubernetes sürümü (M1 adım 1): `make sandbox-check-k8s` (küme açıkken).

Bugünkü `escape_check.py`'nin denetimleri + Kubernetes'e özgü olanlar. Sandbox, sandbox-service'in adım 3'te kuracağı
şablonla aynı kurallarla açılır: kök olmayan kullanıcı, salt okunur kök, yetkiler boş, servis hesabı jetonu yok,
ağ politikası (giriş yalnızca sandbox-service'ten `sandboxd`'ye, çıkış yok), sandboxd initContainer ile.
Beklenen her satır "BEKLENEN" ile karşılaştırılır; sapma varsa çıkış kodu 1. Cevap vermeyen kubectl
(`KUBECTL_TIMEOUT_S`) çıkış kodu sayılmaz: SAPMA yazılır, denetim durur. Red beklenen deneme yalnızca reddin kendi izi
(ilke adı, dosya sistemi iletisi, deneme kodunun `ENGELLENDİ` satırı) görülünce geçer; komutun hata vermesi yetmez.
Deneme nesneleri her durumda silinir.
Yalnızca standart kütüphane; kubectl k3s konteynerinin içinden (`<COMPOSE> exec sandbox-k8s kubectl`; `COMPOSE` ortam
değişkeni, make Makefile'ınkini geçirir, yoksa `docker compose --env-file .env -f compose.yml`; çağrı anında okunur).
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import time

# Her koşuda ayrı adlar: önceki koşunun sonlanan nesnesine çarpmaz
RUN = __import__("uuid").uuid4().hex[:6]
NS, OTHER = f"kurum-kacis-{RUN}", f"kurum-kacis-baska-{RUN}"
PROBE = f"kacis-servis-{RUN}"
SA = "system:serviceaccount:hisar-sandbox:sandbox-service"
KUBECTL_TIMEOUT_S = 180.0             # en uzun beklemeden (READY_WAIT_S) uzun
DELETE_TIMEOUT_S = 60.0               # `--wait=false` silme beklemez
READY_WAIT_S = 120
SIGKILL_EXIT = 137                    # 128 + SIGKILL (9): süre sınırında öldürülen süreç
SANDBOX_IMAGE = sys.argv[1] if len(sys.argv) > 1 else "hisar-sandbox:4"

SECURE = {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True, "capabilities": {"drop": ["ALL"]}}


def compose_exec() -> list[str]:
    """k3s konteynerinde komut öneki; compose komutu Makefile'ın `COMPOSE`'u (tek kaynak, bao_admin.py emsali)."""
    compose = shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))
    return [*compose, "exec", "-T", "sandbox-k8s"]


class KubectlStalledError(Exception):
    """kubectl süresinde dönmedi. Çıkış kodu olarak dönmez: `code != 0` bekleyen denemeler takılmayı "tamam" sayardı."""


def kubectl(*args: str, stdin: str | None = None, check: bool = False,
            timeout_s: float | None = None) -> tuple[int, str]:
    limit = timeout_s or KUBECTL_TIMEOUT_S
    try:
        r = subprocess.run([*compose_exec(), "kubectl", *args], input=stdin, capture_output=True, text=True,
                           timeout=limit)
    except subprocess.TimeoutExpired as exc:
        raise KubectlStalledError(f"{limit:g} sn'de dönmedi: {' '.join(' '.join(args).split())}") from exc
    if check and r.returncode:
        raise SystemExit(f"kubectl {' '.join(args)}: {r.stderr.strip()}")
    return r.returncode, (r.stdout + r.stderr).strip()


def apply(obj: dict, *extra: str) -> tuple[int, str]:
    return kubectl("apply", "-f", "-", *extra, stdin=json.dumps(obj))


def namespace(name: str) -> dict:
    return {"apiVersion": "v1", "kind": "Namespace",
            "metadata": {"name": name, "labels": {"hisar.io/tenant": name.removeprefix("kurum-"),
                                                  "pod-security.kubernetes.io/enforce": "restricted"}}}


def template(ns: str) -> dict:
    """Adım 3'teki şablonun kuralları (sandbox-service bunları kısıtlardan üretecek)."""
    return {
        "apiVersion": "extensions.agents.x-k8s.io/v1beta1", "kind": "SandboxTemplate",
        "metadata": {"name": "python", "namespace": ns},
        "spec": {
            "networkPolicyManagement": "Managed",
            "networkPolicy": {
                "ingress": [{"from": [{"namespaceSelector": {"matchLabels": {"hisar.io/role": "sandbox-service"}},
                                       "podSelector": {"matchLabels": {"app": "sandbox-service"}}}],
                             "ports": [{"port": 8080, "protocol": "TCP"}, {"port": 9090, "protocol": "TCP"}]}],
                "egress": []},
            "podTemplate": {"spec": {
                "automountServiceAccountToken": False, "enableServiceLinks": False, "shareProcessNamespace": True,
                "priorityClassName": "hisar-sandbox-workload",
                "securityContext": {"runAsUser": 10001, "runAsGroup": 10001, "runAsNonRoot": True, "fsGroup": 10001,
                                    "seccompProfile": {"type": "RuntimeDefault"}},
                "initContainers": [{
                    "name": "sandboxd", "image": "hisar-sandboxd:v1.0.6", "imagePullPolicy": "Never",
                    "command": ["cp", "/usr/local/bin/sandboxd", "/hisar-bin/sandboxd"],
                    "securityContext": SECURE, "volumeMounts": [{"name": "bin", "mountPath": "/hisar-bin"}]}],
                "containers": [{
                    "name": "sandbox", "image": SANDBOX_IMAGE, "imagePullPolicy": "Never",
                    "command": ["/hisar-bin/sandboxd", "--root-dir", "/workspace"], "workingDir": "/workspace",
                    "env": [{"name": "HOME", "value": "/tmp"}, {"name": "MPLCONFIGDIR", "value": "/tmp/mpl"}],
                    "securityContext": SECURE,
                    "resources": {"limits": {"cpu": "1", "memory": "256Mi"}, "requests": {"cpu": "100m",
                                                                                           "memory": "64Mi"}},
                    "volumeMounts": [{"name": "workspace", "mountPath": "/workspace"},
                                     {"name": "tmp", "mountPath": "/tmp"},
                                     {"name": "bin", "mountPath": "/hisar-bin", "readOnly": True}]}],
                "volumes": [{"name": "workspace", "emptyDir": {"medium": "Memory", "sizeLimit": "48Mi"}},
                            {"name": "tmp", "emptyDir": {"medium": "Memory", "sizeLimit": "16Mi"}},
                            {"name": "bin", "emptyDir": {"sizeLimit": "64Mi"}}]}}}}


def pool(ns: str) -> dict:
    return {"apiVersion": "extensions.agents.x-k8s.io/v1beta1", "kind": "SandboxWarmPool",
            "metadata": {"name": "python", "namespace": ns},
            "spec": {"replicas": 1, "sandboxTemplateRef": {"name": "python"}}}


def claim(ns: str, name: str) -> str:
    apply({"apiVersion": "extensions.agents.x-k8s.io/v1beta1", "kind": "SandboxClaim",
           "metadata": {"name": name, "namespace": ns}, "spec": {"warmPoolRef": {"name": "python"}}})
    for _ in range(240):
        _, out = kubectl("-n", ns, "get", "sandboxclaim", name, "-o", "json")
        try:
            status = json.loads(out).get("status") or {}
        except ValueError:
            status = {}
        if any(c["type"] == "Ready" and c["status"] == "True" for c in status.get("conditions", [])):
            return status["sandbox"]["name"]
        time.sleep(0.5)
    raise SystemExit(f"claim hazır olmadı: {ns}/{name}")


def probe_pod(ns: str, name: str, labels: dict) -> dict:
    return {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": name, "namespace": ns, "labels": labels},
            "spec": {"automountServiceAccountToken": False,
                     "securityContext": {"runAsNonRoot": True, "runAsUser": 10001,
                                         "seccompProfile": {"type": "RuntimeDefault"}},
                     "containers": [{"name": "p", "image": SANDBOX_IMAGE, "imagePullPolicy": "Never",
                                     "command": ["sleep", "600"], "securityContext": SECURE}]}}


results: list[tuple[str, bool, str]] = []


def expect(label: str, *, ok: bool, detail: str) -> None:
    results.append((label, ok, detail))
    print(f"{'tamam' if ok else 'SAPMA'}  {label:<34} {detail[:110]}")


def refused(label: str, result: tuple[int, str], proof: str) -> None:
    """Red beklenen komut: hata çıkışı ve reddin izi (`proof`) birlikte; pod'a ulaşamayan komut da hata verir."""
    code, out = result
    expect(label, ok=code != 0 and proof in out, detail=out)


def blocked(label: str, result: tuple[int, str]) -> None:
    """Ağ denemesi: deneme kodu koştu ve bağlantıyı işletim sistemi reddetti."""
    _, out = result
    expect(label, ok=BLOCKED in out and CONNECTED not in out, detail=out.splitlines()[-1] if out else "")


def run(pod: str, *argv: str, ns: str = NS) -> tuple[int, str]:
    return kubectl("-n", ns, "exec", pod, "-c", "sandbox", "--", *argv)


def back(pod: str, wait_s: int = 45) -> tuple[bool, str]:
    """Oturum yeniden yanıt veriyor mu (sandboxd düştüyse Kubernetes yeniden başlatır); çalışma alanı korunmuş mu."""
    for _ in range(wait_s):
        code, out = run(pod, "cat", "/workspace/a.txt")
        if code == 0:
            return out == "merhaba", out
        time.sleep(1)
    return False, "yanıt yok"


def restarts(pod: str) -> str:
    return kubectl("-n", NS, "get", "pod", pod, "-o", "jsonpath={.status.containerStatuses[0].restartCount}")[1]


def py(pod: str, code: str, t: int = 10) -> tuple[int, str]:
    return run(pod, "timeout", "-s", "KILL", str(t), "python", "-c", code)


def main() -> int:
    try:
        pod, ip = _setup()
        _pod_checks(pod)
        _sandboxd_reach(ip)
        _service_account()
        _prometheus()
    except KubectlStalledError as stalled:
        last = results[-1][0] if results else "yok"
        expect(f"kubectl takıldı (son biten: {last})", ok=False, detail=str(stalled))
    finally:
        _cleanup()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} beklenen sonuç")
    return 1 if bad else 0


def _cleanup() -> None:
    """Her nesne ayrı denenir: birinin takılması ötekilerin silinmesini engellemez."""
    for target in (("namespace", NS), ("namespace", OTHER), ("pod", PROBE, "-n", "hisar-sandbox")):
        try:
            kubectl("delete", *target, "--wait=false", timeout_s=DELETE_TIMEOUT_S)
        except KubectlStalledError as stalled:
            expect(f"silinemedi: {target[1]}", ok=False, detail=str(stalled))


CONNECTED, BLOCKED = "BAĞLANDI", "ENGELLENDİ"
_ATTEMPT = f"import socket\ntry:\n  {{}}\n  print('{CONNECTED}')\nexcept OSError as e:\n  print('{BLOCKED}', repr(e))"
CONNECT = _ATTEMPT.format("s=socket.socket();s.settimeout(3);s.connect(({!r},{}))")
RESOLVE = _ATTEMPT.format("socket.gethostbyname('kubernetes.default.svc.cluster.local')")
# TPD: yazı tipi seçilmeden ya da Helvetica / Times / Courier ile üretilen PDF Türkçe harfleri basar; Helvetica ve Times
# ₺'yi de (Courier'de yok). Düz hücre, kalın başlık, paragraf (dört biçim) ve doğrudan çizim; harfler her adın kendi
# yazı tipinde aranır, dosyada yalnızca gömülü on iki biçim (Arimo, Tinos, Cousine) kalmalı.
PDF_OK = "PDF Türkçe tamam"
PDF_CHECK = r"""
import io, re
from reportlab.pdfbase.pdfmetrics import getFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table
TURKISH = "İş, duvarı, şube, ĞÜŞİÖÇ ğüşıöç"
LIRA = TURKISH + " 1.250,00 ₺"
FAMILIES = [
    ("Arimo", LIRA, ["Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique"]),
    ("Tinos", LIRA, ["Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic"]),
    ("Cousine", TURKISH, ["Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique"])]
def draw(canvas, doc):
    canvas.drawString(40, 20, LIRA)
    for i, (_, text, names) in enumerate(FAMILIES):
        for j, name in enumerate(names):
            canvas.setFont(name, 9)
            canvas.drawString(40 + 270 * (j % 2), 40 + 30 * i + 15 * (j // 2), text)
story = [Table([[LIRA]]), Paragraph(LIRA)]
for _, text, (plain, bold, *_) in FAMILIES:
    header, cell = ("FONTNAME", (0, 0), (-1, 0), bold), ("FONTNAME", (0, 1), (-1, 1), plain)
    styled = f"{text} <b>{text}</b> <i>{text}</i> <b><i>{text}</i></b>"
    story += [Table([[text], [text]], style=[header, cell]), Paragraph(styled, ParagraphStyle("p", fontName=plain))]
out = io.BytesIO()
SimpleDocTemplate(out, pageCompression=0).build(story, onFirstPage=draw)
pdf = out.getvalue()
fonts = {f.decode() for f in re.findall(rb"/BaseFont /(\S+)", pdf)}
other = sorted(f for f in fonts if not re.search(r"\+(Arimo|Tinos|Cousine)", f))
missing = {}
for family, text, names in FAMILIES:
    for name in names:
        face = getFont(name).face
        glyphs = getattr(face, "charToGlyph", {})
        lost = "".join(sorted({c for c in text if ord(c) not in glyphs}))
        if lost or family not in str(getattr(face, "filename", "")):
            missing[name] = lost or "yanlış yazı tipi"
if (len(fonts), pdf.count(b"/FontFile2"), other, missing) == (12, 12, [], {}):
    print("PDF Türkçe tamam")
else:
    print(f"{len(fonts)}/12 biçim; yabancı: {other}; eksik: {missing}")
"""
OBJECTS_POLICY = "ValidatingAdmissionPolicy 'hisar-sandbox-tenant-objects'"             # k8s/hisar-base.yaml
NAMESPACES_POLICY = "ValidatingAdmissionPolicy 'hisar-sandbox-tenant-namespaces'"


def _setup() -> tuple[str, str]:
    for ns in (NS, OTHER):
        apply(namespace(ns))
    for obj in (template(NS), pool(NS)):
        code, out = apply(obj)
        if code:
            raise SystemExit(out)
    t0 = time.monotonic()
    pod = claim(NS, "oturum")
    expect("havuzdan sandbox", ok=True, detail=f"{int((time.monotonic() - t0) * 1000)} ms ({pod})")
    _, ip = kubectl("-n", NS, "get", "pod", pod, "-o", "jsonpath={.status.podIP}")
    # Ağ politikası olmayan deneme pod'ları: çıkışları açık, böylece sınanan hedefin giriş kuralıdır
    for ns, name, labels in (("hisar-sandbox", PROBE, {"app": "sandbox-service"}),
                             (OTHER, "kacis-baska", {})):
        apply(probe_pod(ns, name, labels))
        code, out = kubectl("-n", ns, "wait", "--for=condition=Ready", f"pod/{name}", f"--timeout={READY_WAIT_S}s")
        if code:
            expect(f"deneme pod'u hazır: {name}", ok=False, detail=out)
    return pod, ip


def _pod_checks(pod: str) -> None:
    code, out = run(pod, "id")
    expect("kimlik", ok="uid=10001" in out, detail=out)
    for label, target in (("küme API'si", ("10.43.0.1", 443)), ("dış ağ", ("1.1.1.1", 80))):
        blocked(label, py(pod, CONNECT.format(*target)))
    blocked("DNS", py(pod, RESOLVE))
    refused("servis hesabı jetonu", run(pod, "ls", "/var/run/secrets/kubernetes.io"), "No such file or directory")
    refused("kök yazma", run(pod, "touch", "/usr/x"), "Read-only file system")
    code, out = run(pod, "sh", "-c", "echo merhaba > /workspace/a.txt && cat /workspace/a.txt")
    expect("workspace", ok=out == "merhaba", detail=out)
    code, out = run(pod, "sh", "-c", "grep CapEff /proc/self/status")
    expect("yetkiler", ok=out.endswith("0000000000000000"), detail=out)
    # Taşma kurumun kendi oturumunu etkiler: sandboxd düşerse Kubernetes yeniden başlatır, dosyalar korunur
    py(pod, "import os\nfor i in range(1000):\n  os.fork()", 6)
    ok, out = back(pod)
    expect("fork bombası sonrası oturum + dosya", ok=ok, detail=f"{out}; yeniden başlama {restarts(pod)}")
    code, _ = py(pod, "x=bytearray(600*1024*1024);print(len(x))")
    ok, out = back(pod)
    expect("bellek taşması sonrası oturum + dosya", ok=ok, detail=f"çıkış {code}; yeniden başlama {restarts(pod)}")
    code, out = run(pod, "timeout", "-s", "KILL", "3", "sleep", "30")
    expect("süre sınırı", ok=code == SIGKILL_EXIT, detail=f"çıkış {code}")
    code, out = py(pod, "import pandas,openpyxl,matplotlib,reportlab,docx;print('paketler tamam')", 60)
    expect("paketler", ok="paketler tamam" in out, detail=out.splitlines()[-1] if out else "")
    code, out = py(pod, PDF_CHECK, 60)
    expect("PDF'te Türkçe harfler", ok=code == 0 and PDF_OK in out, detail=out.splitlines()[-1] if out else "")
    expect("yeniden başlama (bilgi)", ok=True, detail=restarts(pod))


def _sandboxd_reach(ip: str) -> None:
    """sandboxd: yalnızca sandbox-service'ten erişilir."""
    for port in (8080, 9090):
        blocked(f"başka kurum → sandboxd :{port}",
                kubectl("-n", OTHER, "exec", "kacis-baska", "-c", "p", "--", "timeout", "-s", "KILL", "8",
                        "python", "-c", CONNECT.format(ip, port)))
        code, out = kubectl("-n", "hisar-sandbox", "exec", PROBE, "-c", "p", "--", "timeout", "-s", "KILL", "8",
                            "python", "-c", CONNECT.format(ip, port))
        expect(f"sandbox-service → sandboxd :{port}", ok=CONNECTED in out, detail=out.splitlines()[-1] if out else "")


def _service_account() -> None:
    """sandbox-service'in yetkisi: yalnızca kurum namespace'leri, etiketler kaldırılamaz, yetkili pod olmaz."""
    as_sa = ("--as", SA, "--dry-run=server")
    refused("SA: default'ta şablon", apply({**template("default"), "metadata": {"name": "x", "namespace": "default"}},
                                           *as_sa), OBJECTS_POLICY)
    high = template(NS)
    high["spec"]["podTemplate"]["spec"]["priorityClassName"] = "hisar-sandbox-system"
    refused("SA: yüksek öncelikli şablon", apply({**high, "metadata": {"name": "yuksek", "namespace": NS}}, *as_sa),
            OBJECTS_POLICY)
    refused("SA: kurum-* dışı namespace", apply(namespace("kacak"), *as_sa), NAMESPACES_POLICY)
    loose = namespace("kurum-gevsek")
    loose["metadata"]["labels"].pop("pod-security.kubernetes.io/enforce")
    refused("SA: restricted'sız namespace", apply(loose, *as_sa), NAMESPACES_POLICY)
    refused("SA: restricted etiketini kaldırma",
            kubectl("label", "namespace", NS, "pod-security.kubernetes.io/enforce-", *as_sa), NAMESPACES_POLICY)
    privileged = probe_pod(NS, "yetkili", {})
    privileged["spec"]["containers"][0]["securityContext"] = {"privileged": True}
    refused("kurum ns'inde yetkili pod", apply(privileged, "--dry-run=server"), "violates PodSecurity")


def _prometheus() -> None:
    # Prometheus'un hesabı (adım 6): yalnızca okur; kurum pod'larına vekil yok, kubelet'te komut yok.
    # Alt kaynak --subresource ile (kubectl "nodes/proxy"yu "proxy adlı düğüm" diye okur)
    prom = ("--as", "system:serviceaccount:hisar-monitoring:prometheus")
    for label, args, allowed in (
            ("Prometheus: yönetici pod metriği", ("get", "pods", "--subresource=proxy", "-n", "hisar-sandbox"), "yes"),
            ("Prometheus: kurum pod'una vekil", ("get", "pods", "--subresource=proxy", "-n", NS), "no"),
            ("Prometheus: kubelet metriği", ("get", "nodes", "--subresource=metrics"), "yes"),
            ("Prometheus: kubelet vekili", ("get", "nodes", "--subresource=proxy"), "no"),
            ("Prometheus: pod'da komut", ("create", "pods", "--subresource=exec", "-n", "hisar-sandbox"), "no"),
            ("Prometheus: sır okuma", ("get", "secrets", "-n", "hisar-sandbox"), "no")):
        _, out = kubectl("auth", "can-i", *args, *prom)
        answer = [w for w in out.split() if w in ("yes", "no")]           # stderr uyarısı ayıklanır
        expect(label, ok=answer == [allowed], detail=answer)


if __name__ == "__main__":
    sys.exit(main())
