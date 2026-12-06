# MY — adım 0 anayasa değişikliği incelemesi (auditor)

**Tarih:** 2026-12-06 · **Commit:** 33536106 (ADR-026 eki, ADR-099 ek 1, ANAYASA §13) · **Karar:** UYGUN. Ekler yürürlükte; adım 4 başlayabilir.

Yönetici notu: öneri 1 (public-api-engineer.md:162–163 satırı) adım 5 görev özetine not olarak yazılır; `.claude` değişikliği ayrı iş.

## Karar metni (aynen)

PLAN SÜRÜMÜ: `3353610662737223af1d7cf67b5bce15c6303fd8` — `docs/adr/README.md` (ADR-026 eki MY, ADR-099 ek 1), `docs/ANAYASA.md` (§13 › Uç nokta). Kaynak plan `docs/planlar/MY.md` (sürüm 2) @ `9172e8a17600bc00ddc1c8ac91e29530c8f565b5`, adım 0
KARAR: UYGUN
ÖZET: Üç metin plan taslağıyla (MY.md:562–616) birebir aynı. Fark üç tane, üçü de biçim ya da zorunlu ekleme: ADR-026 ekine TN2'nin istediği gerekçe paragrafı eklendi, "ADR-099 eki" başlığı "Ek 1" oldu, §13'teki iki parantez birleştirildi. İki ek de §10 biçimini taşıyor (karar, gerekçe, reddedilenler, geri dönüş koşulu). Muafiyet yalnızca model kataloğu adlarını kapsıyor ve kapı açmıyor. Her durum değişikliği yine plan, denetmen ve TL onayı istiyor (ADR-026 eki madde 7); emeklilik duyurusu ADR-099 madde 2 tablosunda kalıyor. ADR-095, ADR-099, §7.5, §13 ve §15 ile çelişki yok.

BULGULAR (önem sırasıyla):
Karar etkileyen bulgu yok.

Ölçüm ve kanıt:
1. Kayıt ve trailer (§10):
   - Commit iletisinde `TL onayı: 2026-12-06 — "Onaylıyorum (Önerilen)"` satırı var.
   - `python3 .github/scripts/tl_approval.py 933b01e5 33536106` → "1 commit denetlendi, 0 sorunlu", çıkış 0.
   - Commit yalnızca `docs/ANAYASA.md` (+1 −1) ve `docs/adr/README.md` (+66) dosyalarına dokunuyor.
   - `git diff 33536106 HEAD -- docs/ANAYASA.md docs/adr/README.md` boş.
   - `git diff 9172e8a1 33536106` yalnızca bu iki dosyayı ve tasarım kaydını gösteriyor; plan dosyası değişmemiş.
2. Plan taslağına sadakat:
   - ADR-026 eki (`docs/adr/README.md:1050–1086`): 1–7 arası maddeler, reddedilenler (6 kalem), geri dönüş koşulu ve geri alma cümlesi taslakla (MY.md:562–587) aynı.
   - TN2 karşılandı. Eklenen gerekçe paragrafı (:1067–1074) şu üç noktayı söylüyor:
     - durumun yeri neden `models.toml` (GPU sunucusu veritabanına erişmiyor; adın tek kaynağı, §7.5);
     - örtük rol düşürme neden reddedildi;
     - neden iki durum değil üç durum var.
   - Gerekçe yeni bir kural eklemiyor; maddelerle çelişmiyor.
   - ADR-099 ek 1 (`docs/adr/README.md:5047–5073`): maddeler, gerekçe, reddedilenler (5 kalem) ve geri dönüş koşulu taslakla (MY.md:588–613) aynı.
   - §13 (`docs/ANAYASA.md:903`) "(§15'e kaldırma koşuluyla; model kataloğu adları hariç, ADR-099 ek 1)" oldu. Taslaktaki "(model kataloğu adları hariç; ADR-099 eki)" ile anlamı aynı; fark yalnızca biçim. Yönetici kararı (A) kapsamında.
3. Muafiyetin kapsamı (inceleme maddesi 1):
   - İstisna ADR-099 madde 4'ün yalnızca istek tarafını ve yalnızca model kataloğu adlarını kapsıyor. Madde 2'nin duyuru kuralı ve madde 3'ün yanıt kuralı model adları için de geçerli.
   - Eşanlamlının yerine daha sıkı bir yol konuyor:
     - docs/03 duyurusu;
     - tarihte 410 `model_retired`, yerine geçen ad `details[0].issue`'da;
     - ekleme, açma, kapatma ve emeklilik için kısa plan, tasarım kapısı ve TL onayı. Kapı muafiyeti açıkça reddedilmiş (ADR-026 eki madde 7, reddedilenler 5. kalem).
   - Yoruma açık "gerekirse / uygun görülürse" türü bir ifade yok.
   - `customer = false` ve geçidin doğrudan uçları için davranış değişmiyor. Bu nedenle ADR-099 madde 2 kapsamında duyuru gerektiren bir kod değişikliği doğmuyor.
