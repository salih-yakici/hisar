# Yönetici kararı — KYR adım 6 (2026-12-10)

Tür: (A) uygulama kararları (ADR-102 madde 2).

1. **Denetim kaydında koruma bayrağı (güvenlik danışması şartı).** ADR-104 Ek 6 madde 5(a) "değişiklik `assistant.updated` denetim kaydına girer" der; kaydın `detail`'i bugün kapatmayı göstermiyor. `assistant.created` ve `assistant.updated` `detail`'ine `"guard_enabled": bool` eklenir (içeriksiz bayrak; `prompt_changed`, `tools` deseni). Onaylı ADR metnini karşılar, yeni davranış ya da şema yok; bu yüzden (A). Plan dışı aynı sahipli tüketici: `backend/modules/studio/services/definitions.py`.
2. **Kapalıdan açığa dönüşte anlamsal kilit (DÜŞÜK).** Kapalı → açık dönüşte `previous` yokmuş gibi denetlenir; tabanın anlamsal kilidi arayüzde de tutarlı kalır. Geçit davranışı değişmez.
3. **Şablon iletisi.** `template_invalid` iletisindeki alan listesine `guard_enabled` eklenmesi operatörün teknik iletisi; yeni kullanıcı cümlesi değil, B sayılmaz.
4. **Üretilen ops dosyaları.** `frontend/src/lib/{ops-openapi.json,ops-api-types.gen.ts}` ortak `DefinitionIO` yüzünden değişir; bağlı dosya kapalı listesinde, `Bağlı dosya:` satırıyla.
