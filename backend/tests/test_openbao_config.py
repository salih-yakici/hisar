"""SG F1 (ADR-091): kasa politikaları services.toml'dan üretilir; her servis yalnızca kendi KV sırrını okur, AppRole
kimliği ve belirteci uygulama ağına bağlı; tabloda olmayan servis kasaya giremez. Kilit static seal ile."""
import importlib.util
import json
import re

import pytest
import yaml

from hisar_core.config import INFRA_DIR

spec = importlib.util.spec_from_file_location("bao_admin", INFRA_DIR / "openbao" / "bao_admin.py")
bao_admin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bao_admin)

COMPOSE = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))


def test_each_service_reads_only_its_own_secret():
    settings, services = bao_admin.load_services()
    for name, spec_ in services.items():
        policy = bao_admin.render_policy(name, settings, spec_)
        assert f'path "{settings["mount"]}/data/{name}"' in policy and "*" not in policy.split("\n", 1)[1]
        paths = set(re.findall(r'path "([^"]+)"', policy))
        transit = {f"transit/{op}/{k}" for k in spec_.get("transit", []) for op in ("encrypt", "decrypt", "rewrap")}
        transit |= {f"transit/{op}/{k}" for k in spec_.get("transit_sign", []) for op in ("sign", "keys")}
        transit |= {f"transit/keys/{k}" for k in spec_.get("transit_public", [])}
        assert paths <= {f'{settings["mount"]}/data/{name}', f"database/static-creds/{name}"} | transit


def test_transit_keys_only_where_used():
    """F1.7: anahtar başına yalnızca kullanan süreçler; runs-key portal-api'de, api-secrets harness'te yok."""
    _, services = bao_admin.load_services()
    users = {k: sorted(n for n, s in services.items() if k in s.get("transit", [])) for k in
             bao_admin.transit_keys(services)}
    assert users == {"api-secrets": ["api-bridge", "portal-api"], "call-keys": ["guard-service", "portal-api"], "runs-key": ["agent-service", "runs-worker"],
                     "voice-batch": ["portal-api", "voice-service", "voice-worker"],
                     "webhook": ["portal-api", "webhook-worker"]}


def test_database_roles_follow_db_roles_toml():
    """SR: veritabanı kullanan her servisin db-roles.toml'da kalıcı kullanıcısı var (üyelikler orada, make
    db-module-roles); kasa yalnızca parolasını döndürür; uygulama adresinde kullanıcı yok."""
    from scripts.db_roles import service_role
    settings, services = bao_admin.load_services()
    processes = bao_admin.load_db_roles()
    assert settings["db_rotation_period"]
    for name, spec_ in services.items():
        env = spec_["env"]
        if "DATABASE_URL" not in env:                    # litellm-admin: veritabanı yok
            continue
        assert env["DATABASE_ROLE"] == name and "@" not in env["DATABASE_URL"]
        assert name in processes and bao_admin.db_user(name) == service_role(name)
        assert 'static-creds/' + name in bao_admin.render_policy(name, settings, spec_)


def test_service_identity_is_bound_to_the_vault_network():
    settings, services = bao_admin.load_services()
    net = COMPOSE["networks"]["vault"]["ipam"]["config"][0]["subnet"]
    assert settings["network"] == net and COMPOSE["networks"]["vault"]["internal"] is True
    args = bao_admin.role_args("rag-service", settings)
    assert f"secret_id_bound_cidrs={net}" in args and f"token_bound_cidrs={net}" in args
    assert "token_policies=svc-rag-service" in args


def test_services_in_vault_table_exist_in_compose():
    _, services = bao_admin.load_services()
    assert set(services) <= set(COMPOSE["services"])


