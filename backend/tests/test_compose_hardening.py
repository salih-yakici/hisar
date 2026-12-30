"""Konteyner yapılandırması (compose.yml) güvenlik denetimleri."""

import re

import pytest
import yaml

from hisar_core.config import INFRA_DIR

COMPOSE = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))
SERVICES = COMPOSE["services"]
API_SERVICES = ["portal-api", "agent-service", "rag-service", "guard-service", "docgen-service"]


@pytest.mark.parametrize("name", API_SERVICES)
def test_api_docs_closed_in_containers(name):
    """2. tur Y13: /docs, /redoc, /openapi.json konteynerde yok (uygulama 404; proxy ayrıca 403)."""
    assert SERVICES[name]["environment"]["EXPOSE_API_DOCS"] == "false"


def test_litellm_generates_256_bit_keys():
    """AKS: geçidin ürettiği ve döndürdüğü sanal anahtar 32 bayt (256 bit) rastgelelik; LiteLLM varsayılanı 16."""
    assert SERVICES["litellm"]["environment"]["LENGTH_OF_LITELLM_GENERATED_KEY"] == "32"


HARDENED = [
    "traefik",
    "portal",
    "portal-api",
    "agent-service",
    "rag-service",
    "guard-service",
    "docgen-service",
    "ingest-worker",
    "voice-service",
    "watermark",
    "voice-worker",
    "voice-agent",
    "secrets-voice-agent",
    "secrets-watermark",
    "asterisk",
    "secrets-asterisk",
]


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
            assert name == "docker-api", f"{file}:{name} soketi doğrudan bağlıyor"
    proxy = services["docker-api"]
    assert proxy["networks"] == ["dockerapi"] and "ports" not in proxy
    assert proxy.get("user") in (None, "") and proxy["cap_drop"] == ["ALL"]  # imajın yetkisiz kullanıcısı


def test_sandbox_runs_only_in_the_cluster():
    """M1 adım 6: Docker yolu (sandbox-docker-api, Compose'daki sandbox-service ve vekil, sandboxnet) yok; harness
    varsayılan olarak kümedeki sandbox-service'e gider."""
    services, networks = COMPOSE["services"], COMPOSE["networks"]
    assert not {"sandbox-docker-api", "sandbox-service", "sandbox-egress"} & set(services)
    assert not {"sandbox", "sandboxdocker", "sandboxnet"} & set(networks)
    for name in ("agent-service", "runs-worker"):
        assert (
            services[name]["environment"]["SANDBOX_SERVICE_URL"] == "${SANDBOX_SERVICE_URL:-http://sandbox-k8s:30840}"
        )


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
        assert all(forbidden not in line for line in conf.splitlines() if line.strip().startswith("location")), (
            forbidden
        )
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
    assert (
        "idp" in services["keycloak"]["networks"] and "iam" in services["keycloak"]["networks"]
    )  # P1: uygulama iam'dan
    assert networks["idp"] == {"internal": True}
    members = {n for n, s in services.items() if "idp" in (s.get("networks") or [])}
    assert members == {"keycloak", "grafana"}
    env = services["grafana"]["environment"]
    assert "//keycloak:8080/realms/hisar-ops/" in env["GF_AUTH_GENERIC_OAUTH_TOKEN_URL"]


def test_watermark_reachable_only_from_voice_callers():
    """SES S4b: filigran servisi yalnızca kendi ağında (dışarı rota yok); ona voice-service ve portal-api erişir.
    Port yayımlanmaz, sır taşımaz."""
    services, networks = COMPOSE["services"], COMPOSE["networks"]
    assert services["watermark"]["networks"] == ["watermark"] and "ports" not in services["watermark"]
    assert networks["watermark"] == {"internal": True}
    members = {n for n, s in services.items() if "watermark" in (s.get("networks") or [])}
    assert members == {"watermark", "voice-service", "portal-api"}
    for caller in ("voice-service", "portal-api"):
        assert services[caller]["environment"]["WATERMARK_URL"] == "http://watermark:8600"


