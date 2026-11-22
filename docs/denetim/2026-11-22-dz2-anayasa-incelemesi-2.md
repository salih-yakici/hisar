# Anayasa incelemesi — DZ2 adım 1, ikinci tur (13500645)

Tarih: 2026-11-22

PLAN SÜRÜMÜ: `docs/planlar/DZ2.md` @ e85e17c7bf8f6c1606a6a90deb3877aa4104da76 (tasarım kapısı UYGUN: `docs/denetim/2026-11-22-dz2-v3-tasarim.md`).

İncelenen commit'ler:
- `13500645edc770f34f3b61f3aafe106d0fa726b3`: yalnızca `docs/ANAYASA.md` ve `docs/adr/README.md` değişiyor. İletide `TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."` satırı var.
- İlk tur `6bb5b442`; ilk tur kaydı `c5581fec` (`docs/denetim/2026-11-22-dz2-anayasa-incelemesi.md`).

Ön denetimler:
- `git diff c5581fec 13500645 -- docs/denetim/` boş; kayıt eklendiğinden beri değişmemiş.
- `git diff e85e17c7 13500645 -- docs/planlar/DZ2.md` boş; plan değişmemiş.
- Düzeltmeyi `git show 13500645` ile kendim okudum.

KARAR: **UYGUN**

ÖZET: İlk turun yedi şartının yedisi de karşılanmış. ADR-094'teki yanlış cümleler silinmemiş; yerinde işaretlenip ekte düzeltilmiş (ADR dosyasının kuralına uygun). Düzeltme yeni bir muafiyet ya da kapı atlatma yolu açmıyor:
- İzin listesine girdi eklemek ya da tavanı büyütmek ADR eki ve TL onayı istiyor.
- Açık listeyi değiştirmek anayasa değişikliği sayılıyor.
- Tabandaki bir girdiyi izin listesine taşımak §1.1 madde 5 (kuralı görünmez kılmak) sayılıyor.

DZ2 kod adımları (2–8) başlayabilir.

## Şartların durumu

1. **İzin listesi (ilk tur bulgu 1): karşılandı.**
   - §4.2 › Kod standardı'na bir paragraf eklenmiş: izin listesi kuralın parçasıdır, taban değildir. §1.1 madde 5'teki dinamik SQL listesi emsal gösterilmiş. Girdi eklemek ya da tavanı büyütmek ADR eki ve TL onayıyla yapılır.
   - Ruff'ta ayrı bir etiket tanımlanmış (`izin (ADR-094): <gerekçe>`). `test_ruff_baseline.py` tabanı ve izin listesini ayrı sayacak ve tavanı denetleyecek.
   - §15.32 şimdi "izin listesi dışında tam yasaktır" diyor.
   - ADR-094 ekindeki tavan tablosu kaynağıyla eşleşiyor:

     | Kural | Tavan / izin listesi | Kaynak |
     |---|---|---|
     | FBT001 / FBT002 | en çok 10 | DZ4 §E |
     | C901 / PLR0915 | en çok 4, dört dosya adıyla | DZ4 §E |
     | S7 | en çok 5 dosya | DZ4 §E |
     | Form | 3 dosya + `ActionNote` | DZ5 adım 8 (satır 297–314) |
     | S5 | `unsaved-guard` | DZ5 adım 3 (satır 151) |
     | S9 | izin verilen dosyalar | DZ2 B2 |
     | §7.18 | `roles.ts` | DZ2 C1 |

2. **Harness pydantic gerekçesi (bulgu 2): karşılandı.**
   - §4 paragrafı artık `BaseChatModel` / `ConfigDict` ve tipli araç argümanlarını gerekçe gösteriyor; `args_schema`'nın JSON şema sözlüğünü de kabul ettiği yazılmış.
   - Kaynak sürümü doğru: `backend/uv.lock:884-885` → `langchain-core` `version = "1.6.9"`.
   - ADR madde 3'teki eski cümle "(Yanlış gerekçe, ekle düzeltildi.)" diye işaretlenmiş.

3. **`pyright[nodejs]` gerekçesi (bulgu 3): karşılandı.** Ekte pyright-python README'sine dayanarak doğru mekanizma yazılmış: eksiz kurulumda nodeenv, `[nodejs]` ekiyle nodejs-wheel; npm paketi her iki durumda da çalışma anında indiriliyor. Madde 1'deki eski cümle işaretlenmiş.

