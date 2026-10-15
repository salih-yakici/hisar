"""Konteyner yapılandırması (compose.yml) güvenlik denetimleri."""
import pytest
import yaml

from hisar_core.config import INFRA_DIR

COMPOSE = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))
SERVICES = COMPOSE["services"]
API_SERVICES = ["portal-api", "agent-service", "rag-service"]


@pytest.mark.parametrize("name", API_SERVICES)
def test_api_docs_closed_in_containers(name):
    """2. tur Y13: /docs, /redoc, /openapi.json konteynerde yok (uygulama 404; proxy ayrıca 403)."""
    assert SERVICES[name]["environment"]["EXPOSE_API_DOCS"] == "false"


HARDENED = ["traefik", "portal", "portal-api", "agent-service", "rag-service", "ingest-worker"]


@pytest.mark.parametrize("name", HARDENED)
def test_app_containers_are_hardened(name):
    """3. tur Ö9: yetki yok, yükseltme yok, salt okunur kök; yazılabilir yalnızca bellekteki /tmp."""
    svc = SERVICES[name]
    assert svc["cap_drop"] == ["ALL"] and "cap_add" not in svc
    assert "no-new-privileges:true" in svc["security_opt"]
    assert svc["read_only"] is True and any(t.startswith("/tmp:") for t in svc["tmpfs"])
    assert "privileged" not in svc and "/var/run/docker.sock" not in str(svc.get("volumes", ""))


def test_grafana_cookie_secure_is_configurable():
    env = SERVICES["grafana"]["environment"]
    assert env["GF_SECURITY_COOKIE_SECURE"].startswith("${GRAFANA_COOKIE_SECURE")


# --- 3. tur Y5: Alloy kök değil, Docker API yalnızca salt okuma vekilinden ---
GPU = yaml.safe_load((INFRA_DIR / "compose.gpu.yml").read_text(encoding="utf-8"))["services"]
PROXY_DIR = INFRA_DIR / "observability/docker-api"


@pytest.mark.parametrize(("file", "services"), [("compose.yml", SERVICES), ("compose.gpu.yml", GPU)])
def test_only_proxy_touches_docker_socket(file, services):
    for name, svc in services.items():
        mounts = " ".join(str(v) for v in svc.get("volumes", []))
        assert "/var/lib/docker" not in mounts and "containerd.sock" not in mounts, f"{file}:{name}"
        if "docker.sock" in mounts:
            assert name in ("docker-api", "sandbox-docker-api"), f"{file}:{name} soketi doğrudan bağlıyor"
    proxy = services["docker-api"]
    assert proxy["networks"] == ["dockerapi"] and "ports" not in proxy
    assert proxy.get("user") in (None, "") and proxy["cap_drop"] == ["ALL"]      # imajın yetkisiz kullanıcısı


def test_sandbox_reaches_docker_only_through_filtering_proxy():
    """ADR-042: sandbox-service soketi görmez; vekil yalnızca sandbox-service ile aynı iç ağda, dışarı portu yok;
    agent-service ve runs-worker yalnızca sandbox-service'e (sandbox ağı) erişir."""
    services, networks = COMPOSE["services"], COMPOSE["networks"]
    proxy, svc = services["sandbox-docker-api"], services["sandbox-service"]
    assert proxy["networks"] == ["sandboxdocker"] and "ports" not in proxy and proxy["cap_drop"] == ["ALL"]
    assert "docker.sock" not in " ".join(map(str, svc.get("volumes", []))) and "ports" not in svc
    assert networks["sandbox"] == {"internal": True} and networks["sandboxdocker"] == {"internal": True}
    members = {n: {k for k, s in services.items() if net in (s.get("networks") or [])}
               for n, net in (("sandbox", "sandbox"), ("docker", "sandboxdocker"))}
    assert members == {"sandbox": {"agent-service", "runs-worker", "sandbox-service"},   # runs-worker: ADR-048
                       "docker": {"sandbox-docker-api", "sandbox-service"}}


