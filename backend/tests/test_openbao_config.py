"""SG F1 (ADR-091): kasa politikaları services.toml'dan üretilir; her servis yalnızca kendi KV sırrını okur, AppRole
kimliği ve belirteci uygulama ağına bağlı; tabloda olmayan servis kasaya giremez. Kilit static seal ile."""
import importlib.util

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
        assert policy.count("path ") == 1 and f'path "{settings["mount"]}/data/{name}"' in policy
        assert '["read"]' in policy and "*" not in policy.split("\n", 1)[1]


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
    svc = COMPOSE["services"]["openbao"]
    assert "baoseal:/openbao/seal:ro" in svc["volumes"] and "ports" not in svc
    assert set(svc["networks"]) == {"vault", "metrics"}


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