# ADR-035: dışarıya (VLAN / internet) bağlanabilen yalnızca Traefik (tek giriş) ve Loki (GPU logları, host
# güvenlik duvarıyla yalnızca GPU'ya). Diğer her yayımlanan port 127.0.0.1'e sabit.
CONFIGURABLE_BIND = {"traefik": "${PROXY_BIND:-127.0.0.1}:", "loki": "${LOKI_BIND:-127.0.0.1}:",
                     # Asterisk SIP TLS + RTP (ADR-106, TEL T1/T2): yalnızca TELEPHONY_ALLOW_IPS'ten — host güvenlik
                     # duvarı (docker-firewall.sh, boş liste DROP) ve PJSIP ACL aynı izin listesiyle
                     "asterisk": "${TELEPHONY_BIND:-127.0.0.1}:"}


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


# ANAYASA §13 Altyapı: uzun ömürlü her servis healthcheck taşır. İstisnalar gerekçesiyle (büyümemeli).
GPU_MODELS = yaml.safe_load((INFRA_DIR / "compose.gpu.models.yml").read_text(encoding="utf-8"))["services"]
ONE_SHOT = {
    "objectstore-init",
    "openbao-seal-init",
    "backup-objectstore",
    "restore-test-db",
    "sandbox-image",
    "sandbox-browser-image",
    "sandboxd-image",
    "gpu-test",
    "model-tools",
}  # tek seferlik / derleme / araç: çalışıp çıkar
NO_SHELL_SCRAPED = {"loki", "redis-exporter", "dcgm-exporter"}  # kabuk ve HTTP aracı yok; Prometheus `up`
# + ServiceDown alarmı izler (P0 T3). Alloy (iki
# sunucuda) bash /dev/tcp ile denetlenir (DZ1 B6)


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
    assert ":9400" in gpu and "dcgm" in gpu  # GPU kurulumunda hedef doldurulur (docs/15)


def test_every_metrics_port_service_is_scraped():
    """DZ1 B2 (yığın 1): `METRICS_PORT` taşıyan her uygulama servisi Prometheus app hedeflerinde, aynı portla ve
    `service` etiketi adıyla; Prometheus'un kazıma ağına (metrics) bağlı. Yoksa göstergesi (ör. runs-worker'ın görev
    alarmları) hiç tetiklenmez ve servis düşünce ServiceDown çalışmaz."""
    targets = yaml.safe_load((INFRA_DIR / "observability/prometheus/targets/app.yml").read_text(encoding="utf-8"))
    scraped = {t: group["labels"]["service"] for group in targets for t in group["targets"]}
    with_port = {
        n: s["environment"]["METRICS_PORT"]
        for n, s in SERVICES.items()
        if "METRICS_PORT" in (s.get("environment") or {})
    }
    assert {"runs-worker", "voice-worker", "litellm-admin"} <= set(with_port)
    for name, port in with_port.items():
        assert scraped.get(f"{name}:{port}") == name, f"{name}:{port} app.yml'de yok"
        assert "metrics" in SERVICES[name]["networks"], f"{name}: Prometheus'un kazıma ağında değil"


def test_app_server_node_exporter_matches_gpu_and_stays_internal():
    """DZ1 B3: uygulama sunucusunun diski (DiskAlmostFull) node-exporter'la; GPU'dakiyle aynı imaj + özet, host kökü
    salt okunur ve sunucu biçiminde rslave, yalnızca monitoring ağı, host'a port yok; Prometheus `node` işi kazır."""
    node = SERVICES["node-exporter"]
    assert node["image"] == GPU["node-exporter"]["image"] and node["profiles"] == ["monitoring"]
    assert node["command"] == ["--path.rootfs=/host"] and node["volumes"] == [
        "/:/host:${NODE_EXPORTER_MOUNT_OPTS:-ro,rslave}"
    ]
    assert node["networks"] == ["monitoring"] and "ports" not in node and "healthcheck" in node
    assert node["read_only"] is True and node["cap_drop"] == ["ALL"]
    prom = yaml.safe_load((INFRA_DIR / "observability/prometheus/prometheus.yml").read_text(encoding="utf-8"))
    job = next(j for j in prom["scrape_configs"] if j["job_name"] == "node")
    assert job["static_configs"][0]["targets"] == ["node-exporter:9100"]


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