def test_vault_uses_static_seal_and_keeps_key_out_of_data():
    hcl = (INFRA_DIR / "openbao" / "bao.hcl").read_text(encoding="utf-8")
    assert 'seal "static"' in hcl and "file:///openbao/seal/key" in hcl and 'audit "file"' in hcl
    assert 'log_format    = "json"' in hcl          # DZ1 B4: Alloy seviyeyi @level'dan okur
    svc = COMPOSE["services"]["openbao"]
    assert "baoseal:/openbao/seal:ro" in svc["volumes"] and "ports" not in svc
    assert set(svc["networks"]) == {"vault", "metrics", "vaultdb"} and svc["networks"]["vault"]["aliases"] == ["bao"]
    # vaultdb (F1.6): yalnızca kasa ve postgres, dışarı rota yok
    assert COMPOSE["networks"]["vaultdb"]["internal"] is True
    assert sorted(n for n, s in COMPOSE["services"].items() if "vaultdb" in (s.get("networks") or [])) == [
        "openbao", "postgres"]


def test_seal_escrow_round_trips_and_rejects_wrong_passphrase():
    key = bytes(range(32))
    escrow = bao_admin.seal_escrow(key, "dogru-parola-uzun-1")
    assert key.hex() not in str(escrow) and escrow["key_id"] == "hisar-seal-1"
    assert bao_admin.open_escrow(escrow, "dogru-parola-uzun-1") == key
    with pytest.raises(SystemExit, match="çözülemedi"):
        bao_admin.open_escrow(escrow, "yanlis-parola-uzun-1")


def test_restore_drill_uses_the_same_image_and_is_isolated():
    drill = yaml.safe_load((INFRA_DIR / "openbao" / "verify.compose.yml").read_text(encoding="utf-8"))
    assert drill["services"]["openbao"]["image"] == COMPOSE["services"]["openbao"]["image"]
    assert drill["networks"]["isolated"]["internal"] is True and "ports" not in drill["services"]["openbao"]


def _secret_names() -> set[str]:
    text = (INFRA_DIR / ".env.example").read_text(encoding="utf-8")
    names = {m.group(1) for m in re.finditer(r"^([A-Z][A-Z0-9_]*)=\S*degistir", text, re.M)}
    return names | {"SMTP_PASSWORD", "SYSTEM_INGEST_KEY"}


def _leaked(svc: dict) -> list[str]:
    secrets = _secret_names()
    return [k for k, v in svc.get("environment", {}).items() if set(re.findall(r"\$\{([A-Z0-9_]+)", str(v))) & secrets]


def test_app_services_get_secrets_only_from_the_vault():
    """F1.4: uygulama servislerine compose sır vermez; kasa kimliği, `bao` adresi ve vault ağı kimliği tutan
    konteynere bağlıdır (servisin kendisi ya da DZ3 C8 kasa okuyucu yan konteyneri)."""
    _, services = bao_admin.load_services()
    for name, spec_ in services.items():
        holder = COMPOSE["services"][spec_.get("reader", name)]
        assert not _leaked(COMPOSE["services"][name]), f"{name}: compose sır veriyor {_leaked(COMPOSE['services'][name])}"
        env = holder["environment"]
        assert env["BAO_SERVICE"] == name and env["BAO_ADDR"] == "http://bao:8200"
        assert {"source": f"approle-{name}", "target": "approle"} in holder["secrets"]
        assert "vault" in holder["networks"] and "openbao" in holder["depends_on"]
        assert COMPOSE["secrets"][f"approle-{name}"]["file"] == f"./secrets/approle/{name}.json"


SECRETS_DIR = "/run/hisar-secrets"


def _volume_at(svc: dict, target: str) -> tuple[str, str]:
    source, mounted, *mode = next(v for v in svc["volumes"] if v.split(":")[1] == target).split(":")
    assert mounted == target
    return source, (mode or ["rw"])[0]


