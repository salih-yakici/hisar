"""Katalog şablonu (docs/07): doğrulanmış tanım + kart bilgisi. Yükleyici studio adaptöründe (`catalog_files`)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from modules.studio.contract.definition import Definition


@dataclass(frozen=True)
class Evaluation:
    """Son değerlendirme özeti (evals/reports/<tarih>-<slug>.md). Rozet buna dayanır (docs/07)."""

    passed: int
    total: int
    date: str
    report: str


@dataclass(frozen=True)
class HowItWorksStep:
    """Kartın "Nasıl çalışır" satırı (SGT): kullanıcıya yazılmış metin; tanıma ve talimata girmez."""

    text: str
    note: str = ""
    optional: bool = False


@dataclass(frozen=True)
class Template:
    slug: str
    version: int
    name: str
    description: str
    definition: Definition
    document_types: tuple[str, ...] = ()
    example_questions: tuple[str, ...] = ()
    verified: bool = False
    evaluation: Evaluation | None = None
    task_prompt: str = ""           # görev oluşturulurken önerilen istek (GK)
    category: str = "Genel"         # şablon seçiminde süzgeç (İK, Hukuk, Finans, …)
    published_at: datetime | None = None    # operatörün yayımladığı şablon (SK); yerleşik (dosya) şablonda yok
    listed: bool = True             # seçim ızgarasında görünür mü (SGT, yalnızca dosya kataloğu); gizlilik değil
    how_it_works: tuple[HowItWorksStep, ...] = ()       # kart ayrıntısı (SGT); tanıma girmez
    data_note: str = ""             # "Hangi verilerle çalışır" notu (SGT); tanıma girmez


@dataclass(frozen=True)
class TemplateUpdate:
    """Asistanın şablonunun yeni sürümü (SK): bugünkü taslak ve uygulanınca olacak tanım (fark ön yüzde)."""

    template_slug: str
    template_name: str
    from_version: int | None
    to_version: int
    current: Definition
    proposed: Definition
