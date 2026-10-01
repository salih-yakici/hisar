from dataclasses import asdict, dataclass
from uuid import UUID


@dataclass(frozen=True)
class SessionData:
    """Redis'teki oturum. Rol/gruplar burada DEĞİL: her istekte users tablosundan (geri alınabilsin)."""

    subject: str
    email: str
    email_verified: bool
    tenant_id: UUID | None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["tenant_id"] = str(self.tenant_id) if self.tenant_id else None
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "SessionData":
        return cls(
            subject=d["subject"],
            email=d["email"],
            email_verified=bool(d["email_verified"]),
            tenant_id=UUID(d["tenant_id"]) if d.get("tenant_id") else None,
        )
