"""`x-hisar-*` adlarının tek tanımı (DZ4 adım 1, S3): belirteç ve çağıran anahtarı başlıkları kendi modüllerinde
(`service_token`, `org_token`, `job_token`), geri kalanı burada. Başlık adı büyük / küçük harf duyarsızdır;
dışarıya giden başlıklar belgelenen yazımla (`X-Hisar-…`), iç başlıklar küçük harfle."""
from __future__ import annotations

SIGNATURE_HEADER = "X-Hisar-Signature"     # giden webhook ve görev olay tetiği imzası (`t=…,v1=…`)
EVENT_HEADER = "X-Hisar-Event"             # giden webhook olay adı
CSRF_HEADER = "x-hisar-csrf"               # portal CSRF başlığı (docs/03 › Oturum ve CSRF)
MODEL_HEADER = "X-Hisar-Model"             # genel ses API'sinde kullanılan model
REF_SCHEMA_KEY = "x-hisar-ref"             # JSON Schema uzantısı: alan kiracının kaydına başvurur
GUARD_TOKEN_HEADER = "x-hisar-guard-token"   # imzalı koruma belirteci (profil, anlamsal denetim; KS, ADR-104)