def test_clickhouse_logs_to_stdout_as_json_without_query_text():
    """DZ1 B4: günlük Docker çıktısına (Alloy okur) JSON; seviye warning (debug / trace executeQuery sorgu metni taşır,
    §7.7); dosya günlüğü kapalı (aynı içerik Loki'de)."""
    xml = (INFRA_DIR / "clickhouse" / "logging.xml").read_text(encoding="utf-8")
    for part in (
        "<level>warning</level>",
        "<console>1</console>",
        "<log></log>",
        "<errorlog></errorlog>",
        "<type>json</type>",
    ):
        assert part in xml, part
    assert (
        "./clickhouse/logging.xml:/etc/clickhouse-server/config.d/logging.xml:ro" in SERVICES["clickhouse"]["volumes"]
    )


def test_langfuse_v4_write_mode_is_explicit():
    env = COMPOSE["x-langfuse-env"]
    assert env["LANGFUSE_MIGRATION_V4_WRITE_MODE"] == "events_only"
    assert env["TELEMETRY_ENABLED"] == "false"  # veri dışarı çıkmaz (ADR-005)


def test_langfuse_web_listens_on_all_its_networks_only():
    """IM 2b: web her ağında dinler (`HOSTNAME` düz `0.0.0.0`, sağlık 127.0.0.1); işçi değişmez. Bütün ağlarında
    dinlediği için ağ kümesi ve yayın burada sabit (security şart 1): yeni bir ağ sessizce erişim açmasın."""
    web, worker = SERVICES["langfuse"], SERVICES["langfuse-worker"]
    assert web["environment"]["HOSTNAME"] == "0.0.0.0"
    assert "HOSTNAME" not in COMPOSE["x-langfuse-env"]                  # çapada değil: işçi almasın
    assert "HOSTNAME" not in worker["environment"]
    assert "127.0.0.1:3000/api/public/health" in " ".join(web["healthcheck"]["test"])
    assert set(web["networks"]) == {"obs", "db", "objects", "pub-langfuse"}
    assert web["ports"] == ["127.0.0.1:3000:3000"]
    assert set(worker["networks"]) == {"obs", "db", "objects"}
    assert "ports" not in worker


def test_langfuse_restarts_when_its_redis_is_recreated():
    """IM 2b, S1 (a): `redis-langfuse` yeniden kurulunca web ve işçi yeniden başlar (eski adrese bağlı kalmazlar)."""
    for name in ("langfuse", "langfuse-worker"):
        assert SERVICES[name]["depends_on"]["redis-langfuse"] == {"condition": "service_healthy", "restart": True}


SECRET_REF = re.compile(r"\$\{?LANGFUSE_SECRET_KEY\b")   # her yazımı: ${X}, ${X:-…}, $X


def test_langfuse_identity_surface_is_closed():
    """IM 2b, security şart 2: kayıt kapalı, yönetici API anahtarı ve SSO / OAuth girişi yok; proje gizli anahtarı
    yalnızca Langfuse'un kendi ortamında (çapa) ve LiteLLM'de."""
    env = COMPOSE["x-langfuse-env"]
    assert env["AUTH_DISABLE_SIGNUP"] == "true"
    for name in ("langfuse", "langfuse-worker"):
        assert "env_file" not in SERVICES[name]                           # ortam yalnızca burada görülür
        keys = set(SERVICES[name]["environment"])
        assert SERVICES[name]["environment"]["AUTH_DISABLE_SIGNUP"] == "true"   # servis çapayı ezmesin
        assert "ADMIN_API_KEY" not in keys
        assert {k for k in keys if k.startswith("AUTH_")} == {"AUTH_DISABLE_SIGNUP"}
    holders = {n for n, s in SERVICES.items()
               if any(SECRET_REF.search(str(v)) for v in (s.get("environment") or {}).values())}
    assert holders == {"litellm", "langfuse", "langfuse-worker"}         # web ve işçi çapadan alır
    raw = (INFRA_DIR / "compose.yml").read_text(encoding="utf-8")
    lines = [line.strip() for line in raw.splitlines() if SECRET_REF.search(line)]
    assert lines == ["LANGFUSE_INIT_PROJECT_SECRET_KEY: ${LANGFUSE_SECRET_KEY}",      # çapa
                     "LANGFUSE_SECRET_KEY: ${LANGFUSE_SECRET_KEY}"]                   # litellm


# --- M1: sandbox kümesi (k3s + agent-sandbox) ---------------------------------------------------------------
K8S_DIR = INFRA_DIR / "sandbox/k8s"
AGENT_SANDBOX_SHA256 = "e6fa909d82392b201ef80003dd91390450266ba356caa9be04a1c89c3caa65dc"  # v1.0.6 yayını
SANDBOXD_COMMIT = "cd0761d5001baaf293460cd382ee318744d6b249"  # v1.0.6 etiketi