def test_sandbox_proxy_never_exposes_build_images_or_archive():
    conf = (INFRA_DIR / "sandbox/docker-api/nginx.conf").read_text(encoding="utf-8")
    locations = [line for line in conf.splitlines() if line.strip().startswith("location")]
    for forbidden in ("archive", "images", "build", "volumes", "networks", "secrets", "swarm", "plugins", "attach"):
        assert all(forbidden not in line for line in locations), forbidden
    public = conf.split("listen 127.0.0.1:2376")[0]            # dışa açık sunucu (2375); ham sunucu ayrı denetlenir
    for block in public.split("location ")[1:]:
        body = block.split("\n    }", 1)[0]                     # konum bloğu (iç limit_except dahil)
        # her kimliğe dayalı işlem etiket denetiminden geçer; oluşturma ve liste njs süzgecinde
        assert ("auth_request /_authorize" in body or "js_content" in body or "return 403" in body
                or "internal;" in body or "_ping" in block.split("{", 1)[0]), block[:80]
    assert "listen 2375" in public and "listen 127.0.0.1:2376" in conf   # ham Docker yalnızca konteyner içinden
    assert "listen 0.0.0.0:2376" not in conf and "listen 2376" not in conf


@pytest.mark.parametrize("services", [SERVICES, GPU])
def test_alloy_runs_unprivileged_via_proxy(services):
    alloy = services["alloy"]
    assert alloy["user"] == "473:473" and alloy["cap_drop"] == ["ALL"]
    assert "dockerapi" in alloy["networks"]
    for conf in ("config.alloy", "gpu.alloy"):
        text = (INFRA_DIR / "observability/alloy" / conf).read_text(encoding="utf-8")
        assert "unix:///var/run/docker.sock" not in text and "tcp://docker-api:2375" in text


def test_proxy_allows_only_reads_and_strips_secrets():
    conf = (PROXY_DIR / "nginx.conf").read_text(encoding="utf-8")
    # her dışa açık konum ya yalnızca GET'e izin verir ya da 403/internal'dır
    blocks = conf.split("location ")[1:]
    for block in blocks:
        body = block.split("}", 1)[0] + "}"
        assert "limit_except GET" in block or "return 403" in body or "internal;" in body, block[:80]
    for forbidden in ("exec", "create", "archive", "images", "secrets", "build", "attach", "events"):
        assert all(forbidden not in line for line in conf.splitlines() if line.strip().startswith("location")), forbidden
    js = (PROXY_DIR / "filter.js").read_text(encoding="utf-8")
    for field in ("'Env'", "'Cmd'", "'Args'", "'Entrypoint'", "'Command'", "'Mounts'"):
        assert field not in js.split("function list")[0], f"inspect beyaz listesinde {field}"
    assert "'Command'" not in js and "'Env'" not in js


def test_grafana_reaches_keycloak_only_over_idp_network():
    """Grafana OIDC girişi sunucudan sunucuya Keycloak ister (token/userinfo). Y4 ayrımı korunur: Keycloak izleme
    ağına, Grafana uygulama ağına girmez; ikisini yalnızca dışarı rotası olmayan `idp` ağı bağlar."""
    services, networks = COMPOSE["services"], COMPOSE["networks"]
    assert services["grafana"]["networks"] == ["monitoring", "idp"]
    assert "monitoring" not in services["keycloak"].get("networks", ["default"])
    assert "idp" in services["keycloak"]["networks"] and "default" in services["keycloak"]["networks"]
    assert networks["idp"] == {"internal": True}
    members = {n for n, s in services.items() if "idp" in (s.get("networks") or [])}
    assert members == {"keycloak", "grafana"}
    env = services["grafana"]["environment"]
    assert "//keycloak:8080/realms/hisar-ops/" in env["GF_AUTH_GENERIC_OAUTH_TOKEN_URL"]


