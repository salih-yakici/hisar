"""Kurum SSO'su (ADR-034) — saf kurallar: sihirbaz doğrulaması, DNS kanıtı, Keycloak ayarı, grup eşleyicileri.

Akış: kurum sahibi sihirbazı doldurur (taslak) → alan adını DNS TXT ile kanıtlar → gönderir → operatör onaylar,
ops-api Keycloak'ta kimlik sağlayıcıyı kurar (`live`). Girişte yalnızca Keycloak'ın kendi koyduğu
`identity_provider` notu güvenilir: dış sağlayıcının taleplerinden kurum seçilmez.
"""
from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

from hisar_core.errors import AppError
from hisar_core.text import ASCII_SPACE
from hisar_core.urls import check_resolved, clean_url

ALIAS_PREFIX = "sso-"
DNS_LABEL = "_hisar-sso"
# Grup başına SSO değeri (Ayarlar › Gruplar, YT2 K7): girdi doğrulaması — biçim sınırı, iş kısıtı değil
# Onaylı (Keycloak'a uygulanmış) grup talebi sağlayıcının kendi ayarında: eşleme ekranı, kurumun henüz onaylanmamış
# taslağıyla değil Keycloak'ta çalışan ayarla yazar; onayda (ops-api) yenilenir
GROUP_CLAIM_KEY = "hisar.groupClaim"
CLAIM_MAX, CLIENT_ID_MAX, CLIENT_SECRET_MAX, METADATA_URL_MAX = 200, 200, 500, 300
_DOMAIN = re.compile(r"^(?=.{3,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
# Herkese açık e-posta alanları kurum alanı olamaz (bir kurum gmail.com'u sahiplenip herkesi yönlendirmesin)
_PUBLIC_MAIL = frozenset({
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "msn.com", "yahoo.com", "icloud.com",
    "me.com", "yandex.com", "yandex.com.tr", "proton.me", "protonmail.com", "gmx.com", "mail.com", "aol.com",
})


class Protocol(StrEnum):
    OIDC = "oidc"
    SAML = "saml"


class Provider(StrEnum):
    ENTRA = "entra"
    ADFS = "adfs"
    GOOGLE = "google"
    OKTA = "okta"
    OTHER = "other"


class SsoStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"


class SsoLabel(StrEnum):
    """Kurumun ve operatörün gördüğü özet durum (`status_label`)."""
    NONE = "none"
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    LIVE = "live"
    LIVE_PENDING = "live_pending"       # etkin bağlantı eski ayarla; yeni ayar operatör onayında
    LIVE_DRAFT = "live_draft"           # etkin bağlantı eski ayarla; kaydedilen değişiklik gönderilmedi / reddedildi
    DISABLED = "disabled"


_MS_EMAIL = "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress"
_MS_GROUPS = "http://schemas.microsoft.com/ws/2008/06/identity/claims/groups"

# (protokol, sağlayıcı) → (e-posta talebi, grup talebi): sihirbazın önerisi, kurum değiştirebilir
CLAIM_DEFAULTS: dict[tuple[Protocol, Provider], tuple[str, str]] = {
    (Protocol.OIDC, Provider.ENTRA): ("email", "groups"),
    (Protocol.OIDC, Provider.ADFS): ("email", "group"),
    (Protocol.OIDC, Provider.GOOGLE): ("email", "groups"),
    (Protocol.OIDC, Provider.OKTA): ("email", "groups"),
    (Protocol.OIDC, Provider.OTHER): ("email", "groups"),
    (Protocol.SAML, Provider.ENTRA): (_MS_EMAIL, _MS_GROUPS),
    (Protocol.SAML, Provider.ADFS): (_MS_EMAIL, "http://schemas.xmlsoap.org/claims/Group"),
    (Protocol.SAML, Provider.GOOGLE): ("email", "groups"),
    (Protocol.SAML, Provider.OKTA): ("email", "groups"),
    (Protocol.SAML, Provider.OTHER): ("email", "groups"),
}


@dataclass(frozen=True)
class SsoConfig:
    protocol: Protocol
    provider: Provider
    metadata_url: str
    client_id: str | None
    has_secret: bool
    domain: str
    domain_token: str
    domain_verified_at: datetime | None
    email_claim: str
    group_claim: str
    status: SsoStatus = SsoStatus.DRAFT
    live: bool = False
    enabled: bool = True
    submitted_by: str | None = None
    submitted_at: datetime | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    review_note: str | None = None
    updated_at: datetime | None = None

    @property
    def domain_verified(self) -> bool:
        return self.domain_verified_at is not None


@dataclass(frozen=True)
class SsoDraft:
    """Sihirbazın kaydettiği bağlantı bilgisi (doğrulanmış)."""

    protocol: Protocol
    provider: Provider
    metadata_url: str
    client_id: str | None
    client_secret: str | None     # None = değiştirme (var olanı koru)
    domain: str
    email_claim: str
    group_claim: str


def idp_alias(slug: str) -> str:
    return f"{ALIAS_PREFIX}{slug}"


def slug_of_alias(alias: str | None) -> str | None:
    if not alias or not alias.startswith(ALIAS_PREFIX):
        return None
    return alias[len(ALIAS_PREFIX):] or None


def new_domain_token() -> str:
    return secrets.token_urlsafe(24)


def dns_record(domain: str, token: str) -> tuple[str, str]:
    """Kurumun ekleyeceği TXT kaydı: (ad, değer)."""
    return f"{DNS_LABEL}.{domain}", f"hisar-sso={token}"


def domain_proven(txt_values: list[str], token: str) -> bool:
    return f"hisar-sso={token}" in {v.strip() for v in txt_values}


def clean_domain(raw: str) -> str:
    domain = raw.strip().lower().rstrip(".")
    if domain.startswith("@"):
        domain = domain[1:]
    if not _DOMAIN.fullmatch(domain):
        raise AppError("validation_error", 422, "Alan adı firma.com.tr biçiminde olmalı")
    if domain in _PUBLIC_MAIL:
        raise AppError("sso_public_domain", 422, "Herkese açık e-posta alanı kurum alanı olarak kullanılamaz")
    return domain


def _claim(raw: str, label: str) -> str:
    value = raw.strip()
    if not 1 <= len(value) <= CLAIM_MAX or any(ord(c) <= ASCII_SPACE for c in value):
        raise AppError("validation_error", 422, f"{label} 1–{CLAIM_MAX} karakter, boşluksuz olmalı")
    return value


def clean_draft(*, protocol: str, provider: str, metadata_url: str, client_id: str | None,
                client_secret: str | None, domain: str, email_claim: str | None, group_claim: str | None,
                had_secret: bool, dev_hosts: frozenset[str] = frozenset()) -> SsoDraft:
    try:
        proto, prov = Protocol(protocol), Provider(provider)
    except ValueError:
        raise AppError("validation_error", 422, "Geçersiz protokol ya da sağlayıcı") from None
    url = _public_url(metadata_url, dev_hosts)
    default_email, default_group = CLAIM_DEFAULTS[(proto, prov)]
    cid = (client_id or "").strip() or None
    secret = client_secret.strip() if client_secret and client_secret.strip() else None
    if proto is Protocol.OIDC:
        if not cid or len(cid) > CLIENT_ID_MAX:
            raise AppError("validation_error", 422, "OIDC için istemci kimliği (client ID) gerekli")
        if secret is None and not had_secret:
            raise AppError("validation_error", 422, "OIDC için istemci sırrı (client secret) gerekli")
        if secret is not None and len(secret) > CLIENT_SECRET_MAX:
            raise AppError("validation_error", 422, "İstemci sırrı çok uzun")
    else:
        cid, secret = None, None
    return SsoDraft(proto, prov, url, cid, secret, clean_domain(domain),
                    _claim(email_claim or default_email, "E-posta talebi"),
                    _claim(group_claim or default_group, "Grup talebi"))


def _public_url(raw: str, dev_hosts: frozenset[str]) -> str:
    """Keycloak bu adresi okuyacak: https + genel alan adı (MCP adres kuralı), hata kodu SSO'ya özgü. Sorgu
    serbest — Entra SAML meta verisi `?appid=` taşır; parça ve kullanıcı bilgisi yine yasak."""
    value = raw.strip()
    base, _, query = value.partition("?")
    if len(value) > METADATA_URL_MAX or any(c in query for c in "# \t\n"):
        raise AppError("validation_error", 422, "Meta veri adresi geçersiz")
    try:
        clean_url(base, dev_hosts)
        return value
    except AppError as exc:
        if exc.code == "url_not_public":
            raise AppError("sso_url_not_public", 422,
                           "Meta veri adresi genel internetten erişilebilir olmalı") from None
        raise


def resolved_public(addresses: list[str]) -> None:
    try:
        check_resolved(addresses)
    except AppError:
        raise AppError("sso_url_not_public", 422,
                       "Meta veri adresinin alan adı çözülemedi ya da iç bir adrese çözülüyor") from None


def email_domain(email: str) -> str:
    return email.rsplit("@", 1)[-1].lower() if "@" in email else ""


def check_submittable(cfg: SsoConfig) -> None:
    if cfg.status is SsoStatus.SUBMITTED:
        raise AppError("sso_already_submitted", 409, "İstek zaten operatör onayında")
    if not cfg.domain_verified:
        raise AppError("sso_domain_unverified", 409, "Önce alan adını DNS kaydıyla doğrula")
    if cfg.protocol is Protocol.OIDC and not (cfg.client_id and cfg.has_secret):
        raise AppError("validation_error", 422, "OIDC için istemci kimliği ve sırrı gerekli")


def status_label(cfg: SsoConfig | None) -> SsoLabel:
    if cfg is None:
        return SsoLabel.NONE
    if cfg.live:
        if not cfg.enabled:
            return SsoLabel.DISABLED
        if cfg.status is SsoStatus.SUBMITTED:
            return SsoLabel.LIVE_PENDING
        return SsoLabel.LIVE_DRAFT if cfg.status in (SsoStatus.DRAFT, SsoStatus.REJECTED) else SsoLabel.LIVE
    return SsoLabel(cfg.status)


# --- Keycloak ayarı (ops-api uygular) -----------------------------------------------------------------------

def idp_representation(slug: str, display_name: str, cfg: SsoConfig, imported: dict[str, str],
                       client_secret: str | None) -> dict[str, Any]:
    """Keycloak kimlik sağlayıcısı. `imported`: Keycloak'ın meta veri adresinden çıkardığı ayar (import-config).
    E-posta güvenilir (trustEmail): alan adı DNS ile kanıtlandı ve uygulama girişte alanı yeniden denetler."""
    config = {k: str(v) for k, v in imported.items()}
    config.update({"syncMode": "FORCE", "guiOrder": "", GROUP_CLAIM_KEY: cfg.group_claim})
    if cfg.protocol is Protocol.OIDC:
        config.update({"clientId": cfg.client_id or "", "clientAuthMethod": "client_secret_post",
                       "defaultScope": "openid email profile", "pkceEnabled": "true", "pkceMethod": "S256",
                       "validateSignature": "true", "useJwksUrl": "true"})
        if client_secret:
            config["clientSecret"] = client_secret
    else:
        config.update({"principalType": "SUBJECT", "nameIDPolicyFormat":
                       "urn:oasis:names:tc:SAML:2.0:nameid-format:persistent",
                       "validateSignature": "true", "wantAssertionsSigned": "true",
                       "postBindingResponse": "true", "postBindingAuthnRequest": "true"})
    return {"alias": idp_alias(slug), "displayName": display_name, "providerId": cfg.protocol.value,
            "enabled": True, "trustEmail": True, "hideOnLogin": True, "firstBrokerLoginFlowAlias": "first broker login",
            "config": config}


def idp_mappers(slug: str, cfg: SsoConfig) -> list[dict[str, Any]]:
    """E-posta talebi → kullanıcı e-postası. Gruplar grup başına eşleyicide (`group_mappers`, Ayarlar › Gruplar)."""
    if cfg.protocol is Protocol.OIDC:
        kind, key = "oidc-user-attribute-idp-mapper", "claim"
    else:
        kind, key = "saml-user-attribute-idp-mapper", "attribute.name"
    return [{"name": "email", "identityProviderAlias": idp_alias(slug), "identityProviderMapper": kind,
             "config": {"syncMode": "FORCE", key: cfg.email_claim, "user.attribute": "email"}}]