def test_reader_sidecar_holds_the_identity_and_shares_secrets_through_tmpfs():
    """DZ3 C8 (c1): kasaya kendisi erişmeyen servisin (voice-agent, watermark) sırları yan konteynerden. Yan konteyner
    backend imajıyla `hisar_core.vault_files` koşar, yalnızca vault ağında; birim tmpfs (diskte sır yok), yan
    konteynerde yazılabilir, serviste salt okunur. Sağlık = `ready` dosyası; servis sağlıklı yan konteyneri bekler,
    ikisi de yeniden başlatma politikalı. Servis kasaya erişmez; her kasa alanını `<ALAN>_FILE`'dan okur."""
    _, services = bao_admin.load_services()
    readers = {name: spec_["reader"] for name, spec_ in services.items() if "reader" in spec_}
    assert readers == {"voice-agent": "secrets-voice-agent", "watermark": "secrets-watermark",
                       "asterisk": "secrets-asterisk"}
    for name, reader in readers.items():
        svc, side = COMPOSE["services"][name], COMPOSE["services"][reader]
        assert side["image"] == COMPOSE["services"]["portal-api"]["image"]
        assert side["command"] == ["python", "-m", "hisar_core.vault_files", SECRETS_DIR]
        assert side["networks"] == ["vault"] and "ports" not in side
        assert side["healthcheck"]["test"] == ["CMD", "test", "-f", f"{SECRETS_DIR}/ready"]
        assert side["restart"] == svc["restart"] == "unless-stopped" and side["read_only"] is True
        volume, mode = _volume_at(side, SECRETS_DIR)
        assert mode == "rw" and _volume_at(svc, SECRETS_DIR) == (volume, "ro")
        assert COMPOSE["volumes"][volume]["driver_opts"]["type"] == "tmpfs"
        assert svc["depends_on"][reader] == {"condition": "service_healthy"}
        assert "vault" not in svc["networks"] and "secrets" not in svc
        assert not {k for k in svc.get("environment", {}) if k.startswith("BAO_")}
        fields = set(services[name]["env"])
        if name == "asterisk":                    # ortam okumaz: alanlar yapılandırmada #include (aşağıdaki test)
            assert "environment" not in svc
            continue
        assert {k: v for k, v in svc["environment"].items() if k.endswith("_FILE")} == {
            f"{f}_FILE": f"{SECRETS_DIR}/{f}" for f in fields}
        assert not fields & set(svc["environment"]), name
    holders = {n for n, s in COMPOSE["services"].items() if s.get("command", [])[2:3] == ["hisar_core.vault_files"]}
    assert holders == set(readers.values())


def test_secret_templates_render_from_env_example():
    _, services = bao_admin.load_services()
    names, optional = bao_admin.load_shared()
    example = bao_admin.read_env(INFRA_DIR / ".env.example") | {n: "kasadan" for n in [*names, *optional]}
    for name, spec in services.items():
        rendered = bao_admin.render_env(spec.get("env", {}), example)
        assert "${" not in json.dumps(rendered), name
        assert "DATABASE_URL" in rendered or name == "litellm-admin" or "reader" in spec, name   # veritabanı yok


def test_render_env_rejects_missing_and_skips_empty():
    assert bao_admin.render_env({"A": "x-${B}", "C": "${D:-}"}, {"B": "1"}) == {"A": "x-1"}
    with pytest.raises(SystemExit, match="A için .env'de B yok"):
        bao_admin.render_env({"A": "${B}"}, {})


def test_internal_tokens_are_per_caller_callee_pair():
    """SG F1.4: aynı çağrılanın çağıranları aynı `.env` sırrını paylaşmaz; çağrılan her çağıranın belirtecini tutar."""
    _, services = bao_admin.load_services()
    for field, callee in (("RAG_SERVICE_TOKEN", "rag-service"), ("SANDBOX_SERVICE_TOKEN", None),
                          ("WATERMARK_TOKEN", None), ("GUARD_SERVICE_TOKEN", "guard-service"),
                          ("DOCGEN_SERVICE_TOKEN", "docgen-service")):
        sources = [s["env"][field] for s in services.values() if field in s.get("env", {})]
        assert len(sources) >= 2 and len(set(sources)) == len(sources), field
        if callee:
            held = set(services[callee]["env"].values())
            assert set(sources) <= held, field
    portal, bridge = services["portal-api"]["env"], services["api-bridge"]["env"]
    assert portal["API_BRIDGE_TOKEN"] == bridge["API_BRIDGE_TOKEN_PORTAL"] != portal["API_BRIDGE_SECRET"]


