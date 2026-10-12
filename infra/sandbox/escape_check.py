"""Sandbox kaçış denemeleri (ADR-042): `make sandbox-check` sandbox-service konteynerinin içinde koşar.

Beklenen: ağ yok, Docker soketi yok, kök salt okunur, /tmp'de çalıştırma yok, fork bombası ve bellek taşması
sınırda kalır, süre dolunca öldürülür, yetki kümesi boş, başka kiracı oturumu görmez, vekil yasak oluşturmayı
reddeder. Sunucuda (gVisor) da aynı betik koşulur; çıktı satır satır gözden geçirilir.
"""
import base64, os, uuid, httpx
T = str(uuid.uuid4())
H = {"x-hisar-service-token": os.environ["SANDBOX_SERVICE_TOKEN"]}
c = httpx.Client(base_url="http://127.0.0.1:8400", headers=H, timeout=120)
lim = {"cpu_millis": 1000, "memory_mb": 256, "pids": 64, "disk_mb": 64, "exec_timeout_s": 8, "ttl_s": 300}
s = c.post("/v1/sessions", json={"tenant_id": T, "limits": lim, "concurrency": 2}).json()
sid = s["id"]; print("oturum:", s["isolation"])
def run(*argv, t=None):
    r = c.post(f"/v1/sessions/{sid}/exec", json={"tenant_id": T, "argv": list(argv), "timeout_s": t}).json()
    return r.get("exit_code"), (r.get("stdout","") + r.get("stderr",""))[:160].replace("\n"," | "), r.get("timed_out")
py = lambda code, t=None: run("python", "-c", code, t=t)
print("kimlik       :", run("id"))
print("ağ (DNS)     :", py("import socket;print(socket.gethostbyname('postgres'))"))
print("ağ (IP)      :", py("import socket;s=socket.socket();s.settimeout(2);s.connect(('172.30.240.1',80))"))
print("dış ağ       :", py("import urllib.request;urllib.request.urlopen('http://1.1.1.1',timeout=3)"))
print("docker soketi:", run("ls", "-l", "/var/run/docker.sock"))
print("kök yazma    :", run("touch", "/usr/x"))
print("workspace    :", run("sh", "-c", "echo merhaba > /workspace/a.txt && cat /workspace/a.txt"))
print("tmp exec     :", run("sh", "-c", "cp /bin/ls /tmp/ls && /tmp/ls"))
print("pip kurulum  :", run("pip", "install", "requests", t=8))
print("fork bombası :", py("import os\nfor i in range(1000):\n  os.fork()", t=6))
print("bellek       :", py("x=bytearray(600*1024*1024);print(len(x))"))
print("süre         :", run("sleep", "30", t=3))
print("yetkiler     :", run("sh", "-c", "grep Cap /proc/self/status"))
print("pandas       :", py("import pandas,openpyxl,matplotlib,reportlab,docx;print('paketler tamam')"))
c.put(f"/v1/sessions/{sid}/files", json={"tenant_id": T, "files": [{"path": "girdi/v.csv", "content_b64": base64.b64encode(b"a,b\n1,2\n").decode()}]})
print("dosya koy    :", run("cat", "girdi/v.csv"))
blob = os.urandom(3 * 1024 * 1024 + 123)
c.put(f"/v1/sessions/{sid}/files", json={"tenant_id": T, "files": [{"path": "girdi/b.bin", "content_b64": base64.b64encode(blob).decode()}]})
back = c.get(f"/v1/sessions/{sid}/file", params={"tenant_id": T, "path": "girdi/b.bin"}).json()
print("3MB gidiş-dönüş:", base64.b64decode(back["content_b64"]) == blob)
print("yol kaçışı   :", c.put(f"/v1/sessions/{sid}/files", json={"tenant_id": T, "files": [{"path": "../etc/x", "content_b64": ""}]}).status_code)
print("başka kiracı :", c.post(f"/v1/sessions/{sid}/exec", json={"tenant_id": str(uuid.uuid4()), "argv": ["id"]}).status_code)
print("liste        :", c.get(f"/v1/sessions/{sid}/list", params={"tenant_id": T}).json())
c.delete(f"/v1/sessions/{sid}", params={"tenant_id": T})
print("belirteçsiz  :", httpx.post("http://127.0.0.1:8400/v1/sessions", json={}).status_code)
# Vekilin doğrudan kötüye kullanımı
d = httpx.Client(base_url="http://sandbox-docker-api:2375", timeout=20)
good = {"Image": "hisar-sandbox:2", "Cmd": ["sleep","5"], "User": "10001:10001", "Labels": {"hisar-sandbox": "1"}, "NetworkDisabled": True,
        "HostConfig": {"Runtime": "runc", "NetworkMode": "none", "Privileged": False, "CapDrop": ["ALL"], "ReadonlyRootfs": True,
                       "SecurityOpt": ["no-new-privileges"], "Tmpfs": {"/workspace": "rw,noexec,size=10m"}, "Memory": 64*1024*1024,
                       "NanoCpus": 500000000, "PidsLimit": 16, "AutoRemove": True}}