def test_cluster_sandbox_service_reachable_only_from_harness():
    """M1 adım 3: kümedeki sandbox-service'e yalnızca agent-service ve runs-worker (sandboxk8s, iç ağ; Prometheus kazır); kube-proxy
    NodePort'u yalnızca o alt ağda açar (k3s'in outbound arayüzünde değil)."""
    services, networks = COMPOSE["services"], COMPOSE["networks"]
    members = {k for k, s in services.items() if "sandboxk8s" in (s.get("networks") or [])}
    assert members == {"agent-service", "runs-worker", "sandbox-k8s", "prometheus"}  # prometheus: kazıma (adım 6)
    assert networks["sandboxk8s"]["internal"] is True
    subnet = networks["sandboxk8s"]["ipam"]["config"][0]["subnet"]
    assert f"--kube-proxy-arg=nodeport-addresses={subnet}" in services["sandbox-k8s"]["command"]


def test_web_search_leaves_only_through_its_own_egress_network():
    """WA (ADR-107): web araması yalnızca agent-service / runs-worker'dan, iç `search-egress` ağıyla mcp-egress'e
    (squid bu alt ağdan yalnızca Brave'e CONNECT geçirir, tests/test_egress_proxy.py). Sabit adres yok: kaynak alt ağla
    tanınır. İki süreç başka dış ağa çıkmaz; vekil ve maskeleyici adresi sabit, anahtar ve belirteç compose'da yok
    (kasa, tests/test_openbao_config.py). Kurulum bayrağı dört süreçte aynı değişkenden."""
    services, networks = COMPOSE["services"], COMPOSE["networks"]
    members = {k for k, s in services.items() if "search-egress" in (s.get("networks") or [])}
    assert members == {"agent-service", "runs-worker", "mcp-egress"}
    assert networks["search-egress"] == {"internal": True, "ipam": {"config": [{"subnet": "172.30.247.0/24"}]}}
    assert services["mcp-egress"]["networks"]["search-egress"] == {}
    outbound = {n for n, v in networks.items() if not (v or {}).get("internal")}
    for name in ("agent-service", "runs-worker"):
        env = services[name]["environment"]
        assert env["EGRESS_PROXY"] == "http://mcp-egress:3128", name
        assert env["GUARD_SERVICE_URL"] == "http://guard-service:8500", name
        assert not {"BRAVE_API_KEY", "GUARD_SERVICE_TOKEN"} & set(env), name
        assert not (set(services[name]["networks"]) - {"edge"}) & outbound, name   # edge: agent-service dış API girişi
    for name in ("agent-service", "runs-worker", "portal-api", "guard-service"):
        assert services[name]["environment"]["WEB_SEARCH_ENABLED"] == "${WEB_SEARCH_ENABLED:-false}", name


def test_docgen_service_is_confined_to_internal_networks_and_bounded():
    """SM (ADR-108, security koşul 7): güvenilmez şablonu açan docgen-service yalnızca iç ağlarda (veritabanı, nesne
    deposu, kasa, kazıma ve yalnızca çağıranlarının bulunduğu `docgen` ağı; `app` ağında değil); yayınlanmış port, Traefik etiketi, çıkış vekili ve çıkış ağı yok;
    model geçidi, Redis ve Keycloak ağı yok. Bellek, CPU ve süreç sayısı sınırlı, eş zamanlı iş tavanı ayarlı.
    Çağıranlar (portal-api, agent-service, runs-worker) aynı iç adrese gider."""
    services, networks = COMPOSE["services"], COMPOSE["networks"]
    svc = services["docgen-service"]
    assert svc["networks"] == ["vault", "db", "objects", "docgen", "metrics"]       # app ağı yok (watermark emsali)
    assert networks["docgen"] == {"internal": True}
    assert {k for k, s in services.items() if "docgen" in (s.get("networks") or [])} == {
        "docgen-service", "portal-api", "agent-service", "runs-worker"}
    assert all(networks[n]["internal"] is True for n in svc["networks"])
    assert "ports" not in svc and "labels" not in svc and "extra_hosts" not in svc
    assert not {k for k in svc["environment"] if "PROXY" in k or k.startswith(("LITELLM", "KEYCLOAK", "REDIS"))}
    assert svc["mem_limit"].startswith("${DOCGEN_SERVICE_MEM_LIMIT:-") and svc["cpus"] == "${DOCGEN_SERVICE_CPUS:-2}"
    assert 0 < svc["pids_limit"] <= 256
    assert svc["environment"]["DOCGEN_MAX_CONCURRENCY"] == "${DOCGEN_MAX_CONCURRENCY:-2}"
    assert svc["command"][:2] == ["uvicorn", "apps.docgen_service.main:app"] and svc["profiles"] == ["app"]
    assert svc["volumes"] == ["./limits.toml:/etc/hisar/limits.toml:ro"]       # katalog, model ve kaynak kodu yok
    for caller in ("portal-api", "agent-service", "runs-worker"):
        env = services[caller]["environment"]
        assert env["DOCGEN_SERVICE_URL"] == "http://docgen-service:8600", caller
        assert "DOCGEN_SERVICE_TOKEN" not in env, caller                         # belirteç kasadan
        assert env["PRESENTATIONS_ENABLED"] == "${PRESENTATIONS_ENABLED:-false}", caller   # tek bayrak, kapalı varsayılan
        assert env["DOCGEN_TIMEOUT_S"] == "${DOCGEN_TIMEOUT_S:-150}", caller
        assert "docgen" in services[caller]["networks"], caller