def test_secrets_writer_writes_but_cannot_read_service_secrets():
    """Yazıcı servis sırlarını yazar ama okuyamaz; yalnızca uygulama sırlarını (shared) okur (eksik olanı üretmek için)."""
    policy = bao_admin.WRITER_POLICY.replace("@MOUNT@", "hisar")
    service_part = policy.split('path "hisar/data/shared"')[0]
    assert '["create", "update"]' in service_part and '"read"' not in service_part
    assert bao_admin.WRITER in bao_admin.LOCAL_ROLES


def test_db_roles_file_matches_code():
    """SG F1.5: süreç → modül kümesi koddan türetilir; dosya elle yazılmaz (python -m scripts.db_roles toml)."""
    from scripts.db_roles import ROLES_FILE, derive, render_toml
    assert ROLES_FILE.read_text(encoding="utf-8") == render_toml(derive()), "python -m scripts.db_roles toml"


def test_ops_api_derivation_walks_its_cli_entry():
    """SON P2: ops-api'nin aracı (`apps.ops_api.cli`) web süreciyle aynı kullanıcıda koşar; türetme ikisini de yürür
    (birleşim kuralı aşağıdaki testte)."""
    from scripts.db_roles import ENTRIES
    assert {"apps.ops_api.main", "apps.ops_api.cli"} <= set(ENTRIES["ops-api"])


def test_process_modules_are_the_union_of_its_entries():
    """Sürecin rolü bütün giriş noktalarından ulaşılan modülleri kapsar (ops-api web süreci + araç deseni)."""
    from scripts.db_roles import derive, modules_of, reachable
    from tests.test_modules import table_owners
    owners = table_owners()
    first, second = (modules_of(reachable(e), owners) for e in ("apps.ops_api.main", "apps.portal_api.main"))
    assert second - first                                 # ikinci giriş ilkinde olmayan modül getirir
    union = derive({"x": ("apps.ops_api.main", "apps.portal_api.main")})["x"]
    assert union == sorted(first | second)


def test_app_secrets_live_only_in_the_vault_and_are_never_regenerated():
    """TL 2026-11-17: uygulama sırları .env.example'da yok; eksik olan bir kez üretilir (ilk geçişte .env'deki değer
    alınır), var olan değere dokunulmaz."""
    names, optional = bao_admin.load_shared()
    example = bao_admin.read_env(INFRA_DIR / ".env.example")
    assert not set(example) & {*names, *optional}
    seeded, added = bao_admin.seed_shared({}, ["A", "B"], {"A": "env-degeri", "B": "degistir"})
    assert seeded["A"] == "env-degeri" and len(seeded["B"]) == 64 and added == ["A", "B"]
    again, added = bao_admin.seed_shared(seeded, ["A", "B"], {"A": "baska"})
    assert again == seeded and added == []
    assert '"read", "create", "update"' in bao_admin.WRITER_POLICY.split("data/shared")[1]


def test_master_key_only_in_litellm_admin_and_ops():
    """SG F1.8: LiteLLM ana anahtarı yalnızca litellm-admin ve ops-api'de; portal-api geçide kendi belirteciyle."""
    from apps.shared.config import PortalSettings
    _, services = bao_admin.load_services()
    holders = sorted(n for n, s in services.items() if "LITELLM_MASTER_KEY" in s.get("env", {}))
    assert holders == ["litellm-admin", "ops-api"]
    assert "litellm_master_key" not in PortalSettings.model_fields
    assert services["portal-api"]["env"]["LITELLM_ADMIN_TOKEN"] == "${LITELLM_ADMIN_TOKEN_PORTAL}"