# ADR-035: dışarıya (VLAN / internet) bağlanabilen yalnızca Traefik (tek giriş) ve Loki (GPU logları, host
# güvenlik duvarıyla yalnızca GPU'ya). Diğer her yayımlanan port 127.0.0.1'e sabit.
CONFIGURABLE_BIND = {"traefik": "${PROXY_BIND:-127.0.0.1}:", "loki": "${LOKI_BIND:-127.0.0.1}:"}


@pytest.mark.parametrize("name", sorted(n for n, s in SERVICES.items() if s.get("ports")))
def test_published_ports_bind_loopback_unless_designated(name):
    prefix = CONFIGURABLE_BIND.get(name, "127.0.0.1:")
    for port in SERVICES[name]["ports"]:
        assert str(port).startswith(prefix), f"{name}: {port} — yalnızca {prefix} ile yayımlanabilir"


def test_bucket_listing_policies_allow_bucket_location():
    """S3 istemcileri listelemeden önce kovanın bölgesini sorabilir: ListBucket veren her politika GetBucketLocation da
    verir (yoksa AccessDenied; H8'de sandbox süpürücüsünde bulundu)."""
    import json
    for path in sorted((INFRA_DIR / "objectstore").glob("*-policy.json")):
        for statement in json.loads(path.read_text())["Statement"]:
            actions = set(statement["Action"])
            if "s3:ListBucket" in actions:
                assert "s3:GetBucketLocation" in actions, path.name


def test_sandbox_network_reaches_only_the_egress_proxy():
    """ADR-053: ağlı sandbox konteynerleri sandboxnet'te; ağ iç (dışarı rota yok), üyesi yalnızca sandbox-egress
    (sabit adres). Vekil sertleştirilmiş, portu yayınlanmamış; sandbox-service ve Docker süzgeci aynı ağ adını bilir."""
    services, networks = COMPOSE["services"], COMPOSE["networks"]
    net = networks["sandboxnet"]
    assert net["internal"] is True and net["name"].endswith("_sandboxnet")
    members = {k for k, s in services.items() if "sandboxnet" in (s.get("networks") or [])}
    assert members == {"sandbox-egress"}
    egress = services["sandbox-egress"]
    assert egress["networks"]["sandboxnet"]["ipv4_address"] == "172.30.244.250" and "ports" not in egress
    assert egress["cap_drop"] == ["ALL"] and egress["read_only"] is True
    assert set(egress["networks"]) == {"sandboxnet", "outbound"}      # metrik / iç ağ yok: sandbox'tan erişilemez
    svc_env, proxy_env = services["sandbox-service"]["environment"], services["sandbox-docker-api"]["environment"]
    assert svc_env["SANDBOX_NETWORK"] == proxy_env["SANDBOX_NETWORK"] == net["name"]
    assert svc_env["SANDBOX_EGRESS_ADDR"].startswith("172.30.244.250:")


# ANAYASA §13 Altyapı: uzun ömürlü her servis healthcheck taşır. İstisnalar gerekçesiyle (büyümemeli).
GPU_MODELS = yaml.safe_load((INFRA_DIR / "compose.gpu.models.yml").read_text(encoding="utf-8"))["services"]
ONE_SHOT = {"objectstore-init", "backup-objectstore", "restore-test-db", "sandbox-image", "sandboxd-image", "gpu-test",
            "model-tools"}                       # tek seferlik / derleme / araç: çalışıp çıkar
NO_SHELL_SCRAPED = {"loki", "redis-exporter", "alloy", "dcgm-exporter"}   # kabuk ve HTTP aracı yok; Prometheus `up`
                                                                          # + ServiceDown alarmı izler (P0 T3)


@pytest.mark.parametrize("name", sorted({**SERVICES, **GPU, **GPU_MODELS}))
def test_long_running_services_have_healthcheck(name):
    svc = {**SERVICES, **GPU, **GPU_MODELS}[name]
    if name in ONE_SHOT or name in NO_SHELL_SCRAPED:
        return
    assert "healthcheck" in svc, f"{name}: healthcheck yok (ANAYASA §13)"


