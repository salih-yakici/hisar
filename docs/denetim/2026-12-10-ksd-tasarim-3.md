# KSD tasarım kapısı (3. tur) — denetmen kararı (aynen)

PLAN SÜRÜMÜ: `d92679e9d521dbf1a840189c0d78aa8e0b06a158` — `docs/planlar/KSD.md` (sürüm 2)
KARAR: UYGUN
ÖZET: 2. turda kalan tek şart karşılandı. Sürüm 2 TL'ye gösterildi ve onaylandı; onay commit'inde plan içeriği değişmedi. Tasarım bulgusu kalmadı. Sürüm 1 kaydının teslim notları plan maddesine dönüştü (adım 3 ve adım 8b).
BULGULAR (önem sırasıyla): yok.
Şartların durumu (önceki kayıtlar `docs/denetim/2026-12-10-ksd-tasarim.md` @ 9ae00159 ve `docs/denetim/2026-12-10-ksd-tasarim-2.md` @ edad80bd):
- 2. tur şartı: sürüm 2 TL'ye gösterilmeli ve bu sürüme özgü bir onay commit'i atılmalıydı. Karşılandı.
  - Kanıt 1: commit `d92679e9` iletisinde şu satır var: `TL onayı: 2026-12-10 — "Onaylı (Önerilen)" (KSD sürüm 2: ADR-104 eki reddedilenler ve geri dönüş koşulu, adım 10 düşüş kuralı, dış akış engel çerçevesi)`.
  - Kanıt 2: `git diff fe143702 d92679e9 -- docs/planlar/KSD.md` yalnızca dosya başındaki durum ve onay satırlarını değiştiriyor. Teknik ek, adımlar, etki haritası ve ADR-104 ek taslağı fe143702 ile birebir aynı.
  - Kanıt 3: `fe143702..d92679e9` aralığında yalnızca iki commit var: edad80bd (2. tur kaydı) ve d92679e9 (onay commit'i).
- 1. tur şartları (dış akış engel çerçevesinin etki haritasına girmesi; ADR-104 ekinin biçimi) ve önerileri: 2. turda içerik olarak karşılanmış bulunmuştu. O içerik bu sürümde değişmeden duruyor.
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır):
1. Adım 3 — `backend/tests/test_eval_patterns.py:272` beklentisi yeni düzene çevrilmeli: not, sorudan hemen önce. Dosyanın sahibi başka olduğu için iki şey gerekli: bu commit'ten önce `docs/denetim/README.md` adlandırmasıyla yazılmış bir yönetici kararı kaydı ve commit iletisinde `Yönetici kararı:` satırı.
2. Adım 8b — `backend/tests/agent_service/api/test_chat_api.py` dosyasına dış uçta `side` ayrıntısını doğrulayan durum eklenmeli: akışsız durumda `input`, akışta `output`. Commit'te public-api-engineer onayı bulunmalı.
3. Adım 9a — ADR-104 eki, plandaki taslağın aynısı olarak (reddedilenler ve geri dönüş koşulu dahil) TL onaylı commit'le adım 10'dan önce yürürlüğe girmeli. Ardından anayasa değişikliği incelemesi yapılmalı. Ek yürürlüğe girmeden adım 10 ve 11'in commit'leri atılmamalı.
4. Adım 10 — `judge` kipinde `text_roles` satır sayısı tutmazsa bugünkü `ends_with_user` kuralına düşülmeli. Bunu doğrulayan test zorunlu: satır sayısı tutmayan, `judge` kipli ve araçla biten bir istekte araç sonucu yargıca gitmemeli. Adım 10 ve 11'de security danışması kaydı olmalı.
ÖNERİLER (karar etkilemez): yok.
