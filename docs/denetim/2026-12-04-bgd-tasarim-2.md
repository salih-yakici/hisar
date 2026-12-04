PLAN SÜRÜMÜ: `451a59e10d0815046e9f60c77280011b6b90b9cf` — `docs/planlar/BGD.md` (sürüm 2)
KARAR: UYGUN
ÖZET: Sürüm 2 dört şeyi değiştiriyor: B'yi daraltıyor ("son tur sığıyorsa korunur, sığmıyorsa bugünkü kural, hata yok"), `test_eval_compaction` için adım 3a'yı ekliyor, adım 8'i %40 ve %60 ile iki ölçüme çeviriyor ve adım 4'te çıkan iki testi plana bağlıyor. Hepsi TL onayıyla (`TL onayı: 2026-12-04 — "Sürüm 2: B daralır, %40 ve %60 ölçülür (Önerilen)"`). Anayasa ihlali yok. Test beklentisi değişiklikleri zayıflatma değil; ölçümle doğrulandı. Kalan küçük konular teslim notudur.
BULGULAR (önem sırasıyla): yok. Plan sürümü gerektiren bulgu çıkmadı. Teslim notları ADR-102 madde 2 (A) türündedir.

Yöneticinin sorularına yanıt (kanıtla):
1. **Dar B'nin iki aday sırası (§1.1, §6) uygun, yama değil.**
   - Sıralama bugünkü kuralla aynı: kesme en eskiden başlıyor ve son turun iletileri her zaman daha yeni.
   - `context_too_long` koşulu da aynı: yalnızca en son `ToolMessage` tek başına sığmazsa.
   - Tek fark ikinci sıranın hedefi. Bu sıra kademe hedefine (`target`) değil bütçeye kadar keser. Özet yokken (`step = 0`) `target == budget` olduğu için davranış birebir bugünkü gibi.
   - Kademe açıkken son turdan daha az kesilir. Kesilen iletiler isteğin sonunda olduğu için önek önbelleğinin korunan kısmı değişmez. Sonraki çağrıda o tur artık son tur değildir ve birinci sırada kademe kuralına girer.
   - Sayfa 1'deki "bugünkü kurala dönülür" cümlesi hedefi sabitlemiyor; teknik ek hedefi gerekçesiyle yazıyor. TL'nin "son tur sığdığı sürece korunur" amacıyla uyumlu.
   - `test_compact_tool_results_spares_latest` şu mesajlarla elle izlendi: `[H, T1, AI, T2, T3]`, bütçe 3000. Birinci sıra T1'i keser; son tur (yaklaşık 4000) sığmaz; ikinci sıra T2'yi keser. Sonuç `n == 2`, yalnızca T3 aynen kalıyor. Bu, `backend/tests/modules/harness/test_context_budget.py:31–39`'daki özgün beklentinin aynısı; sürüm 1 kodundaki `n == 1` değişikliğinin geri alınması doğru.
2. **Adım 3a'daki `(3,2,0,0)` → `(3,1,0,0)` değişikliği zayıflatma değil.** `scratchpad/bgd_v2/probe.py`'yi kendim koştum:
   - main 7ca0bc78, kurulu kısıtlar: `(3,2,0,0)`, önek `[False, True]`, iki yer tutucuyla aynı.
   - main 7ca0bc78, özet kapalı (`trigger_pct = 0`): `(3,1,0,0)`, `[False, True]`, iki yer tutucuyla aynı.
   - Çalışma ağacı (sürüm 1 kodu), kurulu kısıtlar: `(3,0,2,0)` ve önek `[True, True]`. Kesme kalmadığı için testin amacı düşüyor.
   - Çalışma ağacı, özet kapalı: `(3,1,0,0)`, `[False, True]`, `FIXED` ve `ref=c1` metinde.
   - Değişiklik bu yüzden A'nın gerçek sonucundan doğuyor ve testin amacını koruyor: kesme var, iki yer tutucuyla aynı sayılıyor. Kesin eşitlik, `FIXED` / `ref=c1` ve önek assert'leri aynen kalıyor. Kademe davranışı zaten `test_context_budget.py`'deki kademe testlerinde ölçülüyor.
   - Sahiplik doğru: dosya test-engineer'ın; ai-quality onayı commit'te.
3. **`test_long_history_is_windowed_and_reported`:** çalışma ağacında (`test_agent_runner.py:1170–1183`) assert'ler aynı, yalnızca `context_summary_trigger_pct = 0` eklendi. Düşen örtük özellik ("özet tetiklenmez"), A'nın planlanan ve Riskler'de yazılı sonucu: durumsuz kanalda ilk çağrıda özet.
4. **Adım 8'de %60 için `limits.toml`'u geçici değiştirmek kurallara uygun.**
   - Ölçüm betikleri sunucudaki çalışma kopyasının dosyasını süreç içinde okuyor: `evals/patterns/run_eval.py:46` `LIMITS`; `evals/compaction/run_eval.py:250,264` `patterns.LIMITS`; Makefile `eval-*` hedefleri `cd ../backend && $(EVAL_PY) …`.
   - Commit ve kod yok; değer `BOUNDS` (10–60) içinde.
   - Risk tek: pencere açıkken bir servis yeniden kurulursa canlı kurum varsayılanı 60 olur. Teslim notu 4 bunu kapatır.
