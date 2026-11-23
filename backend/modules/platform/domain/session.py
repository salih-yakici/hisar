from dataclasses import asdict, dataclass, field
from time import time
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class SessionData:
    """Redis'teki oturum. Kurum rolü / grupları burada DEĞİL: her istekte users tablosundan (geri alınabilsin).
    `roles` yalnızca operatör konsolunda: hisar-ops realm rolleri girişte token'dan (kurum tablosu yok, ADR-029 eki).

    Süreler Keycloak'la hizalı (security Z2): boşta kalma süresi Redis TTL'i ile, mutlak
    üst sınır `created_at` ile uygulanır — istek atmaya devam etmek oturumu uzatamaz.
    """

    subject: str
    email: str
    email_verified: bool
    tenant_id: UUID | None
    idp_session_id: str | None = None
    id_token: str = ""
    created_at: float = field(default_factory=time)
    roles: tuple[str, ...] = ()
    # Kurum oturumu yalnızca kurum realm'inden (YT1): realm ve belirteçteki izinler — izinlerin kaynağı Keycloak
    # (ANAYASA §7.18). Başvuru realm'inde (`hisar`) realm boş, kurum ve izin yok.
    realm: str = ""
    permissions: tuple[str, ...] = ()
    # Kurum belirteci için Keycloak yenileme belirteci (SG F2): yalnızca kurum realm'inde; Redis'te kasanın
    # şifrelemesiyle (depo açar / mühürler), tarayıcıya ve loga gitmez.
    refresh_token: str = field(default="", repr=False)
    # İzinlerin Keycloak'tan en son alındığı an (SG F2 §10): portal en geç PERMISSIONS_MAX_AGE_S'de bir tazeler
    permissions_at: float = field(default_factory=time)

    def expired(self, now: float, max_age_s: int) -> bool:
        return now - self.created_at >= max_age_s

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["tenant_id"] = str(self.tenant_id) if self.tenant_id else None
        d["roles"] = list(self.roles)
        d["permissions"] = list(self.permissions)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SessionData":    # Redis'teki JSON
        return cls(
            subject=d["subject"],
            email=d["email"],
            email_verified=bool(d["email_verified"]),
            tenant_id=UUID(d["tenant_id"]) if d.get("tenant_id") else None,
            idp_session_id=d.get("idp_session_id"),
            id_token=d.get("id_token", ""),
            created_at=float(d.get("created_at", 0)),   # alan yoksa: eski oturum → hemen süresi dolmuş
            roles=tuple(d.get("roles") or ()),          # alan yoksa (eski oturum): rol yok → yeniden giriş
            realm=d.get("realm") or "",
            permissions=tuple(d.get("permissions") or ()),
            refresh_token=d.get("refresh_token") or "",
            permissions_at=float(d.get("permissions_at") or d.get("created_at") or 0),
        )
