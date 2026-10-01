"""OIDC giriş akışının saf parçaları: PKCE, durum, güvenli yönlendirme."""
import base64
import hashlib
import secrets
from dataclasses import dataclass

DEFAULT_NEXT = "/"


@dataclass(frozen=True)
class LoginState:
    """Tarayıcı Keycloak'tayken sunucuda bekleyen giriş bağlamı (tek kullanımlık)."""

    state: str
    nonce: str
    code_verifier: str
    next_path: str

    @classmethod
    def new(cls, next_path: str | None) -> "LoginState":
        return cls(
            state=secrets.token_urlsafe(32),
            nonce=secrets.token_urlsafe(32),
            code_verifier=secrets.token_urlsafe(64),
            next_path=safe_next(next_path),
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
    org_aliases: tuple[str, ...]


def safe_next(path: str | None) -> str:
    """Yalnızca göreli yol: açık yönlendirme yok (docs/03)."""
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return DEFAULT_NEXT
    if any(c in path for c in "\r\n") or "://" in path:
        return DEFAULT_NEXT
    return path
