from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class CallerKey:
    """Doğrulanmış müşteri anahtarı. Model çağrıları yalnızca bununla yapılır (ADR-009)."""

    key: str
    tenant_id: UUID           # metadata.tenant_id — iddia; takım eşleşmesiyle doğrulanır (Z9)
    alias: str | None
    team_id: str | None = None
    # Anahtar metadata'sından (yalnızca master key yazabilir): portal sohbet anahtarında kullanıcının
    # grupları; müşteri uygulamasının anahtarında boş → yalnızca grupsuz koleksiyonlar (docs/03)
    user_groups: tuple[str, ...] = ()

    def __repr__(self) -> str:  # anahtar loglara/izlere sızmasın
        return f"CallerKey(tenant_id={self.tenant_id}, team_id={self.team_id}, alias={self.alias!r})"