def test_rotation_previous_goes_only_to_the_callee():
    """SG F2 P2: önceki değer yalnızca belirteci kendi adıyla tutan çağrılana yazılır; çağırana yalnızca yenisi."""
    values = {"RAG_TOKEN_PORTAL": "yeni", "RAG_TOKEN_PORTAL_PREVIOUS": "eski"}
    callee = {"RAG_TOKEN_PORTAL": "${RAG_TOKEN_PORTAL}"}
    caller = {"RAG_SERVICE_TOKEN": "${RAG_TOKEN_PORTAL}"}
    assert bao_admin.with_previous(callee, values, bao_admin.render_env(callee, values)) == {
        "RAG_TOKEN_PORTAL": "yeni", "RAG_TOKEN_PORTAL_PREVIOUS": "eski"}
    assert bao_admin.with_previous(caller, values, bao_admin.render_env(caller, values)) == {
        "RAG_SERVICE_TOKEN": "yeni"}
    del values["RAG_TOKEN_PORTAL_PREVIOUS"]
    assert "RAG_TOKEN_PORTAL_PREVIOUS" not in bao_admin.with_previous(callee, values, {"RAG_TOKEN_PORTAL": "yeni"})


def test_guard_gateway_secret_previous_reaches_guard_service_only():
    """KS: geçit sırrı `.env`'de (LiteLLM okur); döndürmede önceki değer yalnızca guard-service'e gider ve ayarı onu
    okur (LiteLLM güncel değeri taşır; sıra docs/18)."""
    from apps.guard_service.config import GuardSettings
    _, services = bao_admin.load_services()
    values = {**bao_admin.read_env(INFRA_DIR / ".env.example"), "GUARD_GATEWAY_SECRET": "yeni",
              "GUARD_GATEWAY_SECRET_PREVIOUS": "eski"}
    names, optional = bao_admin.load_shared()
    values |= {n: "kasadan" for n in [*names, *optional]}
    for name, spec in services.items():
        env = spec.get("env", {})
        out = bao_admin.with_previous(env, values, bao_admin.render_env(env, values))
        assert ("GUARD_GATEWAY_SECRET_PREVIOUS" in out) == (name == "guard-service"), name
    assert "guard_gateway_secret_previous" in GuardSettings.model_fields


def test_callee_settings_have_previous_fields_for_every_rotatable_token():
    """Kasa `<AD>_PREVIOUS` yazdığında çağrılanın ayarı onu okur (alan yoksa sessizce yok sayılırdı)."""
    from apps.api_bridge.config import BridgeSettings
    from apps.docgen_service.config import DocgenSettings
    from apps.guard_service.config import GuardSettings
    from apps.litellm_admin.config import AdminGateSettings
    from apps.rag_service.config import RagSettings
    _, services = bao_admin.load_services()
    names, _ = bao_admin.load_shared()
    settings = {"rag-service": RagSettings, "api-bridge": BridgeSettings, "litellm-admin": AdminGateSettings,
                "guard-service": GuardSettings, "docgen-service": DocgenSettings}
    for service, spec in services.items():
        for field, template in spec.get("env", {}).items():
            if field in names and "_TOKEN_" in field and template == f"${{{field}}}":
                assert f"{field.lower()}_previous" in settings[service].model_fields, (service, field)


