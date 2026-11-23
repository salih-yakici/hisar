"""OIDC giriş akışının saf parçaları: PKCE, durum, güvenli yönlendirme."""
import base64
import hashlib
import secrets
from dataclasses import dataclass, field

DEFAULT_NEXT = "/"


@dataclass(frozen=True)
class LoginState:
    """Tarayıcı Keycloak'tayken sunucuda bekleyen giriş bağlamı (tek kullanımlık)."""

    oidc_state: str          # OIDC `state` parametresi (tek kullanımlık, tahmin edilemez)
    nonce: str
    code_verifier: str
    next_path: str
    realm: str = ""          # girişin başladığı Keycloak realm'i (YT1: kurum başına realm); boş = başvuru realm'i

    @classmethod
    def new(cls, next_path: str | None, realm: str = "") -> "LoginState":
        return cls(
            oidc_state=secrets.token_urlsafe(32),
            nonce=secrets.token_urlsafe(32),
            code_verifier=secrets.token_urlsafe(64),
            next_path=safe_next(next_path),
            realm=realm,
        )

    @property
    def code_challenge(self) -> str:
        digest = hashlib.sha256(self.code_verifier.encode()).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


@dataclass(frozen=True)
class IdentityClaims:
    """Doğrulanmış ID token'dan bize gereken alanlar."""

    subject: str
    email: str
    email_verified: bool
    idp_session_id: str | None = None    # Keycloak `sid`: arka kanal çıkışında eşleşme (Z2)
    id_token: str = ""                   # çıkışta id_token_hint (Z3); tarayıcıya verilmez
    roles: tuple[str, ...] = ()          # realm rolleri (operatör konsolu: platform-operator, ADR-029)
    amr: tuple[str, ...] = ()            # kimlik doğrulama yöntemleri (pwd, otp …): ikinci etken denetimi
    # Kurum SSO'su (ADR-034): Keycloak'ın oturum notu — dış sağlayıcı yazamaz; yalnızca bu güvenilir
    idp_alias: str | None = None
    # Kurum realm'i (YT1, ADR-092): realm'in sabit kurum iddiası ve hisar-portal izin rolleri (bileşiklerden açılmış)
    realm: str = ""
    tenant_id: str | None = None
    permissions: tuple[str, ...] = ()
    # Kurum realm'inin grupları (YT2 K1): `groups` talebi; None = talep yok (izdüşüm yazılmaz)
    groups: tuple[str, ...] | None = None
    # Kurum realm'inde yenileme belirteci: kurum belirteci bundan alınır (SG F2); oturumda kasayla şifreli
    refresh_token: str = ""


@dataclass(frozen=True)
class SessionToken:
    """Yenilemeyle alınan erişim belirteci (SG F2 §10): iç servislere kurum belirteci olarak gider; izinler oturuma."""

    access_token: str = field(repr=False)
    ttl_s: int
    refresh_token: str = field(repr=False)
    permissions: tuple[str, ...]


@dataclass(frozen=True)
class LogoutClaims:
    """Doğrulanmış arka kanal çıkış token'ı (OIDC Back-Channel Logout)."""

    subject: str | None
    idp_session_id: str | None


def safe_next(path: str | None) -> str:
    """Yalnızca göreli yol: açık yönlendirme yok (docs/03)."""
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return DEFAULT_NEXT
    # kontrol karakterleri (Ö8)
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in path) or "://" in path:  # noqa: PLR2004 DZ2 taban (ADR-094)
        return DEFAULT_NEXT
    return path