def test_docgen_objects_are_confined_to_their_own_bucket_prefix():
    """SM (security koşul 4, 6): nesne deposu kullanıcısı `docgen` yalnızca `docgen` kovasının `docgen/` önekinde
    yaz / oku / sil; listeleme yok. Bu kovaya başka kullanıcı yetkisi yok; portal-api'nin docgen kullanıcısı yok."""
    import json

    policies = {p.name.removesuffix("-policy.json"): json.loads(p.read_text())
                for p in (INFRA_DIR / "objectstore").glob("*-policy.json")}
    statements = policies["docgen"]["Statement"]
    objects = next(s for s in statements if s["Sid"] == "DocgenTemplateObjects")
    assert objects["Resource"] == ["arn:aws:s3:::docgen/docgen/*"]
    assert set(objects["Action"]) == {"s3:PutObject", "s3:GetObject", "s3:DeleteObject"}
    assert not any("s3:ListBucket" in s["Action"] for s in statements)
    others = [name for name, policy in policies.items() if name != "docgen"
              and "arn:aws:s3:::docgen" in json.dumps(policy)]
    assert others == []
    init = COMPOSE["services"]["objectstore-init"]
    script = init["entrypoint"]
    assert "langfuse sandbox voice docgen conversations; do rc bucket create" in script
    assert "rc admin user add yerel docgen $$OBJECTSTORE_DOCGEN_SECRET;" in script
    assert re.findall(r"policy attach yerel (\S*docgen\S*) --user (\S+?)[;\"]", script) == [("docgen", "docgen")]
    assert init["environment"]["OBJECTSTORE_DOCGEN_SECRET"] == "${OBJECTSTORE_DOCGEN_SECRET}"
    assert "OBJECTSTORE_ENDPOINT" in COMPOSE["services"]["docgen-service"]["environment"]


def _actions(policy: dict) -> set[tuple[str, str, str]]:
    """(eylem, kaynak, koşul): politika eylem eylem karşılaştırılır (fazladan yetki de yakalanır)."""
    import json

    return {(a, r, json.dumps(st.get("Condition"))) for st in policy["Statement"] for a in st["Action"]
            for r in st["Resource"]}


