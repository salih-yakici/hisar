PLAN SÜRÜMÜ: `2ce9580d1ca86e4cf48b85a7a2781bf6c0aedf85` — `docs/planlar/RM.md` (sürüm 3)
KARAR: UYGUN
ÖZET: Sürüm 3'ün tek değişikliği (adım 4 › değerlendirme fabrikası maddesi ve dosya listesinde bir satır) port enjeksiyonudur. `build_eval_runner`'a isteğe bağlı `search=` ve `library=` eklenir; verilmezse bugünkü sahteler kurulur. Sahiplik, katman ve test planı uygun. Sürüm 2'nin geri kalanı değişmedi; sürüm 2 kaydının (`docs/denetim/2026-11-24-rm-v2-tasarim.md`, UYGUN) değerlendirmesi geçerli.

Ön koşullar:
- Commit iletisinde `TL onayı: 2026-11-24 — "fabrika düzeltmesini plana ekle."` satırı var.
- `git diff 2ce9580d -- docs/planlar/RM.md` boş.
- `git diff d0115916 2ce9580d -- docs/planlar/RM.md` yalnızca üç yerde değişiklik gösteriyor: Durum satırı, dosya listesinde bir satır ve adım 4'te bir madde.

Değişikliğin denetimi:
- §1.1 ve §4.2 (yama, bayrak parametresi): `backend/apps/agent_service/dependencies.py:211-251` bugün `_NoSearch` ve `_NoLibrary`'yi sabit kuruyor (satır 248). Değişiklik, `AgentRunner`'ın zaten aldığı iki portu (`SearchGateway`, `Library`) dışarıdan verilebilir kılıyor. Bu davranış seçen bir bayrak değil, bağımlılık enjeksiyonudur (§5 SOLID D: servis Protocol'e bağlı, somut sınıf bağlamada). Varsayılan aynı kaldığı için mevcut tüketiciler etkilenmiyor (`backend/tests/test_eval_patterns.py:155-182`, evals/patterns).
- §6.1 Ç4 (tek giriş yolu): değerlendirme aynı `AgentRunner` motorundan geçmeye devam ediyor; ayrı kod yolu açılmıyor.
- §11 ve team-workflow (sahiplik): `backend/apps/agent_service` agent-engineer'ın; adım 4'ün sahibi de agent-engineer. Test `backend/tests/agent_service/` altında; sahibi test edilen kodun sahibi.
- §9 (test planı): davranış ölçülüyor. Verilen sahte arama motorda kullanılıyor ve ön arama kaynak üretiyor; verilmeyince "koleksiyon yok" davranışı aynen kalıyor. Birim seviyesi, sahte portlarla; E2E yok.
- §7: yeni kısıt, sır, loglama ya da dış yüz değişikliği yok.
- Amaç: ölçüm adımının (adım 8) routed ve always kiplerini ölçebilmesi için gerekli. Kapsam genişlemesi değil, planın kendi kabul ölçütünün ön koşulu.

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt varsa): Sürüm 2 kaydı UYGUN, şartsız. Sürüm 1'in yedi şartı sürüm 2 kaydında karşılandı olarak yazıldı; sürüm 3 bunlara dokunmuyor.

TESLİM KAPISINA NOT (bu kararı etkilemez; teslim kapısında ölçülecek):
- Adım 8 commit'i `0c66dc0f` (`Denetim: …rm-v2-tasarim.md @ d0115916`) iki dosyaya dokunuyor ama bunlar sürüm 2 ve sürüm 3'ün dosya listesinde ve adım 8 maddesinde adıyla yok:
  - `evals/engine_bench.py` (+79/-? satır: `FixedSearch`, `FixedLibrary`, `run_retrieval`).
  - `backend/tests/test_eval_retrieval.py` (yeni, 144 satır). Plan adım 8 testi için "`backend/tests/test_eval_patterns.py` deseni — dosya test-engineer'ın; ekleme onunla (danışılan)" diyor. Kök `test_*.py` team-workflow matrisinde test-engineer'ın yoludur; "Değişikliği yapan sahip kendi değişikliğinin testini, test hangi dizinde olursa olsun yazar" kuralı yazmaya izin verir, ama danışma kayda geçmeli.
  Teslim kapısında bu iki dosya "kapsam planla aynı mı" (§10, §13) sorusuyla ölçülecek. Planın bunları açıkça listelemesi teslim kapısı bulgusunu önler.
- `evals/engine_bench.py:244-246` henüz var olmayan `build_eval_runner(..., search=, library=)` parametrelerini çağırıyor. Adım 4 gelene kadar HEAD'deki ölçüm kodu çağrılınca TypeError verir. CI'nin içe aktarma testi bunu yakalamıyor; sürüm 3 maddesi de bunu söylüyor. Aşama içinde kabul edilebilir; adım 4 commit'inden önce push olmamalı (§10 zaten yasaklıyor).
- Commit'ler kayıtlara şöyle bağlanacak: d0115916'ya atıf yapan adım commit'leri (1, 2, 8) sürüm 2 kaydına bağlı. Plan o commit'lerden sonra değiştiği için `tl_approval.py` onları kendi atalarına göre doğrular. Bundan sonraki adım commit'leri `Denetim: docs/denetim/2026-11-24-rm-v3-tasarim.md @ 2ce9580d…` satırını taşımalı. Teslim kapısı `git diff 2ce9580d -- docs/planlar/RM.md` boşluğunu ölçecek.

ÖNERİLER (karar etkilemez):
- Durum satırı iki sürümün metnini art arda taşıyor ("… (3. tur) bekliyor. Sürüm 2 (2026-11-24). Sürüm 1 …", ve hâlâ "TL'ye gösterilecek"). Bir sonraki plan dokunuşunda tek sürüme sadeleştirilsin. Şimdi değiştirmek plan sürümünü değiştirir.
- Fabrika imzasında parametreler port Protocol'leriyle tiplensin (`SearchGateway | None`, `Library | None`), satıcı tipi sızmasın (B5). Varsayılan `None` ise sahte, `search or _NoSearch()` biçiminde, tek satır.
