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
            assert name == "docker-api", f"{file}:{name} soketi doğrudan bağlıyor"
    proxy = services["docker-api"]
    assert proxy["networks"] == ["dockerapi"] and "ports" not in proxy
    assert proxy.get("user") in (None, "") and proxy["cap_drop"] == ["ALL"]      # imajın yetkisiz kullanıcısı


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
