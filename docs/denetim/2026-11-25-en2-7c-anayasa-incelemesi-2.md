PLAN SÜRÜMÜ: `d2eec7e3a04a9ff40901add62955e4cbf9ec69cc` — `docs/planlar/EN2.md` (sürüm 9) › "Adım 7c" (ADR-098 ek 3 ve ADR-094 ek 8 kapsam notları)
KARAR: UYGUN
ÖZET: 1. turun iki şartı da 7c notlarına doğru işlenmiş. Sürüm 9 plan metninde 7c dışında bir iş değişikliği yok: değişenler Durum maddesi, değişiklik tablosu ve İleride'ye eklenen bir belge notu. Bu kayıt 7c yürürlük commit'inin `Denetim:` satırı olarak kullanılabilir.
BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-24-en2-7c-anayasa-incelemesi.md`, ŞARTLI UYGUN, kayıt 58ae1945):
1. Şart 1 (ek 8 notunda fazla iddia, §12) → karşılandı.
   - Yeni metin: "üretilen `<ad>Values`'a başvuran (yayma dahil) her `enumMap` çağrısının `rows`'unda deneme tanı üretmelidir, üretmeyen çağrı ihlaldir; tamamen elle değer dizisiyle kurulan çağrıyı S18a görmez (… inceleme maddesidir)".
   - Bu, `frontend/src/test/rules/enum-trial.ts` içindeki mantıkla birebir aynı. `diagnose` çağrıyı yalnızca `usesGenerated` doğruysa sayıyor (değer argümanında üretilen dosyada tanımlı tanıtıcı, yayma dahil). `enumAdditionTrial` `silent` listesini bu sayılan çağrılardan çıkarıyor.
   - Eksik dosya ve farklı aynı adlı dizi hataları değişmedi; ba729d60 testleriyle örtüşüyor (1. turda doğrulandı).
2. Şart 2 (ek 3 notu ile geri dönüş koşulu tutarlılığı) → karşılandı.
   - Notun yeni cümlesi: "Geri dönüş koşulundaki 'S18a dışına çıkan tüketici deseni' yeni değerde derlemeyi kıran desendir; derlemeyi kırmayan elle kopya kaynak commit'ini kırmadığı için kalemin geri dönüşünü gerektirmez."
   - Bu cümle `docs/adr/README.md:4638-4640`'taki geri dönüş metnini daraltmadan yorumluyor. Kalemin konusu kaynak commit'inin derlemeyi kırmasıydı (ek 2 düzeltme 2), yorum o konuyla tutarlı.

Öneriler (1. tur):
- Öneri 1 → işlendi. Not artık Gerekçe'nin "adım 1 atlanınca kırmızı (`TS2367`)." cümlesinin ardına giriyor, (a) ile (b) arasına girmiyor. ADR'de cümle satır sonunda bölünmüş ("adım 1⏎atlanınca"); yönetici aktarırken buna dikkat etmeli.
- Öneri 3 → işlendi. İki notun etiketi de "(EN2 adım 7c)".
- Öneri 2 → İleride'ye ayrı iş olarak yazıldı; EN2'nin kapsamı genişlemiyor.

Sürüm 9'un kapsamı:
- `git show --stat d2eec7e3` yalnızca `docs/planlar/EN2.md`'yi gösteriyor (+29 / −5). `git diff d2eec7e3 -- docs/planlar/EN2.md` boş.
- Bu commit'teki plan değişiklikleri dört yerde:
  - Durum › "Sürüm 9" maddesi;
  - Adım 7c'nin iki not metni ve aktarım yeri;
  - İleride › "docs/10 S18a atfı" notu (ayrı iş);
  - "Sürüm 8 → 9" tablosu.
- Hiçbir adımın (3a–3i, 5, 6, 7a, 7b) dosya listesi, kapısı ya da kabul ölçütü değişmedi.
- e81a0f04..d2eec7e3 arasındaki öteki commit'ler: adef0075 (kayıt), b565e7a4 (3i kodu), 58ae1945 (kayıt). b565e7a4 ile d2eec7e3 arasındaki fark yalnızca 7c inceleme kaydı ve plan.
- Commit iletisinde `TL onayı: 2026-11-25 — "Onaylıyorum (Önerilen)"` satırı var.

ÖNERİLER (karar etkilemez):
1. Durum maddesi "Sürüm 9 (2026-11-24)" diyor, TL onayı ise 2026-11-25. Bir sonraki sürümde tarih düzeltilebilir.
2. Yürürlük commit'inde plandaki eskime ölçümleri (`cd backend && uv run pytest tests/test_agent_docs.py -q` ve `python3 .github/scripts/tl_approval.py origin/main HEAD`) tek başına koşulmalı, çıkış kodları okunmalı.
