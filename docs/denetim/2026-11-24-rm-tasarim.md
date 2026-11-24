PLAN SÜRÜMÜ: `533cc2c1dcd2c176a32b64776fc7fdcafad27652` — `docs/planlar/RM.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Modül bölümü, sahiplik, çerçeve kullanımı (§6, §6.1), kısıtlar (§7.10), parmak izi ve "Yama değildir" gerekçeleri birincil kaynakta doğrulandı ve tutuyor. Yedi şart var. Kod yazılmadan önce plana işlenmeleri, TL'ye gösterilmeleri ve denetmenin yeniden çağrılması gerekir: auto kipinde akış ile son cevabın tutarlılığı, dış anlam değişikliğinin onay zamanı ve sürüm notu, kullanıcı tarafı sözleşme testi, şablondaki "önce ara" talimatı, radyo grubu dosyası, hazır çözüm notundaki eksik seçenek, ai-quality'nin kendi adımını incelemesi.

Ön koşullar: Commit iletisinde `TL onayı: 2026-11-24 — "Kalsın (Önerilen)" …` satırı var. `git diff 533cc2c1 -- docs/planlar/RM.md` boş.

Birincil kaynaktan doğrulanan yetenek iddiaları:
- Kurulu sürüm `langchain` 1.4.4 (`langchain/__init__.py:3`). `agents/middleware/` listesi planla aynı; koşullu arama ara katmanı yok.
- `LLMToolSelectorMiddleware` her model çağrısında koşar (`wrap_model_call` / `awrap_model_call`, tool_selection.py:383, 450) ve seçimi `with_structured_output(schema)` ile ister (satır 409, 476). Yalnızca araç listesini süzer, aracı çağırmaya zorlamaz.
- `BaseChatModel.with_structured_output` `method` değerini yok sayar ve `bind_tools([schema], tool_choice="any")` çağırır (langchain_core chat_models.py:2531-2542). `GatewayChatModel.bind_tools` `tool_choice`'u düşürür (gateway_model.py:62-64). Bu yüzden yapısal çıktı zorlanamaz; iddia doğru.
- `factory.py:1475` `tool_choice = "any" if structured_output_tools else request.tool_choice` — doğru.
- LangGraph agentic RAG (docs.langchain.com/oss/python/langgraph/agentic-rag): `response_model.bind_tools([retriever_tool])`, `tool_choice` yok; "hello" girdisine araçsız cevap verilir; `grade_documents` ve `rewrite_question` var — doğru.
- LangGraph yönlendirme deseni (workflows-agents › Routing): `llm.with_structured_output(Route)` — doğru. Planın düz metinle EVET / HAYIR sapması yukarıdaki zorlanamama ile gerekçeli.
- Ollama OpenAI uyumluluk belgesi (docs.ollama.com/api/openai-compatibility): "`[ ] tool_choice`" desteklenmiyor — planın yerel denemesiyle tutarlı. Aynı sayfa `response_format`'ı destekliyor (şart 6).
- Kod iddiaları da doğrulandı: `prefetch_search` / `require_sources` türetimi (harness/domain/assistant.py:35-38, 72-75); `_prefetch` koşulu (engine.py:266-267); önek farkı (run_layers.py:166 `("mcp:", "assistant:", SUB_TASK_STEP)` ile run_result.py:148 `("mcp:", "sub_task:")`); `step_name = f"assistant:{slug}"` (harness_tools.py:110); `to_dict` bayrak deseni (studio/contract/definition.py:160-163); atıf yapılan testler ve docs/07:329.

BULGULAR (önem sırasıyla):
1. [ANAYASA §9, §13 Her değişiklik; review-format › Sessiz hata] docs/planlar/RM.md:188-200, 319-320, 331-334 — Test planında auto kipinde akış ile son cevabın tutarlılığı eksik.
   Sorun: Yeni kurala göre koşuda henüz arama yokken `RunState.grounded()` True döner (run_layers.py:160-166, akış kapısı satır 187-189). auto kipinde model aynı iletide metin ve `search_documents` çağrısı üretir, arama da kaynaksız dönerse metin parçaları akar, sonda `finish_answer` cevabı `NOT_FOUND_ANSWER` ile değiştirir. OpenAI uyumlu akışta (/v1/chat/completions) yayılmış parça geri alınamaz. Bu, planın adım 3'te kapattığını söylediği tutarsızlığın yeni bir biçimidir. Planın testi yalnızca alt asistan durumunu kapsıyor.
   Ek: Adım 3 "tek başına görünür davranışı değiştirmez" diyor (RM.md:323). Oysa kurtarılan koşuda (`r.recovered`) ve alt görev devamında (`r.sub.resuming`) ön arama atlanır (engine.py:266-267). Koruma bu turlarda bugün uygulanırken artık uygulanmaz.
   Düzeltme: Plan bu durumda akışın ne yapacağını yazsın. Seçenekler: kip auto iken ve doküman aracı açıkken ilk araç turu bitene kadar metni tutmak; ya da bilinçli kabulü gerekçesiyle ve docs/07'de yazmak. Hangisi seçilirse seçilsin `test_agent_runner.py`'ye "aynı iletide metin + kaynaksız arama" ile kurtarılan / alt görev devamı turu testleri eklensin; adım 3'teki "görünür değişiklik yok" cümlesi düzeltilsin.

2. [ANAYASA §11 Yetki (public-api-engineer); review-format › Dış API sözleşmesi; §17 madde 12] docs/planlar/RM.md:147-151, 341-345, 374-375 — Dış anlam değişikliğinin onay zamanı ve sürüm notu.
   Sorun: `metadata.not_found` dış şema alanıdır (docs/03-api-sozlesmesi.md:2151). Adım 3 (agent-engineer) bu alanın ne zaman geldiğini daraltıyor ve aramasız turda sabit cevabın yerine model metninin dış istemciye gitmesini sağlıyor. Plan public-api-engineer onayını işin sonuna koyuyor ("Sonra:"); §11'e göre bu tür değişiklik onaysız yapılmaz. Plan ayrıca "Hata kodu değişiklikleri tablosuna satır yok" diye önceden karar veriyor. Oysa review-format "anlamını daraltmak duyuru ister" der ve §17 madde 12 o bölümü dış API'nin sürüm notu sayar.
   Düzeltme: public-api-engineer onayı adım 3'ün commit'inden önce alınsın. Sürüm notu satırının eklenip eklenmeyeceği planda önceden belirlenmesin, onayda public-api-engineer'a bırakılsın; plan bunu açıkça yazsın. Satır eklenmeyecekse gerekçesi kayda geçsin.

3. [ANAYASA §9 Sözleşme (kullanıcı tarafı), §13 Modüller arası değişiklik, B8] docs/planlar/RM.md:294-305 — Kullanıcı tarafı sözleşme testi yok.
   Sorun: `Definition.retrieval_mode` ve `RetrievalMode` studio sözleşmesine ekleniyor, harness tüketiyor. Plan yalnızca `tests/modules/studio/test_retrieval_mode.py` (birim) ve API testi öngörüyor. Harness'ın dayandığı davranış sözleşme testine yazılmamış: anahtar yokken varsayılan, bilinmeyen değerde varsayılan, `search_documents` yokken indirgeme.
   Düzeltme: `backend/tests/contracts/studio/test_definitions.py`'ye (ya da aynı dizinde yeni bir dosyaya) harness'ın dayandığı alan ve değerler kullanıcı tarafı maddesi olarak yazılsın; adım 1'in test satırına eklensin.

4. [ANAYASA §12 amaç sapması; §11 ai-quality veto (şablon değişikliği)] docs/planlar/RM.md:201-204 — Şablondaki "önce ara" talimatı kapsam dışı kalmış.
   Sorun: Plan yerleşik `DOCUMENT_ASSISTANT` talimatını ve araç açıklamasını değiştiriyor. Ama kök şablon `catalog/general-document.yaml:18` "Cevap vermeden önce search_documents ile ilgili dokümanlarda ara." diyor. routed kipinde yönlendirici HAYIR dese de model aracı elinde tutar ve bu talimatla "merhaba"da kendisi arayabilir; auto kipinde de aynı. Yerel deneme qwen2.5-14b ile yapıldı, sunucudaki güçlü model talimata daha sıkı uyabilir. Bu durumda TL isteğinin ("merhaba dediğimde bile rag") kapanması belirsizleşir. Arama koşup kaynak gelmezse sabit "bulunamadı" da geri gelir.
   Düzeltme: Plan iki yoldan birini seçsin. (a) Şablon talimatını aynı yönde değiştirmek: sahibi platform-engineer, veto ai-quality; şablon sürümü artar; mevcut asistanların kopyalanmış talimatı değişmez, bu da yazılsın. (b) Kapsam dışı bırakıp gerekçesini yazmak. Her iki durumda ölçüm setine (adım 7) "şablon talimatlı asistan × chat" senaryosu eklensin.

5. [ANAYASA §4.2.7 kopya ölçüsü; §13 Ekran; plan bütünlüğü] docs/planlar/RM.md:218-220, 284, 346-350 — Radyo grubu bileşeni dosya listesinde yok.
   Sorun: Plan "shadcn RadioGroup" diyor ama `frontend/src/components/ui/` altında `radio-group.tsx` yok. Aynı sihirbazda üçlü seçim bugün elle yazılmış: `mcp-picker.tsx:175-187` (`role="radiogroup"`, `type="radio"`). Benzer kopyalar `avatar-picker.tsx:154` ve `api-connect-form.tsx:141`'de var. Yeni kart bu kalıbın dördüncü kopyası olur. Bileşen eklenecekse dosya listesinde ve sahibiyle görünmeli. `radix-ui` zaten package.json:35'te; yeni bağımlılık gerekmiyor, bu da yazılsın.
   Düzeltme: Dosya listesine `frontend/src/components/ui/radio-group.tsx` (shadcn, mevcut `radix-ui` ile) eklensin; ya da mevcut `api_write` kalıbının kullanılacağı açıkça yazılsın.

6. [ANAYASA §6 hazır çözüm notu: "hangi seçeneklere bakıldı"] docs/planlar/RM.md:112 — Yönlendirici cevabının ayrıştırılmasında sağlayıcı tarafı yapısal çıktı değerlendirilmemiş.
   Sorun: Not `with_structured_output`, output parser'lar ve `PydanticOutputParser`'ı inceliyor. `response_format` (json_schema / JSON kipi) ile sağlayıcı tarafında kısıtlı çözümleme seçeneği yok. Ollama `response_format`'ı destekliyor (resmî uyumluluk sayfası). Sunucudaki vLLM'nin yapısal çıktısı bu depoda ölçülmedi. Kendi kodumuzun seçimi (tek kelime, katı karşılaştırma, belirsizde ara) küçük ve güvenli yönde. Ancak bu seçenek notta reddedilmeden §6 adım 3'e geçilmiş.
   Düzeltme: Nota bir satır eklensin: `GatewayChatModel` `response_format`'ı geçirmiyor; Ç1'e göre bu sınıf yalnızca iki şey ekler, onu genişletmek ayrı iştir; vLLM ile LiteLLM üzerinden json_schema desteği ölçülmedi → reddedildi. Ya da seçenek benimsensin.

7. [ANAYASA §11 Kendi işini denetlememe] docs/planlar/RM.md:357, 374 — ai-quality kendi yazdığı adım 7'yi "veto" incelemesine alıyor.
   Düzeltme: ai-quality veto incelemesi adım 3 ve 4 ile sınırlansın; adım 7'yi reviewer incelesin.

Şartların durumu (önceki kayıt varsa): Önceki kayıt yok (ilk tasarım kapısı).

ANAYASA BOŞLUĞU (TL kararı gerekir; bu kararı etkilemez):
- K9, iki sahipli commit (RM.md:440-446). team-workflow "Yalnızca kendi yolların: git add <yollar> && git commit … -- <yollar>" der; denetmenin teslim kapısı 10. maddesi "her commit yalnızca sahibinin yollarına mı dokunuyor" diye sorar. Üretilen OpenAPI / tip dosyaları (frontend-engineer yolu) ve `infra/limits.toml` (devops) testler nedeniyle kaynağı değiştiren commit'le aynı commit'te olmak zorunda.
- Rol dosyaları da çelişiyor: `.claude/agents/devops.md:116` "`infra/limits.toml` + `backend/hisar_core/limits/catalog.py` birlikte" diyor, oysa `catalog.py` platform-engineer'ındır; `.claude/agents/platform-engineer.md:182` ise `limits.toml`'u devops'a veriyor.
- TL'nin K9 kararı bu plan için kabul edildi; teslim kapısında bu karara göre ölçülecek. Emsal olmaması için team-workflow'a bir kural eklenmesi önerilir: "üretilen dosya ve bağlı tek anahtar satırı, kaynağı değiştiren sahibin commit'inde". Bu bir `.claude/` değişikliğidir: TL onayı ve anayasa değişikliği incelemesi gerekir.

ÖNERİLER (karar etkilemez):
- K4 ve parmak izi: TA `browser` emsalinde varsayılan eski davranışa eşittir. Bu yüzden "sözlüğe yazılmaz → parmak izi değişmez" doğrudur. RM'de ise varsayılan (`routed`) eski davranıştan farklı. Parmak izi eşitliği artık "aynı çalışan içerik" anlamına gelmiyor. `require_eval` / `min_eval_score` kuralı olan kurumlarda son değerlendirme `always` davranışıyla koşmuş olduğu hâlde güncel görünür (ADR-043 amacı). TL bunu bilerek seçti (K4 alternatifi yazılı). docs/07'deki tarihli kayıtta bu sonuç açıkça yazılsın, docs/03 › Asistan tanımı alanlarında "anahtar yok = routed (tarih)" belirtilsin.
- `DefinitionIO.retrieval_mode` için `Literal` yerine sözleşmedeki `RetrievalMode` kullanılabilir; değer kümesi tek yerde kalır. Mevcut `api_write` `Literal` olduğu için tutarlılık gerekçesi de geçerli.
- Planda şablon yükleyicinin yolu yanlış: `parse_template` `studio/domain/template_rules.py:13-19`'dadır (`from_dict` yolu doğru), `adapters/catalog_files.py`'de değil.
- `ROUTER_MAX_TOKENS = 3` sunucuda Qwen3.8'in düşünme kipinin kapalı olmasına dayanıyor (`infra/models.toml:61-62` `enable_thinking: false`). Bu bağımlılık docs/07'ye yazılsın. "HAYIR." gibi cevapların jetonlara bölünmesi ölçümde izlensin; kesilen cevap "ara" sayıldığı için güvenli yönde, ama yönlendiricinin etkisini sessizce sıfırlayabilir. Ölçüm raporu `reason=unparsed` oranını ayrıca versin.
