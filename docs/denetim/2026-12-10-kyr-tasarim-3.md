# KYR tasarım kapısı (3. tur) — denetmen kararı (aynen)

PLAN SÜRÜMÜ: `6f64b7cd4e967b7d53423c15a495c85889870cf0` — `docs/planlar/KYR.md` (sürüm 4)
KARAR: UYGUN
ÖZET: 2. turun üç şartı karşılandı. Asistan düzeyinde kapatma yetkisi TL kararıyla açıkça yazıldı; dengeleyicileri ve testleri plana girdi. Adım 10 artık sahiplik kuralına uyuyor. Ek 6 madde 5 ADR-104 madde 4'ü ve §7.13'ü adıyla anıyor. Planda yalnızca bir izin adı yanlış yazılmış; bu davranışsız bir metin farkı ve TESLİM NOTU olarak kayda geçti.
BULGULAR (önem sırasıyla): yok (tek kalem aşağıda TESLİM NOTU).

Şartların durumu (önceki kayıt `docs/denetim/2026-12-10-kyr-tasarim-2.md`, sürüm 3 @ 5aa12095):
- **Bulgu 1 (asistanda "Koruma kapalı" için gereken izin) → karşılandı.**
  - TL kararı "Asistan yetkisi yeter" plan commit'inde. Yetki aşağıdaki yerlerde yazılı:
    - TL kararları tablosu (satır 97);
    - Değerlendirilip seçilmeyen;
    - Hazır çözüm notu (satır 332; risk açıkça kabul edilmiş);
    - Tasarım D › Yetki (satır 550, `Perm.ASSISTANTS_MANAGE`);
    - Ek 6 madde 5(a).
  - Adım 6 testleri: koruma izni olmayan ama asistan izni olan özel rol kapatabilir; asistan izni olmayan alır 403; `assistant.updated` kaydı yazılır.
  - Dengeleyiciler kodda var:
    - `assistant.updated` kaydı: `backend/modules/studio/services/definitions.py:169`.
    - Rozet bileşenleri mevcut: `frontend/src/features/assistants/components/assistant-card.tsx` ve `assistant-badge.tsx`.
    - Taban kapalı asistanda da uygulanıyor.
  - Konu security danışmasına (adım 15) bağlandı.
- **Bulgu 2 (adım 10'da iki sahipli tek commit) → karşılandı.**
  - Adım 10 iki ardışık commit oldu: önce devops yalnızca `infra/litellm/*` ve docs/05, hemen ardından test-engineer yalnızca `backend/tests/test_litellm_config.py`.
  - Arada başka commit yok. Ara commit'in kırmızı olması bekleniyor ve devops commit iletisine yazılıyor; hat sonu yeşil.
  - "İstisna değil" ifadesi kaldırıldı.
- **Bulgu 3 (Ek 6 madde 5) → karşılandı.**
  - "ADR-104 madde 4'teki 'kapatılamaz taban' yalnızca şu istisnayla daralır …"; madde 4'ün geri kalanı aynen geçerli.
  - "Kurum anahtarı §7.13 madde 13'teki zorunlu maskelemeyi kapsamaz; dış (frontier) model kararı bunu ayrıca kurar."
- **Öneriler → işlendi.**
  - docs/03:2068'in yanına not: adım 12.
  - Metrikte kurum etiketinin olmaması: Kapsam dışı bölümünde konsol işine not olarak.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır):
1. `docs/planlar/KYR.md`, satır 97, 332 ve 888 (Ek 6 madde 5(a) taslağı) — izin adı `platform.assistants.manage` diye yazılmış, oysa böyle bir izin yok. Gerçek ad `studio.assistants.manage` (`backend/hisar_core/permissions.py:28`, `Perm.ASSISTANTS_MANAGE`). Tasarım D'de doğru sabit kullanılıyor (satır 550).
   - Karşılayan adım: adım 8. Ek 6 `docs/adr/README.md`'ye doğru izin adıyla işlenir; plan metni farkı `docs/denetim/<tarih>-yonetici-karar-KYR-izin-adi.md` kaydıyla belgelenir ve iletiye `Yönetici kararı:` satırı girer (ADR-102 madde 2 A).
   - Aynı ad docs/03'e, docs/05'e ya da ön yüz metinlerine de geçiyorsa (adım 6, 11, 12) her yerde `studio.assistants.manage` yazılır.
   - Teslimde `git grep -n "platform.assistants.manage"` boş dönmeli; kayıt dosyaları (`docs/planlar/`, `docs/denetim/`) bu aramanın dışında tutulur.

ÖNERİLER (karar etkilemez):
- Adım 10'daki kırmızı ara commit'i hat sonuna kadar kimse ayrı olarak push etmemeli; push TL isteğiyle hat sonunda yapılır. Teslim kapısında bu iki commit'in ardışık olduğu `git log` ile doğrulanacak.