def test_conversation_images_are_least_privilege_per_user():
    """GR (K8, security koşul 7): sohbet resimleri `conversations` kovasının `images/` önekinde. `portal-images`
    (portal-api) yalnızca yaz / sil ve yalnızca `images/` önekinde listele, okuma yok; `agent-images` (agent-service,
    runs-worker) yalnızca oku; `ingest` süpürücüsü kovada yalnızca listele / sil. Kovaya başka politika dokunmaz;
    sürümleme açılmaz (silinen resim eski sürüm olarak kalmaz)."""
    import json

    policies = {p.name.removesuffix("-policy.json"): json.loads(p.read_text())
                for p in (INFRA_DIR / "objectstore").glob("*-policy.json")}
    bucket, images = "arn:aws:s3:::conversations", "arn:aws:s3:::conversations/images/*"
    free, prefixed = "null", json.dumps({"StringLike": {"s3:prefix": ["images/*"]}})
    assert _actions(policies["conversations-portal"]) == {
        ("s3:PutObject", images, free), ("s3:DeleteObject", images, free),
        ("s3:ListBucket", bucket, prefixed), ("s3:GetBucketLocation", bucket, prefixed),  # aynı ifadede (yukarıdaki kural)
        ("s3:GetBucketLocation", bucket, free)}
    assert _actions(policies["conversations-agent"]) == {
        ("s3:GetObject", images, free), ("s3:GetBucketLocation", bucket, free)}
    assert _actions(policies["conversations-sweep"]) == {
        ("s3:DeleteObject", f"{bucket}/*", free), ("s3:ListBucket", bucket, free),
        ("s3:GetBucketLocation", bucket, free)}
    touching = {name for name, policy in policies.items() if bucket in json.dumps(policy)}
    assert touching == {"conversations-portal", "conversations-agent", "conversations-sweep"}

    init = COMPOSE["services"]["objectstore-init"]
    script, env = init["entrypoint"], init["environment"]
    assert re.findall(r"policy attach yerel (\S*conversations\S*) --user (\S+?)[;\"]", script) == [
        ("documents-ingest,sandbox-sweep,conversations-sweep", "ingest"),
        ("conversations-portal", "portal-images"), ("conversations-agent", "agent-images")]
    for user, secret in (("portal-images", "OBJECTSTORE_PORTAL_IMAGES_SECRET"),
                         ("agent-images", "OBJECTSTORE_AGENT_IMAGES_SECRET")):
        assert f"rc admin user add yerel {user} $${secret};" in script
        assert env[secret] == f"${{{secret}}}"
        users = [n for n, svc in SERVICES.items() if secret in json.dumps(svc.get("environment") or {})]
        assert users == ["objectstore-init"], secret                         # servislere kasadan
    assert not re.search(r"\bversion", script, re.I)


def test_only_the_sandbox_cluster_is_privileged():
    """M1 K4: k3s kendi containerd'sini yönetir; privileged yalnızca o, API yalnızca 127.0.0.1, Docker soketi yok."""
    assert [n for n, s in SERVICES.items() if s.get("privileged")] == ["sandbox-k8s"]
    k3s = SERVICES["sandbox-k8s"]
    assert "@sha256:" in k3s["image"] and k3s["profiles"] == ["app"]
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
    docs = {
        (d["kind"], d["metadata"]["name"]): d
        for d in yaml.safe_load_all((K8S_DIR / "hisar-base.yaml").read_text(encoding="utf-8"))
    }
    for name in ("hisar-sandbox-tenant-objects", "hisar-sandbox-tenant-namespaces"):
        policy = docs[("ValidatingAdmissionPolicy", name)]["spec"]
        assert policy["failurePolicy"] == "Fail"
        assert docs[("ValidatingAdmissionPolicyBinding", name)]["spec"]["validationActions"] == ["Deny"]
    rules = docs[("ValidatingAdmissionPolicy", "hisar-sandbox-tenant-namespaces")]["spec"]["validations"][0]
    assert 'startsWith("kurum-")' in rules["expression"] and '"restricted"' in rules["expression"]
    role = docs[("ClusterRole", "hisar-sandbox-service")]["rules"]
    pods = next(r for r in role if r["resources"] == ["pods"])
    assert set(pods["verbs"]) == {"get", "list", "watch"}  # pod oluşturamaz; sandbox'ı denetleyici açar
    boxes = next(r for r in role if r["resources"] == ["sandboxes"])
    assert set(boxes["verbs"]) == {"get", "list", "watch"}  # askıya alma kalktı (CAK): yalnızca claim yönetilir
    assert not any("*" in r["verbs"] or "secrets" in r["resources"] for r in role)
    for ns in ("hisar-sandbox", "sandbox-egress"):
        assert docs[("Namespace", ns)]["metadata"]["labels"]["pod-security.kubernetes.io/enforce"] == "restricted"


def test_update_applies_the_cluster_base_objects():
    """k3s bağlı dosyayı yalnızca açılışta uygular: yetki daraltması güncellemede açıkça uygulanmalı (CAK adım 6)."""
    recipe = (INFRA_DIR / "Makefile").read_text(encoding="utf-8").split("\nsandbox-cluster-service:")[1].split("\n\n")[0]
    assert recipe.index("hisar-base.yaml") < recipe.index("sandbox-service.yaml")