def test_no_shell_services_are_scraped_by_prometheus():
    prom = (INFRA_DIR / "observability/prometheus/prometheus.yml").read_text(encoding="utf-8")
    for name, port in {"loki": 3100, "alloy": 12345, "redis-exporter": 9121}.items():
        assert f"{name}:{port}" in prom, f"{name} Prometheus'ta taranmıyor; healthcheck istisnası geçersiz"
    gpu = (INFRA_DIR / "observability/prometheus/targets/gpu.yml").read_text(encoding="utf-8")
    assert ":9400" in gpu and "dcgm" in gpu          # GPU kurulumunda hedef doldurulur (docs/15)


def test_no_minio_left_in_infra():
    """H15 (ADR-028 eki): MinIO hiçbir biçimde kullanılmaz (§8); ad compose ve örnek ortamda geçmez."""
    for name in ("compose.yml", "compose.gpu.yml", ".env.example", "Makefile"):
        assert "minio" not in (INFRA_DIR / name).read_text(encoding="utf-8").lower(), name


def test_clickhouse_keeps_query_log_for_langfuse_v4():
    """Langfuse v4 arka plan göçleri sorgu durumunu system.query_log'dan okur (H16); bellek ayarı onu kapatmaz,
    yalnızca kısa saklama süresiyle sınırlar."""
    xml = (INFRA_DIR / "clickhouse" / "low-memory.xml").read_text(encoding="utf-8")
    assert '<query_log remove="1"/>' not in xml
    assert "<ttl>event_date + INTERVAL 1 DAY DELETE</ttl>" in xml


def test_langfuse_v4_write_mode_is_explicit():
    env = COMPOSE["x-langfuse-env"]
    assert env["LANGFUSE_MIGRATION_V4_WRITE_MODE"] == "events_only"
    assert env["TELEMETRY_ENABLED"] == "false"                      # veri dışarı çıkmaz (ADR-005)


# --- M1: sandbox kümesi (k3s + agent-sandbox) ---------------------------------------------------------------
K8S_DIR = INFRA_DIR / "sandbox/k8s"
AGENT_SANDBOX_SHA256 = "e6fa909d82392b201ef80003dd91390450266ba356caa9be04a1c89c3caa65dc"   # v1.0.6 yayını
SANDBOXD_COMMIT = "cd0761d5001baaf293460cd382ee318744d6b249"                                 # v1.0.6 etiketi


def test_cluster_sandbox_service_reachable_only_from_harness():
    """M1 adım 3: kümedeki sandbox-service'e yalnızca agent-service ve runs-worker (sandboxk8s, iç ağ); kube-proxy
    NodePort'u yalnızca o alt ağda açar (k3s'in outbound arayüzünde değil)."""
    services, networks = COMPOSE["services"], COMPOSE["networks"]
    members = {k for k, s in services.items() if "sandboxk8s" in (s.get("networks") or [])}
    assert members == {"agent-service", "runs-worker", "sandbox-k8s"} and networks["sandboxk8s"]["internal"] is True
    subnet = networks["sandboxk8s"]["ipam"]["config"][0]["subnet"]
    assert f"--kube-proxy-arg=nodeport-addresses={subnet}" in services["sandbox-k8s"]["command"]


def test_only_the_sandbox_cluster_is_privileged():
    """M1 K4: k3s kendi containerd'sini yönetir; privileged yalnızca o, API yalnızca 127.0.0.1, Docker soketi yok."""
    assert [n for n, s in SERVICES.items() if s.get("privileged")] == ["sandbox-k8s"]
    k3s = SERVICES["sandbox-k8s"]
    assert "@sha256:" in k3s["image"] and k3s["profiles"] == ["sandbox-k8s"]
    assert all(p.startswith("127.0.0.1:") for p in k3s["ports"])
    assert "docker.sock" not in " ".join(map(str, k3s["volumes"]))
    assert all(v.endswith(":ro") for v in k3s["volumes"] if v.startswith("./"))


