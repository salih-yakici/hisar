"""Kurum SSO yapılandırmasının çıkışı: kurum sahibi (portal-api) ve operatör onayı (ops-api) aynı biçimi görür
(ADR-034)."""
from apps.shared.api.schemas import SsoConfigOut
from modules.platform.domain.sso import SsoConfig


def config_out(cfg: SsoConfig | None) -> SsoConfigOut | None:
    if cfg is None:
        return None
    return SsoConfigOut.model_validate(cfg)