def test_live_tests_identity_is_local_only_and_reads_one_path():
    """Canlı testler (make test-live): yalnızca `.env`'de açıkça HISAR_ENV=local ise kurulur; tek yetkisi portal-api'nin
    veritabanı kullanıcısının parolası (RLS'e tabi) ve kendi belirtecini iptal etmek; belirteç en çok 1 saat."""
    assert bao_admin.wants_live_tests({"HISAR_ENV": "local"})
    assert not any(bao_admin.wants_live_tests(env) for env in ({}, {"HISAR_ENV": "prod"}, {"HISAR_ENV": "staging"}))
    paths = re.findall(r'^path "([^"]+)"', bao_admin.LIVE_TESTS_POLICY, re.M)
    assert paths == ["database/static-creds/portal-api", "auth/token/revoke-self"]
    assert bao_admin.LIVE_TESTS_POLICY.count('"read"') == 1 and bao_admin.LIVE_TESTS_TTL == "1h"
    assert bao_admin.LIVE_TESTS in bao_admin.LOCAL_ROLES      # sunucuda varsa bootstrap silmeye kalkmaz


def test_legacy_secretbox_keys_left_the_vault_config():
    """Şifreleme kasada transit (F1.7): eski SecretBox anahtarları ve okunmayan KC_ADMIN_CLIENT_SECRET kasaya
    yazılmaz; env-prune `.env`'deki kopyalarını siler."""
    legacy = {"API_SECRETS_KEY", "RUNS_KEY_SECRET", "VOICE_BATCH_KEY_SECRET", "KC_ADMIN_CLIENT_SECRET"}
    names, optional = bao_admin.load_shared()
    _, services = bao_admin.load_services()
    assert not legacy & {*names, *optional}
    for name, spec in services.items():
        assert not legacy & set(spec.get("env", {})), name
    assert legacy <= set(bao_admin.LEGACY_ENV)



def test_asterisk_reads_every_vault_field_from_the_reader_volume_and_nothing_else():
    """TEL (T5): Asterisk'in her kasa alanı yapılandırmada tam olarak bir kez, yan konteynerin salt okunur biriminden
    (`/run/hisar-secrets/<ALAN>`) okunur; birim dışından dosya okunmaz, `#exec` yok, yapılandırmada sır yok."""
    _, services = bao_admin.load_services()
    fields = set(services["asterisk"]["env"])
    conf = "\n".join(p.read_text(encoding="utf-8") for p in sorted((INFRA_DIR / "asterisk" / "config").glob("*.conf")))
    used = re.findall(rf"{SECRETS_DIR}/([A-Z_]+)", conf)
    assert sorted(used) == sorted(fields)
    assert not re.findall(r"^\s*#include\s+(?!/run/hisar-secrets/)", conf, re.M)
    assert not re.search(r"^\s*#exec", conf, re.M) and re.search(r"^execincludes\s*=\s*no", conf, re.M)
    assert not re.search(r"^\s*(password|secret)\s*=", conf, re.M)
    for field in ("ACL_PERMIT", "TRANSPORT_ADDRESS"):     # sır değil ama tek kaynak .env: varsayılanı kapalı / yerel
        assert ":-" in services["asterisk"]["env"][field]


def test_telephony_secrets_are_generated_by_the_vault_and_shared_with_voice_agent():
    """T5: softphone ve telefon yolu parolaları kasanın ürettiği 32 bayt uygulama sırrı; voice-agent ile Asterisk aynı
    telefon yolu parolasını okur; TLS anahtarı isteğe bağlı (make telephony-tls), yoksa alan yazılmaz."""
    names, optional = bao_admin.load_shared()
    assert {"TELEPHONY_SOFTPHONE_PASSWORD", "TELEPHONY_WS_PASSWORD"} <= set(names)
    assert {"TELEPHONY_TLS_CERT", "TELEPHONY_TLS_KEY"} <= set(optional)
    _, services = bao_admin.load_services()
    assert services["voice-agent"]["env"]["TELEPHONY_WS_PASSWORD"] == "${TELEPHONY_WS_PASSWORD}"
    env = services["asterisk"]["env"]
    assert "password = ${TELEPHONY_WS_PASSWORD}" in env["WEBSOCKET_AUTH"]
    assert "password = ${TELEPHONY_SOFTPHONE_PASSWORD}" in env["PJSIP_ACCOUNTS"]
    rendered = bao_admin.render_env(env, {"TELEPHONY_SOFTPHONE_PASSWORD": "a", "TELEPHONY_WS_PASSWORD": "b"})
    assert "TLS_CERT" not in rendered and "TLS_KEY" not in rendered
    assert rendered["ACL_PERMIT"] == "permit = 127.0.0.1/32"