4. Çelişki taraması (inceleme maddesi 2):
   - ADR-095 madde 1 (`docs/adr/README.md:4625–4627`): 503 = "kurulumda kapalı" → `<servis>_disabled`. Beklemedeki model için `model_disabled` 503 seçimi buna uyuyor. `model_unavailable` 502 anlamını taşıdığı için reddedilmiş; doğru.
   - 410 durumunun depoda emsali var: `mcp_action_expired` 410 (docs/03:1420).
   - §7.5 (`docs/ANAYASA.md:470–471`, "rol → ad yalnızca `infra/models.toml`") ek 1'in gerekçesiyle uyumlu.
   - §15: ADR-099 madde 4'teki eşanlamlılar §15'e yazılıyor. Model adları muaf tutulduğu için §15'e yeni madde gerekmiyor. Madde 35 (ses kimliği) bu değişiklikten etkilenmiyor.
   - §10 muaf listesi ve §8 yığın tablosu değişmiyor. CLAUDE.md'de çelişen ifade yok. §17'ye taşınması gereken açık konu yok.
5. Yetenek iddiaları (§6, §12): ek 1'in reddedilenleri ve geri dönüş koşulu, LiteLLM'in takım izni reddini kancadan önce yaptığı iddiasına dayanıyor (`model_group_alias`, `deprecation_date`). Bu iddia tasarım kapısının 1. turunda birincil kaynakla doğrulandı (kayıt `docs/denetim/2026-12-06-my-tasarim-2.md` › Sürüm 2'deki yeni içerik). Bu turda yeni bir yetenek iddiası eklenmedi; yeniden ölçmedim.

Şartların durumu (önceki kayıt `docs/denetim/2026-12-06-my-tasarim-2.md`, UYGUN, TN1–TN7):
- TN2 (ADR-026 ekinde gerekçe paragrafı) → karşılandı (`docs/adr/README.md:1067–1074`).
- TN1 ve TN3–TN7 adım 1–7'ye ait; bu inceleme kapsamında değil, teslim kapısında doğrulanacak.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok (adım 0 için). Tasarım kaydındaki TN1 ve TN3–TN7 geçerli kalıyor.

ÖNERİLER (karar etkilemez):
- `.claude/agents/public-api-engineer.md:162–163` kuralı "istekte bir sürüm eşanlamlı (ANAYASA §15'e kaldırma koşuluyla)" diye istisnasız yazıyor. Satır "ANAYASA §13 › Uç nokta"ya başvurduğu ve anayasa geçerli olduğu için bağlayıcı bir çelişki değil. Ancak adım 5'te duyuruyu yazacak rol bu satırı okuyarak model adına eşanlamlı isteyebilir. Bir sonraki `.claude` değişikliğinde (TL onayı ve anayasa incelemesiyle) "(model kataloğu adları hariç, ADR-099 ek 1)" eklenebilir. Adım 5'in görev özetine de not olarak yazılmalı.
- `docs/03-api-sozlesmesi.md:2343–2345` aynı kuralı istisnasız yazıyor. Planın adım 5'inde "duyuru ve kural" olarak güncellenmesi var (MY.md:269). Teslimde bu cümleye bakılmalı.
- ADR-026 eki, ADR-026'nın kendi "**Geri dönüş koşulu.**" paragrafının (:1088) hemen önüne yerleştirilmiş. Bu sıra RR ekiyle aynı emsale uyuyor. Ancak ekin kendi "Geri alma:" cümlesinin hemen ardından gelince okuyucu o paragrafı eke ait sanabilir. Gelecek eklerde ADR'nin asıl paragrafından sonra yerleştirmek daha net olur.

Koşulan testler: `python3 .github/scripts/tl_approval.py 933b01e5 33536106` → çıkış 0, "1 commit denetlendi, 0 sorunlu". Bunun dışında yalnızca `git show`, `git diff`, `git grep` ve dosya okuma yaptım. Worktree'deki commit edilmemiş backend değişikliklerini (platform-engineer, adım 1) değerlendirmedim.
Doğrulanamayan risk: yok.