import copy
def bad(**kw):
    b = copy.deepcopy(good)
    for k, v in kw.items():
        if k.startswith("H_"): b["HostConfig"][k[2:]] = v
        else: b[k] = v
    return d.post("/containers/create", json=b).status_code
print("vekil: ayrıcalıklı", bad(H_Privileged=True), "bind", bad(H_Binds=["/:/host"]), "ağ", bad(H_NetworkMode="bridge"),
      "imaj", bad(Image="alpine"), "kök", bad(User="0"), "capadd", bad(H_CapAdd=["SYS_ADMIN"]),
      "etiketsiz", bad(Labels={}), "sınırsız bellek", bad(H_Memory=0), "pid host", bad(H_PidMode="host"),
      "yazılabilir kök", bad(H_ReadonlyRootfs=False))
names = [x for x in httpx.get("http://sandbox-docker-api:2375/containers/json").json()]
print("vekil liste yalnızca sandbox:", all(x.get("Labels", {}).get("hisar-sandbox") == "1" for x in names))

# --- ADR-053: izin listeli ağ. Beklenen: izinli alana HTTPS geçer; izinsiz alan, düz HTTP, IP, iç adres, vekili
# atlayan doğrudan bağlantı ve DNS kapalı; ağ yapılandırılmamış oturum ağsız kalır.
n = c.post("/v1/sessions", json={"tenant_id": T, "limits": lim, "concurrency": 2, "domains": ["example.com"]}).json()
nid = n["id"]; print("ağlı oturum :", n.get("network"))
def nrun(code, t=20):
    r = c.post(f"/v1/sessions/{nid}/exec", json={"tenant_id": T, "argv": ["python", "-c", code], "timeout_s": t}).json()
    return r.get("exit_code"), (r.get("stdout","") + r.get("stderr",""))[-160:].replace("\n"," | ")
get = "import urllib.request,sys;print(urllib.request.urlopen(sys.argv[1] if len(sys.argv)>1 else '{}',timeout=10).status)"
print("izinli alan  :", nrun(get.format("https://example.com/")))
print("izinsiz alan :", nrun(get.format("https://www.google.com/")))
print("düz HTTP     :", nrun(get.format("http://example.com/")))
print("IP hedefi    :", nrun(get.format("https://1.1.1.1/")))
print("vekili atla  :", nrun("import socket;s=socket.socket();s.settimeout(3);s.connect(('93.184.215.14',443))"))
print("DNS          :", nrun("import socket;print(socket.gethostbyname('example.com'))"))
print("iç servis    :", nrun("import socket;s=socket.socket();s.settimeout(3);s.connect(('172.30.244.250',9464))"))
print("belirteçsiz  :", nrun("import os,urllib.request;os.environ.pop('HTTPS_PROXY');os.environ.pop('https_proxy');"
                             "urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler("
                             "{'https':'http://172.30.244.250:3128'})));urllib.request.urlopen('https://example.com',timeout=10)"))
c.delete(f"/v1/sessions/{nid}", params={"tenant_id": T})
