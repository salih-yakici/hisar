PLAN SÜRÜMÜ: `ba55a76b120c70abb5535a282712d0580e60855f` — `docs/planlar/AKT.md` (sürüm 2)
KARAR: UYGUN
ÖZET: Sürüm 2, 1. tur kaydının iki bulgusunu da ölçülen hâliyle plana işledi; üç öneri de işlendi. `git diff 873e5f3b ba55a76b -- docs/planlar/AKT.md` yalnızca Durum, Sıra ve çakışma, kıyas paragrafı, Ölçüm 4–5, K3, K4 ve yeni şart tablosuna dokunuyor. Tasarım, adımlar, test planı, dosya listesi ve etki tablosunun satırları değişmedi, bu yüzden 1. turdaki doğrulamalar geçerli kalıyor. Plan commit'inin iletisinde `TL onayı: 2026-12-02 — "Onayla (Önerilen)"` satırı var.
BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-12-02-akt-tasarim.md`, plan 873e5f3b, ŞARTLI UYGUN):

| Şart / öneri | Durum | Kanıt |
|---|---|---|
| Bulgu 1: önceki RM kıyası raporun ürettiği satırlara göre yazılmalı | Karşılandı | Kıyas paragrafı yeniden yazıldı: eski raporla kıyaslanabilenler chat / fact / follow satırları ve auto / routed sohbet ölçütleri. "Tuzakta eski–yeni kıyas raporda yoktur" (eski 8, yeni 16 senaryonun toplamı; kaynak `retrieval_report.py:40–56`). Grup kırılımı yalnızca always için, Bekçi tablosunda. Eski setle tuzak kıyası için iki yol yazıldı: `-n 29` ya da Langfuse öğe kimliği. Kontrol ettim: `infra/Makefile:204` yalnızca `r` ve `mode` geçiriyor, bu yüzden planın "Makefile dışından, `PYTHONPATH=.:../evals`" notu doğru. `matrix`'in `[: n]` öneki eski 29 senaryoyu veriyor (`run_retrieval.py:98`). |
| Bulgu 2a: AKK etki haritasında güncellenecek satırlar eksiksiz listelenmeli | Karşılandı | Sıra ve çakışma ile K4'te 133, 140 ve 147 numaralı satırlar ayrı ayrı yazıldı; her biri için neyin değişeceği ve yeniden ölçüleceği belirtildi. Atıflar `claude/akk:docs/planlar/AKK.md` 133, 140 ve 147. satırlarıyla tutuyor. |
| Bulgu 2b: bağlama testi AKK adım 3'e değil, sürüm 5'teki bir adıma girmeli | Karşılandı | K3'e "AKK adım 3 commit'li (8128f685) … AKK sürüm 5'te ayrı adım ya da adım 7 (ai-quality) kalemi" yazıldı. K4'e "Adım 7'ye K3'teki bağlama testi kalemi eklenir" maddesi girdi. |
| Öneri: Durum satırındaki "TL onayı: —" ve tekrarlanan ifade | İşlendi | Durum satırı yeniden yazıldı, çelişki kalktı. |
| Öneri: şablon sürüm farkı notu | İşlendi | Doğrulama › Ölçüm 4. |
| Öneri: "sonra" koşusunda Bekçi tablosunun elle okunması | İşlendi | Doğrulama › Ölçüm 5. |

ÖNERİLER (karar etkilemez):
- K4'teki AKK satır numaraları (133, 140, 147) AKK @ 77fb6c4e sürümüne göre yazılı. AKK sürüm 5'te bu satırlar kayabilir. Uygulayan ajanın ve AKK denetiminin bunları güncel HEAD'de yeniden ölçmesi zaten §10 gereği; plan da bunu yazıyor.

Dosya: /Users/salihyakici/Documents/hisar/.worktrees/akt/docs/planlar/AKT.md
