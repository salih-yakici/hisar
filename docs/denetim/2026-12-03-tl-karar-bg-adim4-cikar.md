TL kararı — BG adım 4 kapsamdan çıkar, plan docs/planlar/BG.md sürüm 4 @ 58874a82

Karar (TL, 2026-12-03): "Yapılmasın (Önerilen)" — adım 4 (başlıklı özet istemi, K7 yedi başlık) yapılmaz.

Gerekçe: "önce" ölçümünde (make eval-compaction r=3, 2026-12-03; ayrıntı docs/denetim/2026-12-03-tl-karar-bg-adim5-kapi.md) bugünkü dört başlıklı özet istemi 36/36 olguyu (%100, yedi türün hepsi) tuttu; değişiklik bu sette iyileşme gösteremez, yalnızca gerileme riski taşır. Az kod (§6).

Yeniden açma ölçütü: daha zor bir sette (uzun görev, çok turlu koşullar) eval-compaction özet tutmasında olgu kaybı görülürse ayrı plan.

Etki: K7 düşer; adım 4'ün dosyaları (context_summary.py istemi, ilgili testler, ai-quality veto kaydı) değişmez. Adım 3 ve 5 planlandığı gibi.
