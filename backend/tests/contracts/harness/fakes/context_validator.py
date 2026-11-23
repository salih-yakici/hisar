"""harness sözleşme sahtesi: `FakeContextValidator` (paket: `tests/contracts/harness/fakes/__init__.py`)."""
from __future__ import annotations


class FakeContextValidator:
    """`ContextValidator` (pazaryeri birim / portal testleri): zorunlu `select` alanı seçenek dışıysa `config_invalid`
    (ayrıntıda yalnızca alan adı); değerler olduğu gibi. Gerçek doğrulayıcının sözleşmesi
    tests/contracts/harness/test_context_validator.py'de."""

    async def validate(self, tenant_id, schema, values):
        from hisar_core.errors import AppError
        for f in schema.fields:
            if f.required and values.get(f.key) not in f.options:
                raise AppError("config_invalid", 422, "Yapılandırma geçersiz", [{"field": f.key, "issue": "invalid"}])
        return dict(values)

    def json_schema(self, schema):
        return {}