def test_sandbox_workload_cannot_outrank_its_managers():
    """M1 adım 4: bellek baskısında önce sandbox (kullanıcı kodu) çıkar; denetleyici, servis ve vekil korunur."""
    docs = {
        (d["kind"], d["metadata"]["name"]): d
        for d in yaml.safe_load_all((K8S_DIR / "hisar-base.yaml").read_text(encoding="utf-8"))
    }
    system, workload = (
        docs[("PriorityClass", "hisar-sandbox-system")],
        docs[("PriorityClass", "hisar-sandbox-workload")],
    )
    assert system["value"] > workload["value"] and workload["preemptionPolicy"] == "Never"
    rules = docs[("ValidatingAdmissionPolicy", "hisar-sandbox-tenant-objects")]["spec"]["validations"]
    assert any('"hisar-sandbox-workload"' in r["expression"] for r in rules)
    for f in ("sandbox-service.yaml", "sandbox-egress.yaml"):
        dep = next(yaml.safe_load_all((K8S_DIR / f).read_text(encoding="utf-8")))
        assert dep["spec"]["template"]["spec"]["priorityClassName"] == "hisar-sandbox-system", f
    assert "hisar-sandbox-system" in (INFRA_DIR / "Makefile").read_text(encoding="utf-8")  # denetleyici patch'i
    from modules.sandbox.domain import k8s
    from modules.sandbox.domain.spec import Limits

    t = k8s.template("t", Limits(1000, 256, 64, 64, 8, 300), k8s.Images("a", "b"))
    assert t["spec"]["podTemplate"]["spec"]["priorityClassName"] == "hisar-sandbox-workload"


def test_kernel_kills_user_code_before_the_sandbox_service():
    """Çekirdeğin öldürme sırası QoS'tan gelir (öncelik yalnız kubelet'in tahliyesinde): servis Guaranteed (istek =
    sınır, bütün konteynerlerde), kullanıcı alanı değil."""
    from modules.sandbox.domain import k8s
    from modules.sandbox.domain.spec import Limits

    def guaranteed(pod: dict) -> bool:
        sizes = [c["resources"] for c in pod["containers"] + pod.get("initContainers", [])]
        return all(r["requests"] == r["limits"] and {"cpu", "memory"} <= r["limits"].keys() for r in sizes)

    service = next(yaml.safe_load_all((K8S_DIR / "sandbox-service.yaml").read_text(encoding="utf-8")))
    assert guaranteed(service["spec"]["template"]["spec"])
    for options in ({}, {"network": True}, {"network": True, "browser": True}):
        area = k8s.template("t", Limits(2000, 2048, 64, 64, 8, 300), k8s.Images("a", "b", browser="c"), **options)
        assert not guaranteed(area["spec"]["podTemplate"]["spec"]), options


def test_prometheus_reads_the_cluster_with_least_privilege():
    """M1 adım 6: Prometheus'un servis hesabı yalnızca okur; kubelet'e `nodes/proxy` değil `nodes/metrics`, pod
    vekili yalnızca yönetici namespace'lerinde (kurum namespace'lerindeki sandboxd'ye erişemez)."""
    docs = {
        (d["kind"], d["metadata"]["name"], d["metadata"].get("namespace")): d
        for d in yaml.safe_load_all((K8S_DIR / "hisar-base.yaml").read_text(encoding="utf-8"))
        if d
    }
    rules = [
        r
        for kind, name, _ in docs
        if kind == "ClusterRole" and name.startswith("hisar-prometheus")
        for r in docs[(kind, name, None)]["rules"]
    ]
    assert {v for r in rules for v in r["verbs"]} <= {"get", "list", "watch"}
    assert "nodes/proxy" not in {res for r in rules for res in r["resources"]}
    pod_bindings = {ns for kind, name, ns in docs if kind == "RoleBinding" and name == "hisar-prometheus-pods"}
    assert pod_bindings == {"hisar-sandbox", "agent-sandbox-system"}
    assert not [n for kind, n, _ in docs if kind == "ClusterRoleBinding" and n == "hisar-prometheus-pods"]
    scrape = (INFRA_DIR / "observability/prometheus/prometheus.yml").read_text(encoding="utf-8")
    assert "names: [hisar-sandbox, agent-sandbox-system]" in scrape


