PLAN SÜRÜMÜ: `4326d45c3565ba7d18cf171d03b26fbaaf311f2d` — `docs/planlar/SON-anayasa.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: Önceki anayasa inceleme kaydındaki (`docs/denetim/2026-11-25-son-anayasa-incelemesi.md`) sekiz şart ve iki öneri karşılanmış. Yönetici kapanış istisnası artık kapı atlatmaya kapalı:
- tanım kapalı ve olumlu biçimde yazılmış: planın adını vermediği iç ad, planın belirlemediği hat içi sıra, planın listelediği eşdeğer seçenek;
- (c) listesi §6, kabul ölçütü ve test planı, sahiplik, anayasa ve `.claude` adları ile planın sabitlediği adları dışarıda tutuyor;
- her karar `Yönetici kararı:` ileti satırıyla commit'ten izlenebilir;
- teslim kapısı kararları tek tek denetliyor.
Kalan tek açık, § 10g'nin `public-api-engineer.md:3` satırını yanlışlıkla "değişmez" saymasıdır.

BULGULAR (önem sırasıyla):

1. [§10 › Kapsam, `.claude` tutarlılığı; ADR-099 madde 2] `SON-anayasa.md` § 10g son madde — `.claude/agents/public-api-engineer.md:3` için yazılan "bölüm adını anmıyor; değişmez" yanlış.
   - Kanıt: satırda "değişiklik duyurusu (docs/03 › Hata kodu değişiklikleri)" geçiyor.
   - Sonuç: § 10g'nin kendi koşulu (`git grep -n "Hata kodu değişiklikleri" -- .claude` 0) onaylı metinle sağlanamaz. Ayrıca ADR-099'dan sonra rol dosyası eski bölüm adını anmaya devam eder.
   - Düzeltme: `:3` satırı § 10g listesine eklenmeli ("docs/03 › Hata kodu değişiklikleri" → "docs/03 › Dış sözleşme değişiklikleri"); "değişmez" cümlesi silinmeli.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-25-son-anayasa-incelemesi.md`, ŞARTLI UYGUN):
- **1. `TL istisnası:` → karşılandı.** § 2b §11 madde 1'i güncelliyor (ek 4–5 atfı ve `TL istisnası:`). § 10h `auditor.md` madde 10'u güncelliyor; `Güvenlik danışması:` ve `Yönetici kararı:` denetimi de bu maddede.
- **2. Ek 10 ve §4.2 → karşılandı (K9).**
  - Ek 10'a madde 4 eklendi: "Yama değildir, çünkü …" ve beş ayırt edici koşul.
  - § 8d §4.2'deki cümleye dış sınır istisnasını aynı koşullarla ekliyor.
  - Reddedilenler arasında yama izni yolu, gerekçesiyle yazılı: kaldırılacak bir koşul yok.
  - Taban → izin taşıması artık anayasa metninde koşullu ve ölçülebilir. Bu koşullarla §1.1 madde 5 ile çelişki kalmıyor.
- **3. T1 → karşılandı.** K8 ile T1 çıktı; ADR gerekmiyor.
- **4. ADR-099 çevresi → karşılandı; tek eksik bulgu 1.**
  - § 3a: ADR-095 notları.
  - § 4a: kural §13 › Uç nokta'ya yazılıyor.
  - § 4b: §17 satır 12 A1'de "Kapandı" oluyor.
  - Madde 5: `audit_log` hariç, bağlı özetlerin tamamı, her planda TL kararı.
  - § 10g: bölüm adını anan satırlar (bulgu 1 hariç).
  - § 14: `voice-engineer.md`.
- **5. Yönetici istisnası → karşılandı.**
  - § 1 madde 1'de tanım daraltıldı, (c) genişletildi, (d)'ye ileti satırı ve teslim denetimi eklendi.
  - § 2a §10 metnini aynı sınırlarla yazıyor.
  - § 10b ve § 10d team-workflow'a, § 10i README adlandırmasına giriyor.
  - Yetki kaynağı A0 kaydı; TL'nin sözü aynen yazılı. Kayıt A1'den önce commit'lendi (4326d45c).
- **6. Hat ve zincir → karşılandı.** § 1 madde 2 ve § 10a zincir noktasını tanımlıyor. Geri dönüş koşulu "bulgunun başka sahibin commit'ine taşınması" oldu.
- **7. db-roles → karşılandı.** Kalem yalnızca komut çıktısını kapsıyor. Rol genişleten satırda `security` danışması ve `Güvenlik danışması:` satırı isteniyor (§ 1 madde 3, § 10c, § 10h).
- **8. §10 › Kapsam → karşılandı.** § 2c'de `.claude` yol istisnasına ek 5 madde 5 atfı var.
- **Öneriler → işlenmiş.** Gömülü sohbet ADR-099 madde 1'de, README `tl-karar-*` § 10i'de.

Doğrulanan noktalar (bulgu değil):
- § 2a–2c, § 4a, § 8d ve § 10h'deki eski metinler depodaki metinle birebir aynı.
- A2 § 13'teki eski metin, V3'ün yol güncellemesinden sonraki hâliyle tutarlı (not düşülmüş).
- §8 etkisi yok.

ÖNERİLER (karar etkilemez): yok.

Koşulan testler / ölçümler:
- `git show 4326d45c:docs/planlar/SON-anayasa.md` tamamı okundu.
- `docs/denetim/2026-11-25-tl-karar-son-kapanis.md` okundu.
- `.claude/agents/public-api-engineer.md:1–5` tarandı.
- Kod değişmediği için takım koşulmadı.

Doğrulanamayan risk: yönetici kapanış kararlarının ilk kullanımda (c) listesinin dışında kalıp kalmadığı teslim kapısında, kayıt ve `Yönetici kararı:` atıflarıyla ölçülecek.
