"""Yerel test operatörü ve TOTP kodu (infra/totp_code.py, `make kc-operator-test`; BK adım 21, docs/18 › Yerel test
operatörü): RFC 6238 ek B vektörleri ve pencere sınırı, yalnızca yerel yığın (iki koşul), tohum ve parola ekrana
basılmaz. Keycloak ve pano sahte süreçle (`COMPOSE`, `pbcopy`) — süreç sınırı, iç fonksiyon değil."""
import importlib.util
import json
import stat

import pytest

from hisar_core.config import INFRA_DIR

spec = importlib.util.spec_from_file_location("totp_code", INFRA_DIR / "totp_code.py")
totp_code = importlib.util.module_from_spec(spec)
spec.loader.exec_module(totp_code)

RFC_KEY = b"12345678901234567890"                    # RFC 6238 ek B, SHA-1 tohumu
RFC_SHA1 = [(59, "94287082"), (1111111109, "07081804"), (1111111111, "14050471"), (1234567890, "89005924"),
            (2000000000, "69279037"), (20000000000, "65353130")]


@pytest.mark.parametrize(("at", "expected"), RFC_SHA1)
def test_rfc6238_appendix_b_sha1(at, expected):
    assert totp_code.totp(RFC_KEY, at, digits=8) == expected


@pytest.mark.parametrize(("at", "expected"), RFC_SHA1)
def test_six_digit_mode_is_the_same_hmac_truncated(at, expected):
    assert totp_code.totp(RFC_KEY, at) == expected[-6:]


def test_window_boundary():
    edge = 1111111110                                # 30'un katı: yeni pencere başlar
    assert totp_code.totp(RFC_KEY, edge) == totp_code.totp(RFC_KEY, edge + 29.9)
    assert totp_code.totp(RFC_KEY, edge - 0.1) != totp_code.totp(RFC_KEY, edge)
    assert (totp_code.remaining(edge - 1), totp_code.remaining(edge)) == (1, 30)


@pytest.mark.parametrize("url", ["http://localhost:8180", "http://127.0.0.1:8180", "https://localhost"])
def test_local_stack_is_accepted(url):
    assert totp_code.refusal("local", url) is None


@pytest.mark.parametrize(("env", "url"), [
    ("prod", "http://localhost:8180"),               # (1) sağlanmıyor
    ("test", "http://localhost:8180"),
    ("", "http://localhost:8180"),
    ("local", "http://keycloak:8080"),               # compose iç adı: sunucuda da aynı
    ("local", "https://giris.example.com"),          # (2) sağlanmıyor
    ("local", "http://localhost.example.com"),
    ("local", "localhost:8180"),                     # şemasız: ana makine çözülemez, ret
    ("local", ""),
])
def test_either_condition_failing_refuses(env, url):
    assert totp_code.refusal(env, url)


def test_otp_credential_matches_realm_policy():
    realm = json.loads((INFRA_DIR / "keycloak/realm-hisar-ops.json").read_text(encoding="utf-8"))
    user = totp_code.import_body("p", "s")["users"][0]
    otp = next(c for c in user["credentials"] if c["type"] == "otp")
    data = json.loads(otp["credentialData"])
    assert (data["subType"], data["digits"], data["period"], data["algorithm"]) == (
        realm["otpPolicyType"], realm["otpPolicyDigits"], realm["otpPolicyPeriod"], realm["otpPolicyAlgorithm"])
    assert json.loads(otp["secretData"]) == {"value": "s"}
    assert user["requiredActions"] == []             # CONFIGURE_TOTP ekranı yok: tohum zaten kurulu
    assert set(user["realmRoles"]) <= {r["name"] for r in realm["roles"]["realm"]}


def test_write_env_replaces_keys_keeps_the_rest(tmp_path):
    env = tmp_path / ".env"
    env.write_text("A=1\nKC_OPERATOR_TEST_PASSWORD=old\n# yorum\n", encoding="utf-8")
    env.chmod(0o644)
    totp_code.write_env(env, {"KC_OPERATOR_TEST_PASSWORD": "new", "KC_OPERATOR_TEST_TOTP_SECRET": "seed"})
    lines = env.read_text(encoding="utf-8").splitlines()
    assert lines[:2] == ["A=1", "# yorum"]
    assert totp_code.env_value(env, "KC_OPERATOR_TEST_PASSWORD") == "new"
    assert lines.count("KC_OPERATOR_TEST_PASSWORD=new") == 1
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    assert [p.name for p in tmp_path.iterdir()] == [".env"]     # geçici dosya kalmaz


