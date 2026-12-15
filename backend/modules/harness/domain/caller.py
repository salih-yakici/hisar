from dataclasses import dataclass, field, replace
from uuid import UUID

from hisar_core.resource_access import Grants, Level, level
from modules.guard.contract import (
    GUARD_ENABLED_CLAIM,
    GUARD_INPUT_CLAIM,
    GUARD_PROFILE_CLAIM,
    GUARD_SEMANTIC_CLAIM,
    GuardInputMode,
)
from modules.platform.contract import PHONE_PURPOSE

# Çağrı başı girdi kipi: çerçevenin `ModelRequest.model_settings` kanalıyla modele gelir (gövdeye yazılmaz)
GUARD_INPUT = "hisar_guard_input"


@dataclass(frozen=True)
class GuardSelection:
    """Asistan çağrısının koruma seçimi (KS, ADR-104): profil kimliği (None → kurum varsayılanı), anlamsal denetim ve
    girdi kipi (varsayılan `skip`; harness yeni girdinin ilk turunda `judge` yazar, KSD K2). Model geçidine imzalı
    koruma belirteciyle (`hisar-guard-token`, ADR-104 Ek 5) gider; müşteri bunu üretemez."""

    profile: str | None = None
    semantic: bool = True
    # judge: yalnızca yeni girdinin ilk model turu (yeniden deneme ve yedek dahil); skip: araç turu, yönlendirme, özet
    input: GuardInputMode = GuardInputMode.SKIP
    # "Koruma kapalı" asistan (KYR): False → geçit profil kurallarını uygulamaz, yalnızca kurum tabanı
    enabled: bool = True

    def claims(self) -> dict[str, str | bool]:
        """Belirtecin ek iddiaları (guard-service `selection` okur): anlamsal anahtar ve girdi kipi; profil varsa o;
        "Koruma kapalı"ysa `enabled: false` (açıkta iddia yok: geçit yalnızca `false`'u kapalı okur, KYR). Anahtar
        adları guard sözleşmesinden (tek yer, KSD2)."""
        return ({GUARD_SEMANTIC_CLAIM: self.semantic, GUARD_INPUT_CLAIM: self.input.value}
                | ({GUARD_PROFILE_CLAIM: self.profile} if self.profile else {})
                | ({} if self.enabled else {GUARD_ENABLED_CLAIM: False}))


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
    # metadata.purpose: "portal-chat" = portalın kısa ömürlü sohbet anahtarı (taslak deneme yalnızca bununla)
    purpose: str | None = None
    # metadata.embed (ADR-020): gömme anahtarı yalnızca bu asistanı çağırır; restricted → grupla daralır
    embed_assistant: str | None = None
    embed_restricted: bool = False
    # metadata.phone (TEL, ADR-106): telefon anahtarı yalnızca bu asistanı çağırır; kişisiz (`phone:<numara>`),
    # grupsuz, yöneticisiz, kanal her zaman ses. Bağ yalnızca anahtar üst verisinden (master key yazar)
    phone_assistant: str | None = None
    # metadata.user (yalnızca portal sohbet anahtarı, master key yazar): onaylı yazmada işlemi öneren ve
    # onaylayabilecek tek kişi (ADR-040). Yoksa yazma araçları verilmez.
    user: str | None = None
    # metadata.manager (yalnızca portal sohbet anahtarı): owner/admin — gruba kısıtlı asistanı da kullanır (AY)
    manager: bool = False
    # metadata.task_id (OT O1): otonom görev anahtarı — görev sahibinin kimliği ve gruplarıyla, yazmasız (kademe 0)
    task_id: str | None = None
    # metadata.task_level: 0 salt okunur · 1 taslak (yazma kuru) · 2 onaylı · 3 kurala uyan onaysız (OT O2–O3)
    task_level: int = 0
    # SG F2: portalın kullanıcısız işi (değerlendirme koşusu; purpose "portal-job") — kimlik iş kaydından (K3),
    # kurum belirteci istenmez. Etkileşimli portal sohbetinde kimlik, gruplar ve izinler kurum belirtecinden.
    background: bool = False
    permissions: frozenset[str] | None = None
    org_token: str | None = field(default=None, repr=False)
    # Koruma seçimi (KS): yalnızca asistan çalıştırmasının model çağrılarında (kendi tanımından); düz model çağrısında
    # yok → belirteç gitmez, geçit kurum varsayılanını uygular
    guard: GuardSelection | None = None

    @property
    def is_portal_chat(self) -> bool:
        return self.purpose == "portal-chat"

    @property
    def needs_org_token(self) -> bool:
        """Etkileşimli portal trafiği: kişi, gruplar ve izinler anahtardan değil Keycloak'ın belirtecinden (SG F2)."""
        return self.is_portal_chat and not self.background

    def bound(self, *, subject: str, groups: tuple[str, ...], permissions: frozenset[str], manager: bool,
              raw_token: str) -> "CallerKey":
        """Doğrulanmış kurum belirteciyle: anahtar meta verisindeki kişi / grup / yönetici iddiası yerine belirteç."""
        return replace(self, user=subject, user_groups=groups, permissions=permissions, manager=manager,
                       org_token=raw_token)

    @property
    def is_embed(self) -> bool:
        return self.purpose == "embed"

    @property
    def is_phone(self) -> bool:
        """Telefon görüşmesi (TEL): portalın numara eşlemesinden bastığı kısa ömürlü anahtar; kurum belirteci yok."""
        return self.purpose == PHONE_PURPOSE

    @property
    def is_task(self) -> bool:
        """Otonom görev (OT O1): portalın, görev sahibi adına bastığı kısa ömürlü anahtar."""
        return self.purpose == "task"

    @property
    def acts_as_user(self) -> bool:
        """Anahtar bir portal kullanıcısını temsil eder (sohbet ya da onun görevi): grupları ve rolü geçerli."""
        return self.is_portal_chat or self.is_task

    @property
    def narrows_by_groups(self) -> bool:
        """Bağlı koleksiyonlar çağıranın gruplarıyla kesişir: portal kullanıcısı (ve görevi), grup verilmiş gömme ve
        telefon (TEL, ADR-106: grupsuz → yalnızca herkese açık koleksiyonlar; bağlama yetki vermez)."""
        return self.acts_as_user or (self.is_embed and self.embed_restricted) or self.is_phone

    def may_use(self, allowed_groups: tuple[str, ...]) -> bool:
        """Gruba kısıtlı ürünün kullanır kuralı (AY; YT3 K1, K9): asistan, kurulu ajan, bağlantı. Boş liste herkes.
        Portal sohbeti ve kullanıcının görevi: grubu (etkin, alt gruplar dahil) kesişen kişi ya da yönetici
        (`content.view_all`); gömmede kurumun imzaladığı oturumun grubu; API ve telefon anahtarında kapalı (K1 a:
        anahtarın kullanıcısı ya da grubu yok — çözümlemenin anahtara eklediği koleksiyon grupları burada sayılmaz).
        Alt asistan çağıranın (son kullanıcının) anahtarıyla aynı kurala girer."""
        if not allowed_groups:
            return True
        grants = Grants(allowed_groups)
        if self.acts_as_user:                # portal sohbeti ve kullanıcının görevi (OT O1)
            return level(self.user_groups, grants, Level.USE if self.manager else None) is not None
        if self.is_embed:
            return self.embed_restricted and level(self.user_groups, grants) is not None
        return False

    def __repr__(self) -> str:  # anahtar loglara/izlere sızmasın
        return f"CallerKey(tenant_id={self.tenant_id}, team_id={self.team_id}, alias={self.alias!r})"