def test_web_search_secrets_reach_only_their_processes():
    """WA (ADR-107): platformun Brave anahtarı yalnızca agent-service ve runs-worker'da (`.env` tohumu, boşsa yazılmaz);
    guard-service maskeleme ucunun belirteçleri kasanın ürettiği uygulama sırları, çift başına ayrı (security teslim
    notu): çağıran `GUARD_SERVICE_TOKEN` alanında yalnızca kendisininkini, guard-service ikisini ayrı alanda (+ önceki)
    tutar ve ayarı okur."""
    from apps.agent_service.config import AgentSettings
    from apps.guard_service.config import GuardSettings
    _, services = bao_admin.load_services()
    names, _ = bao_admin.load_shared()
    holders = sorted(n for n, s in services.items() if any("BRAVE_API_KEY" in v for v in s.get("env", {}).values()))
    assert holders == ["agent-service", "runs-worker"]
    for name in holders:
        assert services[name]["env"]["BRAVE_API_KEY"] == "${BRAVE_API_KEY:-}"
    assert "BRAVE_API_KEY" not in names and {"GUARD_TOKEN_AGENT", "GUARD_TOKEN_RUNS"} <= set(names)
    assert services["agent-service"]["env"]["GUARD_SERVICE_TOKEN"] == "${GUARD_TOKEN_AGENT}"
    assert services["runs-worker"]["env"]["GUARD_SERVICE_TOKEN"] == "${GUARD_TOKEN_RUNS}"
    guard = services["guard-service"]["env"]
    assert guard["GUARD_TOKEN_AGENT"] == "${GUARD_TOKEN_AGENT}" and guard["GUARD_TOKEN_RUNS"] == "${GUARD_TOKEN_RUNS}"
    users = {n for n, s in services.items() for v in s.get("env", {}).values()
             if "${GUARD_TOKEN_AGENT}" in v or "${GUARD_TOKEN_RUNS}" in v}
    assert users == {"agent-service", "runs-worker", "guard-service"}
    assert {"brave_api_key", "guard_service_token"} <= set(AgentSettings.model_fields)
    assert {"guard_token_agent", "guard_token_runs"} <= set(GuardSettings.model_fields)
    seeded, _ = bao_admin.seed_shared({}, ["GUARD_TOKEN_AGENT", "GUARD_TOKEN_RUNS"], {})
    assert seeded["GUARD_TOKEN_AGENT"] != seeded["GUARD_TOKEN_RUNS"]
    rendered = bao_admin.render_env(services["agent-service"]["env"],
                                    {**bao_admin.read_env(INFRA_DIR / ".env.example"), **seeded,
                                     **{n: "kasadan" for n in names if n not in seeded}})
    assert "BRAVE_API_KEY" not in rendered                  # örnekte boş: kasaya yazılmaz