def test_write_env_failure_leaves_env_untouched(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("A=1\n", encoding="utf-8")

    def refuse(*_args):
        raise OSError("disk dolu")

    monkeypatch.setattr(totp_code.os, "replace", refuse)
    with pytest.raises(OSError):
        totp_code.write_env(env, {"KC_OPERATOR_TEST_PASSWORD": "new"})
    assert env.read_text(encoding="utf-8") == "A=1\n"
    assert [p.name for p in tmp_path.iterdir()] == [".env"]


def _fake_compose(tmp_path, monkeypatch, hisar_env: str, kc_hostname: str, import_exit: int = 0):
    """`docker compose exec -T keycloak bash -c <betik>` yerine: ortam sorusuna yanıt, içe aktarma gövdesini kaydeder.
    `import_exit` ≠ 0: kcadm hatası gibi gövdeyi stderr'e yazar ve o kodla çıkar."""
    received = tmp_path / "import.json"
    fake = tmp_path / "compose"
    on_import = f"tee '{received}' >&2; exit {import_exit}" if import_exit else f"cat > '{received}'"
    fake.write_text(f"""#!/bin/sh
case "$6" in
  *KC_HOSTNAME*) printf '%s\\n%s\\n' '{hisar_env}' '{kc_hostname}' ;;
  *partialImport*) {on_import} ;;
  *) exit 9 ;;
esac
""", encoding="utf-8")
    fake.chmod(0o700)
    monkeypatch.setenv("COMPOSE", str(fake))
    monkeypatch.setattr(totp_code, "ENV_FILE", tmp_path / ".env")
    return received


def test_provision_refuses_without_touching_keycloak_or_env(tmp_path, monkeypatch, capsys):
    received = _fake_compose(tmp_path, monkeypatch, "prod", "http://localhost:8180")
    assert totp_code.main(["totp_code.py", "provision"]) == totp_code.REFUSED
    assert not received.exists()
    assert not (tmp_path / ".env").exists()
    assert "RET" in capsys.readouterr().err


def test_provision_imports_and_writes_env_without_printing(tmp_path, monkeypatch, capsys):
    received = _fake_compose(tmp_path, monkeypatch, "local", "http://localhost:8180")
    assert totp_code.main(["totp_code.py", "provision"]) == 0
    env = tmp_path / ".env"
    password = totp_code.env_value(env, "KC_OPERATOR_TEST_PASSWORD")
    seed = totp_code.env_value(env, "KC_OPERATOR_TEST_TOTP_SECRET")
    user = json.loads(received.read_text(encoding="utf-8"))["users"][0]
    assert {c["type"]: c.get("value") or json.loads(c["secretData"])["value"] for c in user["credentials"]} == {
        "password": password, "otp": seed}
    out = capsys.readouterr()
    assert password and seed
    assert password not in out.out + out.err and seed not in out.out + out.err


def test_failed_import_writes_nothing_and_prints_no_credentials(tmp_path, monkeypatch, capsys):
    received = _fake_compose(tmp_path, monkeypatch, "local", "http://localhost:8180", import_exit=1)
    assert totp_code.main(["totp_code.py", "provision"]) == 1
    assert not (tmp_path / ".env").exists()
    user = json.loads(received.read_text(encoding="utf-8"))["users"][0]
    secrets_sent = [c.get("value") or json.loads(c["secretData"])["value"] for c in user["credentials"]]
    out = capsys.readouterr()
    assert all(v and v not in out.out + out.err for v in secrets_sent)


def test_each_run_regenerates_credentials(tmp_path, monkeypatch):
    _fake_compose(tmp_path, monkeypatch, "local", "http://127.0.0.1:8180")
    seeds = set()
    for _ in range(2):
        assert totp_code.main(["totp_code.py", "provision"]) == 0
        seeds.add(totp_code.env_value(tmp_path / ".env", "KC_OPERATOR_TEST_TOTP_SECRET"))
    assert len(seeds) == 2


@pytest.fixture
def clipboard(tmp_path, monkeypatch):
    """Sahte pbcopy: panoya gideni dosyaya yazar."""
    clip = tmp_path / "clip"
    pbcopy = tmp_path / "bin" / "pbcopy"
    pbcopy.parent.mkdir()
    pbcopy.write_text(f"#!/bin/sh\ncat > '{clip}'\n", encoding="utf-8")
    pbcopy.chmod(0o700)
    monkeypatch.setenv("PATH", f"{pbcopy.parent}:/usr/bin:/bin")
    env = tmp_path / "infra" / ".env"
    env.parent.mkdir()
    monkeypatch.setattr(totp_code, "ENV_FILE", env)
    return clip


def test_copy_password_goes_to_clipboard_not_screen(clipboard, capsys):
    totp_code.write_env(totp_code.ENV_FILE, {"KC_OPERATOR_TEST_PASSWORD": "parola-ekranda-yok-123"})
    assert totp_code.main(["totp_code.py", "copy", "password"]) == 0
    assert clipboard.read_text() == "parola-ekranda-yok-123"
    out = capsys.readouterr()
    assert "parola-ekranda-yok-123" not in out.out + out.err


def test_copy_code_goes_to_clipboard_not_screen(clipboard, capsys):
    totp_code.write_env(totp_code.ENV_FILE, {"KC_OPERATOR_TEST_TOTP_SECRET": "ABCdef1234567890ghij"})
    assert totp_code.main(["totp_code.py", "copy", "code"]) == 0
    code = clipboard.read_text()
    assert len(code) == totp_code.DIGITS and code.isdigit()
    out = capsys.readouterr()
    assert code not in out.out + out.err


def test_copy_without_test_operator_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(totp_code, "ENV_FILE", tmp_path / ".env")
    assert totp_code.main(["totp_code.py", "copy", "password"]) == 1
