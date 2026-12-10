# KSD2 tasarım kapısı (1. tur) — denetmen kararı (aynen)

PLAN SÜRÜMÜ: `340bc6344f03cc5034fa25ac23616cf8365e74cd` — `docs/planlar/KSD2.md` (sürüm 3)
KARAR: ŞARTLI UYGUN
ÖZET: K1 (`keep` koşu başına), K2 (taraf), iddia adları ve K3 (`x-` öneksiz başlık) birincil kaynakla doğrulandı. Bu kısımlarda yama bulmadım. Tek (C) bulgu K4'te: `current_time` aracı `GROUNDED_WITHOUT_SOURCES` listesine ekleniyor. Bu, bütün doküman asistanlarında kaynaksız cevap korumasını koşu boyunca kapatıyor. Doğan risk Sayfa 1'de ve Risk listesinde yazılı değil, saat sorusu için de gerekli değil. Öteki eksikler (A) türünde. Plan sürümü gerektirmiyorlar; UYGUN kararında TESLİM NOTU olurlar.

BULGULAR (önem sırasıyla):

1. [ANAYASA §10 › ADR-102 madde 2 (C) güvenlik ve veto alanı; §11 ai-quality veto; §12 amaç sapması] `docs/planlar/KSD2.md:386-387` (Tasarım E), `:117` (kabul 5), adım 12 — `current_time` aracı `grounding.GROUNDED_WITHOUT_SOURCES` listesine ekleniyor.
   Kanıt: `backend/modules/harness/domain/grounding.py:45-46`'da `ungrounded = needs_documents and _guarded(...) and searched(steps) and not _anchored(steps)`. `_anchored` (`:30-32`) koşudaki herhangi bir başarılı adıma bakar, cevaba değil. `current_time` her çalıştırmada ve her asistanda bulunacak. Doküman araması boş dönüp model ayrıca saate baktığında sabit "bulunamadı" cevabı devreye girmez ve uydurma cevap geçer. Örnek soru: "yarın saat 14'teki toplantı için izin politikası ne?". Bugün bu açık yalnızca `calculate` aracını seçmiş asistanlarda var; plan onu bütün doküman asistanlarına yayıyor.
   Saf saat sorusu için ekleme gereksiz. `auto` kipinde arama koşmazsa `searched` yanlış olur, koruma zaten uygulanmaz. `always` kipinde AKK ön kararı (`needs_documents`) karar verir. Ekleme olmadan doğan tek bedel şu: arama koşmadığında `undecided` (`:49-54`) akış metnini ileti bitene kadar tutar. Bu bir engel değil, yalnızca bekletme.
   Bu yan etki Sayfa 1'de, Risk listesinde ve docs/07 › Kaynaksız cevap paragrafında (`docs/07-ajan-katmani.md:126-130`, dayanaklı adım listesi) yok.
   Düzeltme (iki yoldan biri, planın yeni sürümünde):
   (a) `current_time` listeye eklenmez. Kabul 5'teki "kaynak korumasını tetiklemez" ölçütü mevcut yolla kanıtlanır. Gerçek motor testinde iki koşu olur: `auto` kipinde yalnızca saat aracı çağrılır ve sabit cevap dönmez; `always` kipinde `needs_documents=HAYIR` iken sabit cevap dönmez. Bunlara karma durumun testi eklenir: arama boş, saat aracı çağrılmış, sabit cevap döner. Akışta bekletme bedeli plana yazılır.
   (b) Ekleme korunacaksa risk Sayfa 1'e TL sorusu olarak girer. ai-quality veto kararı kayda bağlanır. Karma durum testi beklentisiyle birlikte yazılır ve docs/07:126-130 güncellenir.