def test_sandbox_cluster_components_are_pinned():
    import hashlib
    manifest = (K8S_DIR / "agent-sandbox-v1.0.6.yaml").read_bytes()
    assert hashlib.sha256(manifest).hexdigest() == AGENT_SANDBOX_SHA256
    assert b"agent-sandbox-controller:v1.0.6" in manifest
    build = SERVICES["sandboxd-image"]["build"]
    assert build["context"].endswith(f"#{SANDBOXD_COMMIT}") and SERVICES["sandboxd-image"]["profiles"] == ["build"]


def test_sandbox_service_is_confined_to_tenant_namespaces():
    """M1: RBAC etiketle daraltamaz; ValidatingAdmissionPolicy kurum-* + hisar.io/tenant + Pod Security restricted."""
    docs = {(d["kind"], d["metadata"]["name"]): d
            for d in yaml.safe_load_all((K8S_DIR / "hisar-base.yaml").read_text(encoding="utf-8"))}
    for name in ("hisar-sandbox-tenant-objects", "hisar-sandbox-tenant-namespaces"):
        policy = docs[("ValidatingAdmissionPolicy", name)]["spec"]
        assert policy["failurePolicy"] == "Fail"
        assert docs[("ValidatingAdmissionPolicyBinding", name)]["spec"]["validationActions"] == ["Deny"]
    rules = docs[("ValidatingAdmissionPolicy", "hisar-sandbox-tenant-namespaces")]["spec"]["validations"][0]
    assert 'startsWith("kurum-")' in rules["expression"] and '"restricted"' in rules["expression"]
    role = docs[("ClusterRole", "hisar-sandbox-service")]["rules"]
    pods = next(r for r in role if r["resources"] == ["pods"])
    assert set(pods["verbs"]) == {"get", "list", "watch"}           # pod oluşturamaz; sandbox'ı denetleyici açar
    assert not any("*" in r["verbs"] or "secrets" in r["resources"] for r in role)
    for ns in ("hisar-sandbox", "sandbox-egress"):
        assert docs[("Namespace", ns)]["metadata"]["labels"]["pod-security.kubernetes.io/enforce"] == "restricted"


def test_sandbox_workload_cannot_outrank_its_managers():
    """M1 adım 4: bellek baskısında önce sandbox (kullanıcı kodu) çıkar; denetleyici, servis ve vekil korunur."""
    docs = {(d["kind"], d["metadata"]["name"]): d
            for d in yaml.safe_load_all((K8S_DIR / "hisar-base.yaml").read_text(encoding="utf-8"))}
    system, workload = docs[("PriorityClass", "hisar-sandbox-system")], docs[("PriorityClass", "hisar-sandbox-workload")]
    assert system["value"] > workload["value"] and workload["preemptionPolicy"] == "Never"
    rules = docs[("ValidatingAdmissionPolicy", "hisar-sandbox-tenant-objects")]["spec"]["validations"]
    assert any('"hisar-sandbox-workload"' in r["expression"] for r in rules)
    for f in ("sandbox-service.yaml", "sandbox-egress.yaml"):
        dep = next(yaml.safe_load_all((K8S_DIR / f).read_text(encoding="utf-8")))
        assert dep["spec"]["template"]["spec"]["priorityClassName"] == "hisar-sandbox-system", f
    assert "hisar-sandbox-system" in (INFRA_DIR / "Makefile").read_text(encoding="utf-8")   # denetleyici patch'i
    from modules.sandbox.domain import k8s
    from modules.sandbox.domain.spec import Limits
    t = k8s.template("t", Limits(1000, 256, 64, 64, 8, 300), k8s.Images("a", "b"))
    assert t["spec"]["podTemplate"]["spec"]["priorityClassName"] == "hisar-sandbox-workload"
