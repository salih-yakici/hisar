# KSD adım 9a — anayasa değişikliği incelemesi (ADR-104 Ek 4), denetmen kararı (aynen)

PLAN SÜRÜMÜ: `d92679e9d521dbf1a840189c0d78aa8e0b06a158` — `docs/planlar/KSD.md` (sürüm 2)
KARAR: UYGUN
ÖZET: Adım 9a (ADR-104 Ek 4, commit `605bfdd842684950a6929c01326f5ad38ad297ad`) için anayasa değişikliği incelemesi yapıldı. Ek metni plandaki taslağın aynısı, kapı daraltan ya da muafiyet açan bir ifade içermiyor, ADR biçimi tam ve hiçbir metinle çelişmiyor.
BULGULAR (önem sırasıyla): yok.

İnceleme (§10 › Anayasa, yığın ve rol dosyası değişikliği):
- **Metin ve kapsam:**
  - Commit'in değiştirdiği tek dosya `docs/adr/README.md`; 15 satır ekleniyor, silinen satır yok.
  - Ek, dosyanın sonuna, son ADR olan ADR-104'ün (satır 5405) altına giriyor.
  - Başlık satırı (kaynak, kayıt ve TL kararı atıfları) çıkarılıp boşluklar normalize edildiğinde gövde, `git show d92679e9:docs/planlar/KSD.md` içindeki ek taslağıyla bayt bayt aynı (`cmp` sonucu "AYNI").
  - Başlıkta atıf yapılan kayıt `docs/denetim/2026-12-10-ksd-tasarim-3.md` mevcut ve `KARAR: UYGUN` içeriyor.
- **TL onayı:** Commit iletisinde `TL onayı: 2026-12-10 — "Onaylı (Önerilen)" (KSD sürüm 2; ADR-104 eki taslağı gösterilerek onaylandı)` satırı var. TL, ek taslağını sürüm 2 onay commit'inde (`d92679e9`) açıkça görmüştü. Commit yalnızca ADR değiştirdiği için `Denetim:` satırı istenmez (§10 muafiyeti).
- **Madde 1, kapı atlatma:** `skip` iddiası girdinin anlam denetimini kapatıyor. Ancak:
  - Bu iddia yalnızca harness'ın kasada imzaladığı belirteçten okunuyor. Madde 9 değişmedi: müşteri başlığı ya da geçersiz belirteç yok sayılıyor.
  - Kural katmanı her durumda koşuyor.
  - Aynı sınıfta bir yol zaten yürürlükte: `semantic: false` iddiası. Yeni bir muafiyet ya da yoruma açık ifade eklenmiyor.
  - İddiası olmayan çağrıda bugünkü kural açıkça yazılı.
- **Madde 2, çelişki:**
  - Ek; madde 9 (güven), ANAYASA §2 (guard satırı), `CLAUDE.md` ve `.claude/skills/team-workflow` ile çelişmiyor.
  - `docs/05-litellm-gateway.md:70` ("son kullanıcı iletisi") alan belgesi; plan bunu adım 10'da güncelliyor. Bu bir çelişki değil, yürürlük sırası gereği bekleyen belge güncellemesi.
- **Madde 3, yığın:** §8 tablosu, compose, bağımlılık ve CI dosyaları değişmiyor.
- **Madde 4, yetenek iddiaları:** LangChain'in `model_settings` kanalı (`langchain/agents/factory.py:1448-1491`) ve belirteç düzeneği 1. turda birincil kaynaktan doğrulandı.
- **Madde 5, ADR biçimi:** Karar, gerekçe, reddedilenler ((a) Redis ile tekilleştirme, (c) ön aramayı soru önüne almak, işaret tanıma) ve geri dönüş koşulu yazılı.
- **Madde 6, §17:** Taşınması gereken açık konu yok.

Yürürlük sonrası: Ek bu commit'le yürürlükte. Tasarım kaydı 3'teki teslim notu 3 bu commit için karşılandı. Adım 10 ve 11'in commit'leri `605bfdd8`'in ardılı olmalı.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok. Bu inceleme yeni not getirmiyor; tasarım kaydı 3'teki 1, 2 ve 4 numaralı notlar aynen geçerli.
ÖNERİLER (karar etkilemez): yok.
