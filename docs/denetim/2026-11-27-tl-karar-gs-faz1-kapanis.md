# TL kararları — GS Faz 1 hat incelemesi kapanışı

Tarih: 2026-11-27 · Bağlam: `docs/denetim/2026-11-27-gs-inceleme-faz1.md` (DÜZELTİLMELİ) ve tam koşudaki RLS kırığı.

1. Ortak RLS listesi. Soru: "… Önerim değişikliği geri almak; aynı iki RLS denetimi (bağlamsız sıfır satır, kurum
   yalnız kendi satırı) kendi DB testime taşındı. Bunu onaylıyor musun?" (seçenekler: "Geri al, kendi testinde
   (Önerilen)", "Listede kalsın"). TL'nin sözü (aynen): "Geri al, kendi testinde (Önerilen)". Karar:
   `tests/fixtures/db.py` main'deki hâline döner (`docs/denetim/2026-11-27-tl-karar-gs-fikstur.md` kararının yerine
   geçer); denetimler `tests/db/test_voice_call_outcomes.py`'de.
2. ADR-100 metni. Soru: "İnceleme ADR-100 metninde iki düzeltme önerdi … Bu iki düzeltme ADR'ye girsin mi?"
   (seçenekler: "İkisini de işle (Önerilen)", "Şimdi değil"). TL'nin sözü (aynen): "İkisini de işle (Önerilen)". Karar:
   md. 6 teslim anlamı (kayıt tekil, teslim en az bir kez) düzeltilir; md. 7 eki K10.