2. [§10 Etki haritası; ADR-102 madde 2 (A), TESLİM NOTU olur] `docs/planlar/KSD2.md:314` — başlık adı aramasının kapsamı `docs/0*` ile sınırlı. Bu yüzden `docs/18-hesaplar-ve-parolalar.md:361` bulunamamış.
   Kanıt: `git grep -n "x-hisar-guard-token"` komutu `docs/18-hesaplar-ve-parolalar.md:361` satırını da döndürüyor ("koruma belirtecinin imza anahtarı (`x-hisar-guard-token`, …)").
   Düzeltme: adım 8'de (platform-engineer, `hisar_core` değişikliğiyle aynı commit) yeni ad yazılır, geçiş adı not edilir.

3. [§10 Etki haritası; ADR-102 madde 2 (A), TESLİM NOTU olur] Davranış değişikliğinin `git grep` ile bulunan, planda yazmayan tüketicileri:
   - `backend/modules/harness/domain/prompt.py:93,98`: "saat notu" yorumu ve belge dizesi (adım 13, aynı dosya).
   - `backend/tests/contracts/platform/test_tenant_timezone.py:9`: "saat notu" belge dizesi. Başka sahipli (platform-engineer); `Yönetici kararı:` kaydı ya da adım 8'e eklenir.
   - `backend/tests/modules/harness/test_always_prefetch.py:67` ve `test_harness.py:138`: yorum ve belge dizesi (adım 13, `Tüketici:` satırı).
   - `backend/hisar_core/headers.py:1`: modül belge dizesi "`x-hisar-*` adlarının tek tanımı"; öneksiz yeni ad bu cümleyle çelişiyor (adım 8).
   - `backend/tests/modules/harness/test_guard_token.py:1`: belge dizesi `x-hisar-guard-token` diyor; plan dosyayı "değişmez" sayıyor. Belge dizesi adım 9'da güncellenir, beklentiler değişmez.

4. [§10; ADR-102 madde 2 (A); §1.1 madde 4, TESLİM NOTU olur] `current_time` her çalıştırmaya eklendiğinde araç listesinin tam eşitliğini bekleyen testler kırılır. Planın `current_time` satırında bunlar yok:
   - `backend/tests/modules/harness/test_agent_runner.py:927` (`names == ["ik-sistemi__izin_bakiyesi", "read_tool_result"]`);
   - aynı dosyada `:967-968` (`first == [...]`) ve `:1222` (`== {"calculate", "read_tool_result"}`);
   - `:1270-1271` (`offered = len(names) - 2`).
   Düzeltme: adım 12'de beklentiye `current_time` eklenir. Eşitlik altküme denetimine gevşetilmez, `- 2` sayımı `- 3` olur. `Tüketici:` satırı yazılır.

5. [§9 tablo › `hisar_core` → tam takım; `backend-gates` › Geliştirirken, TESLİM NOTU olur] `docs/planlar/KSD2.md:461-462` — adım 8 `hisar_core/headers.py`'yi değiştiriyor ama plan o adımda hedefli testlere birkaç ek dosya yazıyor.
   Düzeltme: adım 8'in commit'inden önce tam takım koşulur (`uv run pytest -q`), çıkış kodu raporda yazılır.

Doğrulananlar (kanıt):
- `langchain` 1.4.4 kurulu, `summarization.py:680-727` ve `:806-839` planla uyumlu: `keep` tokenlerinde sondan sığan en erken indeks bulunuyor, kesim `ToolMessage`'a düşerse çağrısına geri gidiyor. `__init__` içinde ileti sabitleme ayarı yok. Kendi sayacımız verilince `_partial_token_counter` aynı sayaç oluyor (`:383-389`).
- Dict iletiler ile `to_langchain` çıktısında `TOKEN_COUNTER` aynı değeri veriyor. Denedim: ön arama üçlüsü iki biçimde de 1180. Yani `turn_tokens` ile çerçevenin saydığı aynı; `keep` eşitlikte kesim sorunun indeksine düşüyor.
- `clear_tool_results` son turu (`messages[start:last_ai]` dışı) temizlemez. Ön arama sonucu `ResultClearing` tabanıyla silinmez.
- LiteLLM v1.103.4 (`hisar-litellm-1` konteyneri):
  - `litellm_enterprise/.../litellm_logging.py:17-26`, `x-` ile başlayan başlıkları `requester_custom_headers` içine kopyalıyor; `types/utils.py:3084` belge yorumu da aynı.
  - Deneme (`python -I`): `get_standard_logging_metadata` başlık adı `x-hisar-guard-token` iken belirteci içeriyor, `hisar-guard-token` iken içermiyor. `metadata.headers` verildiğinde de sonuç aynı.
  - `generic_guardrail_api.py:77-104` `extra_headers` adın biçimine bakmıyor.
  - `langfuse_otel` başlıklardan yalnızca `langfuse_` önekli olanları alıyor.
  - `custom_logger.py:897-913` ve `spend_tracking_utils.py:569-575` reddedilen (b) seçeneğinin gerekçesini doğruluyor.
