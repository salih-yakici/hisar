# Yönetici kararı — KYR adım 9 `input_text` düzeltme kaydı (2026-12-10)

Önceki kayıt `docs/denetim/2026-12-10-yonetici-karar-KYR-adim9.md` madde 1 ("imza `(texts, rows, mode)`, davranış aynı") gerçekleşeni eksik anlatıyor; o kayıt değişmez (§12), bu kayıt düzeltir.

Gerçekleşen (`7dbe567e`, `backend/modules/guard/domain/messages.py::input_text`; eski gövde `7dbe567e^:backend/modules/guard/services/gateway.py`):
- Taşıma: `services/gateway.py` → `domain/messages.py`, imza `(call, mode)` → `(texts, rows, mode)`.
- Davranış farkı 1: roller biliniyorsa ayrıca `roles[-1] == USER` şartı — son metin kullanıcı satırına ait değilse (ör. son satır yalnızca görsel içeren kullanıcı satırı ve son metin sistem metni) yargılanacak metin yok (`None`); eski kod son metni dönerdi.
- Davranış farkı 2: roller bilinmiyorsa son metin bir sistem satırının metniyse `None`; eski kod onu dönerdi.
- `judge` dalı değişmedi.

Plan farkı: plan sürüm 6 :579 "`input_text(call, mode)` … değişmez" der; plan aynı zamanda :579-581 ve :903'te "sistem metni yargılanmaz / loglanmaz" davranışını ister. Değişiklik bu ikinci kuralın, yönlendirme koruyucusunda `skip_system` kapalıyken sistem metninin `texts`'e girmesiyle doğan uç durumdaki uygulamasıdır; güvenlik danışmasının adım 9 DÜŞÜK bulgusu (commit iletisindeki `Danış: security` satırı).

Testler: `backend/tests/modules/guard/test_redirect_domain.py::test_input_text_never_judges_the_system_text` (`:90-100`), `backend/tests/modules/guard/test_guard_service_redirect.py::test_image_only_question_does_not_send_the_system_text_to_the_judge`.

Tür: denetmen kuralı gereği belirsizlik (C) sayıldı ve TL kararına bağlandı: `docs/denetim/2026-12-10-tl-karar-KYR-input-text.md` — "Kayıtla kabul (Önerilen)". §4.2.12 ihlali (taşıma ve davranış aynı commit) kayıtla kabul edildi; geçmiş yeniden yazılmaz.