4. **Boşaltan adımlar (bulgu 4): karşılandı.**
   - Backend numaraları DZ4 §E ile eşleşiyor (S5 → 6 ve 4; S9 → 6, 11).
   - Ön yüz numaraları DZ5 ile eşleşiyor (S1–S3 → 2, S4 / S5 → 3, S6 → 4, S9 / S10 → 5, S7 / S8 → 6, S11 → 1, 6, S14 → 7, form → 8, S12 / S13 / S16 → 11).
   - Boşaltan planı olmayan tabanlar (ruff `N`, `BLE001`, `evals/` 18, `infra/` 43, `tests/` girdileri) adıyla yazılmış: "Boşaltan plan yok — DZ2 teslim raporunda TL'ye; karar verilene kadar açık."
   - "Kurallar ve tabanları DZ2 adım 2–7 ile kurulur" cümlesi, ara dönemde var olmayan testlere yapılan atıfları açıklıyor.

5. **§7.18 kapsamı (bulgu 5): karşılandı.**
   - Ön yüz ve arka uç ayrılmış: ön yüzde yalnızca `roles.ts`; arka uçta `Role` enum'u veri olarak kullanılıyor (`users.py`, `with_role`).
   - Denetleyen testler adıyla yazılmış (`test_permissions.py` `ROLE_DATA` / `ROLE_AUTH`).
   - Ön yüz denetiminin "DZ2 adım 6 / 7 ile kurulur" olduğu ve bugünkü regex'in bu biçimi yakalamadığı açıkça belirtilmiş.
   - §4.2 tablosuna "Her iki taraf" satırı eklenmiş.
   - Arka uçtaki kullanım yerleri (`users.py:11,17`, `notification.py:43`, `provisioning.py:101`) bu metinle artık ihlal sayılmıyor.

6. **Bağlayıcı kaynak (bulgu 6): karşılandı.** Bağlayıcı liste §4 tablosu; `tests/arch_rules.py` onun makine kopyası. Listeyi değiştirmek anayasa değişikliği (ADR-094 eki). ADR madde 2'deki "tek kaynak" cümlesi ekle geçersiz kılınmış.

7. **§4.2 tablosu (bulgu 7): karşılandı.** S11'in otomatik kısmı ve S13 ön yüz satırına eklenmiş.

## BULGULAR

Yok.

## ÖNERİLER (karar etkilemez)

- **İzin etiketi ile plan B1 arasındaki fark:** Anayasa artık `test_ruff_baseline.py`'nin izin etiketini ayrı sayıp tavanı denetlemesini istiyor. DZ2 planı B1 ise yalnızca etiketten bağımsız taban sayımını tanımlıyor. İzin girdileri ilk kez DZ4'te doğacak. Ayrı sayım ya DZ2 adım 3'te kurulmalı (teslim raporunda sapma olarak yazılır) ya da DZ4'te, ilk izin girdisinden önce. Bu sıranın teslim raporunda TL'ye yazılması önerilir.
- **İnceleme yolu:** İzin listesi değişikliği "ADR eki + TL onayı" ile yapılıyor; açık liste değişikliği ise "anayasa değişikliği" sayılıyor. İkisi farklı düzeyde. §10'un muafiyet maddesi ADR commit'ini de inceleme kapsamında tuttuğu için şimdilik yeterli. İleride izin listesi ekinin de denetmen incelemesinden geçtiği tek bir cümleyle açıkça yazılabilir.
- **İlk turdan kalanlar:** Kök listedeki ölü adlar (`egress`, `ops_main`, `ops_dependencies`) ve `hisar_core.metrics` / `service_token` / `errors` üzerinden services'e dolaylı fastapi bağımlılığı. Geçerliliğini koruyor; karar etkilemez.

## Kaynaklar

- `git show 13500645`; `git show 6bb5b442`; `git diff c5581fec 13500645 -- docs/denetim/` (boş); `git diff e85e17c7 13500645 -- docs/planlar/DZ2.md` (boş)
- `docs/denetim/2026-11-22-dz2-anayasa-incelemesi.md` (ilk tur)
- `docs/planlar/DZ4.md` §E (satır 686–708); `docs/planlar/DZ5.md` satır 142, 151, 283–318
- `backend/uv.lock:884-885` (`langchain-core` 1.6.9)
- https://github.com/langchain-ai/langchain/blob/master/libs/core/langchain_core/tools/base.py
- https://github.com/RobertCraigie/pyright-python/blob/main/README.md