def test_docgen_secrets_and_signing_keys_are_per_caller():
    """SM (ADR-108, security koşul 5): docgen-service iş belirteci çağıran başına ayrı kasa anahtarıyla imzalanır —
    portal-api `docgen-portal`, agent-service `docgen-agent`, runs-worker `docgen-runs`; başka süreç imzalayamaz.
    Servis belirteçleri kasanın ürettiği uygulama sırları (`.env`'de yok), çağıran yalnızca kendisininkini tutar."""
    from modules.docgen.contract import DOCGEN_TOKEN_SIGNERS
    _, services = bao_admin.load_services()
    signers = {key: sorted(n for n, s in services.items() if key in s.get("transit_sign", []))
               for key in DOCGEN_TOKEN_SIGNERS.values()}
    assert signers == {key: [caller] for caller, key in DOCGEN_TOKEN_SIGNERS.items()}
    readers = {n for n, s in services.items() if set(DOCGEN_TOKEN_SIGNERS.values()) & set(s.get("transit_public", []))}
    assert readers == {"docgen-service"}
    assert services["docgen-service"]["transit_public"] == list(DOCGEN_TOKEN_SIGNERS.values())
    assert not services["docgen-service"].get("transit_sign") and not services["docgen-service"].get("transit")
    assert {bao_admin.sign_key_types()[k] for k in DOCGEN_TOKEN_SIGNERS.values()} == {"rsa-2048"}   # JWKS (RS256)
    names, _ = bao_admin.load_shared()
    tokens = {"portal-api": "DOCGEN_TOKEN_PORTAL", "agent-service": "DOCGEN_TOKEN_AGENT", "runs-worker": "DOCGEN_TOKEN_RUNS"}
    assert set(tokens.values()) <= set(names)
    for caller, token in tokens.items():
        assert services[caller]["env"]["DOCGEN_SERVICE_TOKEN"] == f"${{{token}}}", caller
    holders = {n for n, s in services.items() for v in s.get("env", {}).values()
               if any(f"${{{tok}}}" in v for tok in tokens.values())}
    assert holders == {*tokens, "docgen-service"}
    docgen = services["docgen-service"]["env"]
    assert {docgen[t] for t in tokens.values()} == {f"${{{t}}}" for t in tokens.values()}
    assert docgen["DATABASE_ROLE"] == "docgen-service"
    assert docgen["DOCGEN_STORE_SECRET"] == "${OBJECTSTORE_DOCGEN_SECRET}"
    assert not {k for k in docgen if k.startswith(("LITELLM", "REDIS", "KC_", "VLLM", "BRAVE"))}
    seeded, _ = bao_admin.seed_shared({}, list(tokens.values()), {})
    assert len(set(seeded.values())) == 3


def test_conversation_image_secrets_reach_only_their_processes():
    """GR (K8, security koşul 7): sohbet resmi deposunun iki sırrı yalnızca adla, süreç başına: portal-api
    `portal-images` (yaz / sil), agent-service ve runs-worker `agent-images` (oku); ikisi de `IMAGES_STORE_SECRET`
    alanında. Sandbox sırlarından bağımsız (sandbox kapalı kurulumda da), kasanın ürettiği uygulama sırrı değil
    (`.env`, nesne deposu kullanıcısıyla aynı değer); ingest süpürücüsü kendi `ingest` kullanıcısıyla, yeni sır yok."""
    _, services = bao_admin.load_services()
    names, optional = bao_admin.load_shared()
    holders = {(n, field): v for n, s in services.items() for field, v in s.get("env", {}).items()
               if "IMAGES_SECRET" in v or field == "IMAGES_STORE_SECRET"}
    assert holders == {("portal-api", "IMAGES_STORE_SECRET"): "${OBJECTSTORE_PORTAL_IMAGES_SECRET}",
                       ("agent-service", "IMAGES_STORE_SECRET"): "${OBJECTSTORE_AGENT_IMAGES_SECRET}",
                       ("runs-worker", "IMAGES_STORE_SECRET"): "${OBJECTSTORE_AGENT_IMAGES_SECRET}"}
    example = bao_admin.read_env(INFRA_DIR / ".env.example")
    for secret in ("OBJECTSTORE_PORTAL_IMAGES_SECRET", "OBJECTSTORE_AGENT_IMAGES_SECRET"):
        assert example[secret] == "degistir" and secret not in {*names, *optional}
    assert "IMAGES_STORE_SECRET" not in services["ingest-worker"]["env"]
