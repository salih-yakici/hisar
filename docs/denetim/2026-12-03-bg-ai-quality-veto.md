ai-quality veto kaydı: BG adım 3, read_tool_result metinleri (2026-12-03)

Veto: VAR, ŞARTLI. Aşağıdaki metin değişikliği yapılırsa ONAY. Kod ve dosya yazmadım.

Kapsam: Çalışma ağacındaki metinleri dosyada kendim okudum (dal claude/bg, commit edilmemiş hâli):
- backend/modules/harness/services/harness_tools.py:83-95: READ_TOOL_RESULT_SCHEMA
- backend/modules/harness/domain/context.py:16-24: compacted(), ref'li ve ref'siz iki biçim
- backend/modules/harness/services/tool_results.py: LISTING_HEAD

Karşılaştırdığım dosyalar: catalog/harness/system.md (v4) ve evals/compaction/scenarios.yaml, recall grubu. Bu grupta dolgu çıktılarının "Not:" satırları yakın ama yanlış değerler taşıyor (KX4-88271, 60 gün, 241, 381 gibi).

Gerekçe:

1. [YÜKSEK] Metin okumayı tetiklemiyor, caydırıyor (§11 veto, §13 RAG)
- Hedef uydurmayı düşürmek. "Önce" koşusunda uydurma 5/12, okuma 0.
- Uydurma modelin yakındaki "Not:" değerini aktarmasından geliyor.
- Ana açıklamada "ne zaman oku" diyen olumlu bir tetik yok. Buna karşılık iki caydırıcı cümle var: "yalnızca gerekiyorsa oku" ve "sığmazsa istek bağlam sınırını aşar".
- Yerel ve orta boy modeller böyle bir açıklamada caydırıcı cümleye ağırlık verir. Okuma 0 sürebilir.
- "Sığmazsa ... aşar" cümlesini model ölçemez. Yalnızca korku üretir; karakter sayısı zaten notta yazıyor.

2. [YÜKSEK] Karar anındaki metin yalnızca bilgi veriyor
- Model kararı yer tutucuyu görünce verir; yer tutucu "tamamı ... ile okunur" diyor ama yönlendirmiyor.
- Ayrıntı gerekiyorsa "tahmin etme, oku" yönlendirmesi kısa ve belirlenimci bir ek. Önek kararlılığını bozmaz: metin sabit, yalnızca ref, araç ve sayı değişiyor.

3. [ORTA] Özet kipinde ne zaman listeleneceği belirsiz
- Özetle çıkan sonucun yerinde not yok. Model ref'siz çağrıyı ancak açıklamadan öğrenebilir.
- Şu anki cümle listelemeyi bir yan özellik gibi anlatıyor; "özetten sonra ayrıntı gerekiyorsa ref'siz çağır" demiyor.

4. [DÜŞÜK] Tekrar okuma döngüsü
- Okunan sonuç da sonraki adımda kısaltılabilir: token_budget.py, READ_TOOL_RESULT için asıl aracın adıyla yer tutucu basıyor.
- Model aynı ref'i art arda okuyabilir. Kısa bir "art arda okuma" uyarısı yeter; okuma tavanını zaten araç çağrısı kısıtı tutuyor.

Diğer konular:
- system.md ile çelişki yok. "Doğruluk" bölümüyle ("uydurma") aynı yönde.
- system.md'ye satır eklemek gerekmiyor: plan dışı ve agent-engineer'ın yolu. Önerilen metin aynı kuralı araca taşıyor.
- Türkçe doğal. Uzunluk kabul edilebilir: ana açıklama 5 cümle.
- "Tarayıcı sayfaları saklanmaz; adresi yeniden aç" cümlesi doğru ve kalsın.

Şart: önerilen metinler (aynen ya da anlamı koruyarak)

Ana açıklama:
"Bağlam sınırı için kısaltılmış ya da konuşma özetiyle bağlamdan çıkmış önceki bir araç sonucunun tamamını olduğu gibi okur. Cevap için gereken bir değer (sayı, kimlik, tarih, koşul) böyle bir sonuçtaysa tahmin etme, başka çıktılardaki benzer değeri aktarma; önce bu araçla oku. Kısaltılan sonucun yerindeki notta ref, araç adı ve karakter sayısı yazar. Konuşma özetinden sonra önceki bir aracın ayrıntısı gerekiyorsa ref vermeden çağır: okunabilir sonuçlar başvuru, araç adı ve karakter sayısıyla listelenir. Tamamı bağlama geri gelir ve yer kaplar; yalnızca cevap için gereken sonucu oku, aynı sonucu art arda okuma. Tarayıcı sayfaları saklanmaz; gerekiyorsa adresi yeniden aç."

ref: değişiklik yok. "Okunacak sonucun başvurusu (nottaki ref= değeri). Boş bırakırsan okunabilir sonuçlar listelenir."

Liste başlığı:
"Okunabilir araç sonuçları (yalnızca cevap için gereken sonucu oku; tamamı bağlama geri gelir):"

Yer tutucu, ref'li:
"(önceki araç sonucu bağlam sınırı için kısaltıldı; içindeki ayrıntı gerekiyorsa tahmin etme, read_tool_result ile oku: ref=<id>, <araç>, <n> karakter)"

Yer tutucu, ref'siz:
"(önceki araç sonucu bağlam sınırı için kısaltıldı; ayrıntı gerekiyorsa read_tool_result aracını ref vermeden çağır, listeden seç)"

Not: Metin sabitlerine bağlı testleri metni değiştiren sahip günceller: agent-engineer, backend/tests/modules/harness/test_tool_results.py ve test_context_budget.py. Ölçüm betiği yer tutucudan bağımsız (afa68944), set değişmez.

Ölçüm şartı ("sonra" koşusu, sunucu, aynı set sürümü, make eval-compaction r=3; kapı kararı bu koşuyla):
- recall: uydurma 5/12'den açıkça aşağı (hedef ≤ 2/12), doğru ≥ 9/12 (gerileme yok), okuma > 0.
- retention: 12 olgunun tutması gerilemiyor. Gereksiz okuma yok: özet kipinde olgu sorularında read_tool_result çağrısı 0'a yakın. Raporda okuma sayısı grup kırılımıyla verilir.
- İstek başına bağlam aşımı (context_too_long) 0.
- Sonuç tutmazsa ilk şüphe istem metni değil, okumanın sonradan yeniden kısaltılması. Başarısız senaryolar kök neden tahminiyle agent-engineer'a devredilir.

Koşulan testler: koşulmadı. Ölçüm yerelde yapılmaz; bu bir metin onayı.
Doğrulanamayan risk: Önerilen "tahmin etme, oku" yönlendirmesi, kısaltılmış birden çok sonucu olan uzun koşularda gereksiz okumayı artırabilir. Bunu "sonra" koşusundaki okuma sayısı ve retention kırılımı gösterir. Önek önbelleği isabeti ayrıca izlenmeli (BG adım 5 panosu).

Dosyalar:
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/harness_tools.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/context.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/tool_results.py
- /Users/salihyakici/Documents/hisar/catalog/harness/system.md
- /Users/salihyakici/Documents/hisar/evals/compaction/scenarios.yaml
