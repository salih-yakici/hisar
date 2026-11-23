"""Çalıştırma API'sinin gövde ve yanıt şemaları (H20 adım 7c; docs/03 › Çalıştırmalar).

Biçim burada denetlenir (hata: standart `validation_error` zarfı, girdi değeri yansıtılmaz); kurumun kısıtlarına bağlı
sınırlar (dosya sayısı ve boyutu) serviste. Bilinmeyen alanlar yok sayılır (ileriye uyumlu istemciler).
"""
from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from modules.harness.domain.run import CONTENT_MAX, MESSAGES_MAX


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=CONTENT_MAX)


class Attachment(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    content_b64: str = Field(description="Dosyanın base64 içeriği")


class RunMetadata(BaseModel):
    collection_ids: list[str] | None = Field(default=None, description="Aranacak koleksiyonlar")


class RunCreate(BaseModel):
    model: str = Field(pattern=r"^(assistant|agent):", max_length=120,
                       examples=["assistant:ik-asistani", "agent:destek"])
    input: str | Annotated[list[Message], Field(min_length=1, max_length=MESSAGES_MAX)] = Field(
        description="Tek kullanıcı iletisi ya da konuşma; son ileti kullanıcının")
    attachments: list[Attachment] = Field(default_factory=list[Attachment],
                                          description="Kod çalıştırmada `input/` klasörüne")
    metadata: RunMetadata | None = None
    stream: bool = False
    background: bool = False
    max_tokens: int | None = Field(default=None, ge=1)
    user: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._:-]{1,64}$",
                             description="Son kullanıcı (ölçüm; LiteLLM'e ve koşu kaydına)")

    def body(self) -> dict[str, Any]:
        """Servisin beklediği gövde (alan adları dış sözleşmeyle aynı)."""
        return self.model_dump(exclude_none=True)


class RunAction(BaseModel):
    decision: Literal["approve", "reject", "edit", "respond"]
    args: dict[str, Any] | None = None             # edit: çalışacak argümanlar (kurum kuralı yeniden değerlendirilir)
    message: str | None = Field(default=None, max_length=500)   # respond: modele dönen not
    stream: bool = False
    background: bool = False


class RunError(BaseModel):
    code: str


class RunOut(BaseModel):
    id: str
    object: Literal["run"] = "run"
    model: str
    status: Literal["queued", "running", "requires_action", "completed", "failed", "cancelled"]
    created_at: int
    output: dict[str, Any] | None = None
    required_action: dict[str, Any] | None = None
    error: RunError | None = None