- Saat aracının hazır karşılığı: kurulu `langchain`, `langchain_core`, `langgraph`, `langchain_mcp_adapters` içinde yok; `catalog/mcp`'de saat sunucusu yok. Harness aracı seçimi `read_tool_result` emsaline uyuyor (§6 madde 0–3, §6.1 Ç1).
- Gömülü pencere: `views/embed.py:193-194` akış hatasında yalnızca `code` gönderiyor. `gateway_errors.py:109` `side` ayrıntısını üretiyor. Plan `rule` alanını çerçeveye eklemiyor.
- ADR-104'te son ek 4. Ek 5 doğru sıra numarası. Taslak tarifi karar, gerekçe, reddedilenler ve geri dönüş koşulunu içeriyor (§10 › ADR biçimi).
- Kural kapsamı, taban listesi, göç ve üretilen şema değişikliği yok.

Şartların durumu (önceki kayıt varsa): ilk tasarım kapısı; önceki kayıt yok.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok. Bu tur ŞARTLI UYGUN. Bulgu 2–5 bir sonraki UYGUN kararında TESLİM NOTU olarak yazılabilir; plan sürümü gerektirmezler.

ÖNERİLER (karar etkilemez):
- K4: gerçek motoru kullanan değerlendirmeler (`evals/patterns`, `evals/compaction`, `evals/team_eval.py`; `engine_bench`) artık `current_time` şemasını görecek. `steps` gibi araç sayıları önceki raporlarla birebir karşılaştırılamaz. Bu, adım 12'deki ai-quality danışmasına ve sunucu ölçümünün notuna yazılsın. `evals/harness` etkilenmiyor (`build_harness_agent`).
- K1: ek dosyalı turda ek iletisi (`messages[-4]`) "tur" sayılmıyor, özetlenebilir. Bugün de durum bu, ama aynı mantığın devamı olarak ileride ele alınabilir.
- K2: `frame.js` tarafa göre metin seçimini yalnızca sunulan dosyada dize arayarak ve görsel olarak doğruluyor; seçim mantığının otomatik testi yok.
- K3: ADR-104 Ek 5'in geri dönüş koşulu "eski ada dönülür" diyor. Bu, sızıntıya dönmek demek. Koşulun "TL'ye seçenek: (b) yerel denemeyle ya da (e)" diye yazılması daha tutarlı olur. LiteLLM yükseltmesinde `x-` kuralının bozulmasını yakalayacak bir uyum testi (konteyner içinde `get_standard_logging_metadata`) docs/05 notunun yanına eklenebilir.
- Kapsam dışı bırakılan risk: akışsız gömülü pencere hata gövdesindeki `rule` alanı, kurum kalıbının adını üçüncü taraf sayfadaki tarayıcıya taşıyor. Ayrı iş olarak TL'ye sunulsun.

Koşulan testler: koşulmadı (tasarım kapısı). Ölçümler: `git grep` aramaları, `TOKEN_COUNTER` karşılaştırması (worktree `backend/.venv`), LiteLLM konteynerinde `python -I` denemesi.
Doğrulanamayan risk: `LiteLLM_SpendLogs` satırında `requester_custom_headers` bulunup bulunmadığını kaynakta tamamlamadım; plan adım 10'da sunucuda kontrol ediliyor.