def test_backend_vault_services_know_their_environment():
    """Kasa kullanan backend süreçleri HISAR_ENV alır: gevşek olmayan ortamda kasasız açılış durur (DZ3 A5, §7.16)."""
    missing = sorted(
        name
        for name, svc in SERVICES.items()
        if svc.get("image") == "hisar-backend:local"
        and "BAO_SERVICE" in (svc.get("environment") or {})
        and "HISAR_ENV" not in svc["environment"]
    )
    assert not missing, f"HISAR_ENV eksik: {missing}"


BACKEND_IMAGE = "hisar-backend:local"
BACKEND_SERVICES = sorted(name for name, svc in SERVICES.items() if svc.get("image") == BACKEND_IMAGE)


def test_backend_image_services_are_known():
    assert len(BACKEND_SERVICES) >= 10 and {"agent-service", "runs-worker", "portal-api"} <= set(BACKEND_SERVICES)


@pytest.mark.parametrize("name", BACKEND_SERVICES)
def test_langsmith_tracing_is_off_in_backend_services(name):
    """DZ4 adım 11 (S9): LangChain bulut izlemesi tek yerde (`x-backend-env`) ve backend imajlı her serviste kapalı."""
    env = SERVICES[name]["environment"]
    assert env["LANGSMITH_TRACING"] == "false" and env["LANGCHAIN_TRACING_V2"] == "false"


def test_gpu_compose_mounts_only_the_model_folder():
    """GD TN2: üretilen GPU dosyasının bütünü (araçlar dahil) yalnızca model klasörünü bağlar — vllm-* salt okunur,
    model-tools yazar, öteki servislerde bağlama yok; kök ya da başka host yolu konteynere girmez."""
    assert "model-tools" in GPU_MODELS and any(n.startswith("vllm-") for n in GPU_MODELS)
    for name, svc in GPU_MODELS.items():
        want = ["/data/models:/models:ro"] if name.startswith("vllm-") else None
        want = ["/data/models:/models"] if name == "model-tools" else want
        assert svc.get("volumes") == want, f"{name}: {svc.get('volumes')}"


def test_asterisk_is_isolated_and_writes_only_its_volumes():
    """TEL T1 / T9 (ADR-106): host ağı yok, root değil; kök salt okunur, yazılabilir yalnızca astdb ve spool birimleri
    (kasa alanları salt okunur); yayın yalnızca SIP TLS ve RTP aralığı; telephony profili kapalıyken kurulmaz."""
    svc = SERVICES["asterisk"]
    assert "network_mode" not in svc and svc["networks"] == ["sip", "pub-asterisk"]
    assert svc.get("user") in (None, "") and "USER 10001:10001" in (INFRA_DIR / "asterisk/Dockerfile").read_text()
    assert svc["volumes"] == ["asteriskdb:/var/lib/asterisk", "asteriskspool:/var/spool/asterisk",
                              "asterisksecrets:/run/hisar-secrets:ro"]
    assert {str(p).rsplit(":", 1)[-1] for p in svc["ports"]} == {"5061/tcp", "20000-20099/udp"}
    for name in ("asterisk", "secrets-asterisk"):
        assert SERVICES[name]["profiles"] == ["telephony"], name
    assert SERVICES["secrets-asterisk"]["networks"] == ["vault"] and "ports" not in SERVICES["secrets-asterisk"]


def test_proxy_routes_only_the_browser_voice_socket():
    """TEL (ADR-106): Traefik voice-agent'a yalnızca tarayıcının `/voice-agent/ws` yolunu açar; Asterisk'in
    `/voice-agent/sip` yolu yalnızca iç `sip` ağından erişilir, Asterisk'e de rota yok."""
    import re

    texts = [p.read_text(encoding="utf-8") for p in sorted((INFRA_DIR / "traefik").iterdir()) if p.is_file()]
    paths = [m for t in texts for m in re.findall(r"`(/voice-agent[^`]*)`", t)]
    routed = [m for t in texts for m in re.findall(r"^\s+service:\s*voice-agent\s*$", t, re.M)]
    assert paths == ["/voice-agent/ws"] and len(routed) == 1
    assert not any("asterisk" in t or "/voice-agent/sip" in t for t in texts)
