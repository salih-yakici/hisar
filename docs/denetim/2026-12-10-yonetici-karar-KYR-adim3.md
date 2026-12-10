# Yönetici kararı — KYR adım 3 (2026-12-10)

1. **İki yedek doğrulama metni (B türü, TL onayı).** Onaylı metin tablosunda olmayan iki metin TL'ye soruldu, TL 2026-12-10 "Uygun (Önerilen)":
   - "Yönlendirme kurum tabanında kullanılamaz." / "Redirect can't be used in the organization baseline."
   - "Cevap ret metni en çok 500 karakter." / "The answer block message can be at most 500 characters."
   İkisi de yedek kontrol; ekran bu durumlara izin vermez.
2. **Kategoride `redirect` yazımı (A, plan metnine hizalama).** Plan "kategorilerde okunurken düşer, yazarken reddedilir (bugünkü bilinmeyen değer kuralı)" der. Portal `GuardRulesIO` kategori alanı ortak `RuleAction`'ı kullandığı için değer sessizce düşüyordu. Adım 4'te kategori alanının tipi `redirect`'siz daraltılır; Pydantic'in standart 422'si döner (yeni metin yok).
3. **Plan dışı tüketici (A, aynı sahip).** `backend/modules/guard/services/profiles.py::to_profile` `Policy`'yi elle kuruyordu ve `refusal_output`'u düşürecekti; `replace(...)` ile korunur.
4. **Plandaki ama değişmeyen dosyalar.** `services/checks.py`, `services/public_api.py`: ret metni `CheckResult.refusal` üzerinden aktığı için değişiklik gerekmedi; davranış farkı yok.
