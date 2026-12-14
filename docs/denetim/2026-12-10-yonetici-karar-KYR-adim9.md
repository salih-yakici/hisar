# Yönetici kararı — KYR adım 9 (2026-12-10)

Tür: (A) davranışsız uygulama kararları (ADR-102 madde 2).

1. **Plan dışı aynı sahipli dosya.** `services/gateway.py` yeni aşamayla 421 satıra çıktı (400 sınırı). `input_text` satırlara dayalı öteki kuralların durduğu `backend/modules/guard/domain/messages.py`'ye taşınır; imza `(texts, rows, mode)`, davranış aynı, başka tüketici yok.
2. **Test dosyası adı.** API durumları `test_guard_service_gateway.py` yerine yeni `test_guard_service_redirect.py`'de (adım 5 `test_guard_service_protection_off.py` emsali).
3. **Aynı sahipli tüketiciler** (`Tüketici:` satırları): `backend/tests/modules/guard/test_guard_service_wiring.py` (`judge_keys` imzası), `backend/tests/modules/guard/gateway_support.py` (kurucu parametresi).
4. **İzle kipinde satırsız istek.** Plan metnine harfiyen: satırsız istekte `redirected` düşer; izle kipindeki `would_redirect` sayımı kalır (gözlem; talimat eklenmez, bellek yazılmaz).
5. **Dağıtım notu.** guard (adım 9) LiteLLM yapılandırmasından (adım 10) önce dağıtılırsa yönlendirmeli profilde girdi anlamı kısa süre koşmaz; teslim raporunun dağıtım sırasına not (guard + LiteLLM aynı pencerede).
