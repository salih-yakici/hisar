"""Model kataloğu bağlaması (portal-api, ops-api): rol → model adı, kiracının seçebileceği roller, kullanım etiketi."""
from collections.abc import Callable
from uuid import UUID

from hisar_core.config import get_settings
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import ModelCatalog
from modules.platform.contract import model_labeler


def assistant_roles(cat: ModelCatalog) -> Callable[[UUID], frozenset[str]]:
    """Kiracı → asistanda / playground'da seçebileceği roller (inference `available_models`, H18)."""
    return lambda tenant_id: frozenset(m.role for m in cat.available_models(tenant_id))


def get_model_catalog() -> ModelCatalog:
    """Rol → model adı (models.toml, ortamın arka ucu; ADR-026). Süreç başına bir kez okunur."""
    s = get_settings()
    return catalog(s.models_file, s.model_backend)


def usage_model_label(catalog: ModelCatalog):
    """Bugünkü adlar (modeller + takma adlar) aynen; eski rol adı → rolün güncel adı (ADR-026 öncesi kayıtlar);
    eski önekli ad → güncel ad (H18: bp → hisar)."""
    current = {m.name for m in catalog.models.values()} | set(catalog.aliases.values())
    roles = {role: catalog.name(role) for role in catalog.roles}
    return model_labeler(current, roles, catalog.legacy_names())