5. **Etki haritası yeniden ölçüldü** (`git grep`):
   - `summary_keep_tokens`: `context_summary.py:116,132` ve `test_tool_results.py:18,117,274`.
   - `PARALLEL_THEN_ONE`: yalnızca `test_eval_compaction.py:64,114,148,151`. Satır 114'teki senaryo küçük (`size=50`) ve etkilenmiyor.
   - `engine_bench.run_scenario`'yu kurulu `limits.toml` ile koşan testler (`test_eval_patterns.py:202,240,266`) adım 4'ün hedefli koşusunda.
   - `tl_approval.py:105` plan farkını her commit'in kendisine göre denetliyor. Bu yüzden sürüm 1 kaydıyla atılmış adım 1, 2, 3 ve 5 commit'leri geçerli kalıyor.

Şartların durumu (önceki kayıt `docs/denetim/2026-12-04-bgd-tasarim.md`, UYGUN, şart yoktu):
- Sürüm 1'in teslim notları 1 ve 2'nin karşılandığı 7284f098 ve fe1c30fa iletilerinde yazıyor; doğrulaması teslim kapısında.
- Notlar 3–6 geçerliliğini koruyor. Not 4 sürüm 2'de sadeleşti: `spares_latest` özgün beklentisine dönüyor, assert'ler aynen kalıyor.

TESLİM NOTLARI (teslimde doğrulanır):
1. B'nin ikinci sırasının hedefi bütçedir, kademe değil (plan › Tasarım › B).
   - Bu farkı `docs/07-ajan-katmani.md`'deki B cümlesi açıkça yazar.
   - Planlanan "paralel sonuçlar birlikte sığmıyorsa" testi bir `step > 0` durumunu da kapsar: son turdan bütçeye sığacak kadar kesilir, kademe katına kadar değil.
   - Karşılayan: adım 4 (agent-engineer).
2. Son `AIMessage` yoksa sürüm 2'ye göre ikinci sıra uygulanır: son `ToolMessage` hariç, en eskiden.
   - Çalışma ağacındaki `token_budget.py`'de `max(..., default=0)` bu durumda hiç aday bırakmıyor; adım 4'te sürüm 2'ye göre düzeltilir.
   - Plandaki "davranış bugünküyle aynıdır" cümlesi yalnızca `step = 0` için doğru. Docstring ve belge bu durum için "aynı" demez, ya da kademe farkını yazar.
3. Çalışma ağacındaki docstring'ler sürüm 1 kuralını yazıyor: `token_budget.py:30` ("son turun bütün araç çıktıları korunur") ve `harness.py` `BudgetEdit`. Adım 4'te sürüm 2 kuralına göre yazılır (sürüm 1 not 3'ün devamı).
4. Adım 8, %60 penceresi:
   - Çalışma kopyasında yalnızca `context_summary_keep_pct` satırı değişir.
   - Pencere boyunca `make up-app` ya da servis yeniden başlatma yapılmaz.
   - Koşudan sonra `git checkout -- infra/limits.toml` çalıştırılır.
   - Rapor `git diff --exit-code infra/limits.toml` çıkış kodunu (0) ve iki değerin koşu zamanlarını yazar.
5. Adım 3a'daki geçici `limits.toml` koşu anında `LIMITS`'ten türetilir: dosya okunur, yalnızca `context_summary_trigger_pct` satırı 0 yapılır. Elle kopyalanmış sabit dosya kullanılmaz; böylece adım 7'deki anahtar kaldırma testi bozmaz. Commit iletisinde ai-quality onay satırı bulunur.

ÖNERİLER (karar etkilemez):
- Plan dosyasının Durum satırı "TL kararı bekleniyor" diyor, oysa commit'te TL onayı var. Bağlayıcı kanıt commit iletisi; sürüm 3 olursa satır düzeltilebilir.
- Adım 8 raporu %40 ile %60'ın yanında, %60'ta özet + kalan kısmın eşiğe yaklaşmasını da verebilir: 1500 + yaklaşık 4000, eşik yaklaşık 6665. Ayrıca durumsuz kanalda ilk çağrıdaki özet gecikmesini ayrı sütunda göstermek varsayılan kararını kolaylaştırır.
- Değer ölçümü için `engine_bench` kısıt yolunu argüman olarak alabilir; bu, çalışma kopyasını değiştirmeyi gereksiz kılar. Ancak ayrı bir ai-quality işidir ve bu plana girmez.

Koşulan testler: `scratchpad/bgd_v2/probe.py`, main (7ca0bc78) ve `wt-bgd` çalışma ağacında → ikisi de çıkış 0. Çıktılar yukarıda (yöneticinin sorularına yanıt, madde 2). pytest koşulmadı (tasarım kapısı).
Doğrulanamayan risk: kabul ölçütleri ve %40 / %60 seçimi yalnızca adım 8'deki sunucu ölçümüyle doğrulanabilir. Modelsiz "thorough" benzetimi %40'ta doğru 0/4 gösteriyor.
