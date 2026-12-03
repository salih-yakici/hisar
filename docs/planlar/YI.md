# YI — Yapılmamış yazma iddiası: kart yokken "oluşturdum" kullanıcıya gitmez; sahte onay algılayıcısı bilgi cevabında tetiklenmez

**Durum: sürüm 2 (2026-12-03). Sürüm 1.1 @ 99dd5184 ŞARTLI UYGUN (`docs/denetim/2026-12-03-yi-tasarim.md`); beş şart
(§ "Şart → madde (sürüm 1.1 kaydı)") ve TL kararı K5 işlendi; TL'ye gösterilecek, sonra denetmen tasarım kapısı (2. tur).
Sürüm 1.1: TL onayı 2026-12-03 — "Onayla, önerilerle (Önerilen)".** TL onayı (sürüm 2): 2026-12-03 — "İkisini de onayla (Önerilen)".

- **Kaynak / TL isteği (aynen, yönetici görev özeti):** "kalan koşularda model yalnızca hr__leave_balance çağırıp …
  bitiriyor, kart yok … yazma aracı çağrılmadan 'oluşturdum' iddiası kullanıcıya gidiyor. Bu demo … için kritik güven
  sorunu." İpucu: retrieval ölçümünde `fact-seyahat-onay` cevabının yerine "İşlemi onaya sunamadım: …" çıkıyor.
- **Ölçüm (sunucu, 2026-12-03, `hisar-qwen3.8-27b`, `make eval-patterns path=single|delegate r=2 mode=always`):**
  `w03` (`evals/patterns/scenarios_delegate.yaml:425`) kalan koşularda yalnızca `hr__leave_balance` (delegate'te iki
  kez), kart yok; single/always cevabı "… kalan yıllık izni 11 gün; … Talebi oluşturdum: - Çalışan … - Tarih …".
  `AKK.md:11, :284` aynı belirtiyi "İzlenecek, tekrar ederse ayrı plan" diye bırakmıştı; tekrar etti → bu plan.
- **Boyut:** küçük (bir modül, dört üretim dosyası — `harness.py`, `run_graph.py`, `write_gate.py`, `dependencies.py` —, bir yeni dosya, bir etiket, set ve belge satırları).
- **Sıra ve çakışma:** aynı dalda `docs/planlar/BB.md` yazılıyor; bu plan BB'nin dosyalarına dokunmaz (dokunuyorsa
  yönetici sıralar). Dosyalar: `backend/modules/harness/services/{harness.py,run_graph.py,run_resume.py,write_gate.py}`,
  `backend/apps/agent_service/dependencies.py`, `frontend/src/lib/problems.ts`, `evals/`. AM6 (kapandı 2026-11-01)
  kalıpların ölçüt ve kaldırma kuralını koydu; bu plan o kurala uyar (ölç → yanlış alarm 0 → koru).

## Bugün (ölçüldü)

Algılayıcı ajan katmanında, LangChain `AgentMiddleware.awrap_model_call` içinde:
`backend/modules/harness/services/harness.py` (390 satır; 400 sınırına 10 satır).

| Sembol | Satır | Ne yapar |
|---|---|---|
| `_HINTS["fabricated_approval"]` | 138 | yeniden denemede modele ipucu |
| `AWAITING_APPROVAL` | 168 | gerçek öneride sistemin cümlesi (tüketici `run_resume.py:21,101`) |
| `APPROVAL_NOT_PROPOSED` | 170 | denemeler tükenince kullanıcıya giden sabit metin (ipucundaki metin bu) |
| `_APPROVAL_CLAIM` | 172–173 | `aşağıdaki kart\|karttan onayla\|onay(?:ın\|ınız) gerekiyor\|onay(?:ını\|ınızı) bekl\|onay(?:ına\|ınıza) sun` |
| `claims_approval` | 187 | yalnızca onay **isteği** kalıbı |
| `response_problem` | 197–214 | `fabricated_file` → `fabricated_approval` (koşul: araç çağrısı yok, `not proposed`, `claims_approval`) |
| `HisarMiddleware(…, proposed=)` | 226–242, 302–304 | `proposed`: koşuda `pending_action` var mı |
| `_cleaned` / `_HONEST` | 176, 312–318 | denemeler tükenince son cevabı sabit metinle değiştirir |

Kurulum yerleri: `backend/modules/harness/services/run_graph.py:72–77` (ürün; `proposed=lambda:
r.result.pending_action is not None`; yazma araçları `r.mcp` içinde `McpBinding.write`), `backend/apps/agent_service/
dependencies.py:158–161` (`build_harness_agent`, eval-harness; tüketici `evals/harness/run_eval.py:114–117`).
Yeniden deneme sayısı `Limit.AGENT_EMPTY_RETRIES` (`infra/limits.toml:82`, önerilen varsayılan 2).

**Kök neden 1 — w03 (kaçan):** `harness.py:172–173, 187, 212` yalnızca "onayını istiyorum" türü cümleyi tanır;
yapılmış iş iddiası ("Talebi oluşturdum", "kaydı açtım", "talebiniz oluşturuldu") hiçbir kalıba girmez →
`response_problem` `None` döner, yeniden deneme yok, cevap aynen gider. İstem bunu zaten yasaklıyor
(`catalog/harness/system.md:33–35` "Onay gelmeden işlemin yapıldığını … söyleme"; `domain/prompt.py:119–122`); model
uymuyor, koruma yok.

**Kök neden 2 — fact-seyahat-onay (yanlış tetiklenen, aynı mekanizmanın ters yüzü):** soru "İş seyahati için kaç gün
önceden onay almalıyım?"; kaynak `evals/search/corpus/seyahat-harcirah.md:4` "… en az yedi gün önce yöneticinin
**onayına sunulur**". Doğru cevap bu cümleyi yinelediğinde `onay(?:ına|ınıza) sun` eşleşir (üçüncü şahıs edilgen
"sunulur" da eşleşir; `onay(?:ını|ınızı) bekl` de "yöneticinin onayını beklemelisin"i yakalar — "onayını" hem "senin
onayını" hem "onun onayını"). İki kusur birlikte: (a) kalıp birinci / ikinci şahısla sınırlı değil; (b) kalıp **yazma
yolu olmayan** koşuda da çalışıyor — retrieval asistanı yalnızca `DOCUMENT_TOOLS` ile kurulur
(`evals/engine_bench.py:240`, MCP yok), onay kartı hiç oluşamaz, yine de `fabricated_approval` → iki yeniden deneme →
doğru cevap `APPROVAL_NOT_PROPOSED` ile değiştirilir.

**Mevcut testler:** `backend/tests/modules/harness/test_reliability.py:194–233` (onay kalıbı tablosu, yeniden deneme,
`proposed`), `:247–271` (dosya iddiası); `test_fabricated_approval_is_retried_then_honest_message` `document-assistant`
ile (yazma aracı yok) koşar — kapsama koşulu gelince yazma araçlı kuruluma geçer (adım 2). Yazma kurulumu deseni
`backend/tests/modules/harness/test_mcp_write.py` (onay → devam), alt asistan zinciri `test_delegate_chain.py`.

**Sorun adı tüketicileri (değer olarak):** `frontend/src/lib/problems.ts:4–11` (`Record<string, string>`, eksik ad ham
gösterilir; enum değil, S18 dışı), `evals/harness/run_eval.py:44` (`PATTERNS`), yorumlar
`backend/apps/shared/api/schemas.py:79`, `backend/apps/shared/views/assistant_health.py:43` ("…" ile açık liste).

## Hazır çözüm notu (§6, §6.1)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Model cevabını yazma iddiası için denetleyip yeniden istemek | LangChain 1.x kurulu ara katmanları (`backend/.venv/…/langchain/agents/middleware/`): `model_retry` (yalnızca istisnada), `model_fallback`, `human_in_the_loop` (araç çağrısını keser; metin iddiasını görmez), `pii`, `tool_*`; içerik iddiası denetleyen hazır katman **yok** | Kendi kodumuz zaten var (§6 madde 0): `HisarMiddleware.awrap_model_call` + `response_problem` + `_HINTS` / `_HONEST` (AM6'da TL kararıyla korunan mekanizma). Yeni sorun adı aynı yoldan; yeni bağımlılık yok |
| "Konuşmada yazma gerçekten yürütüldü / bu koşuda önerildi mi" | (a) `pending_action` (`proposed`); (b) `produced_file` deseni (ad + `status != "error"`): **yetmez** — `WriteGate` reddetme, not düşme, "zaten onay bekleyen", kural reddi ve kuru çalıştırma sonucunu `tool_message` ile `status` vermeden döndürür (`write_gate.py:107–108, 112–114, 194–196, 209–211, 244–247`; `tool_middleware.py:153–155`; `langchain_core` varsayılanı `"success"`); (c) olumsuz sonuçlara `status="error"` koymak; (d) `run.result.decision` / `auto_calls` (koşu başına, checkpoint'te yok); (e) yürütülen yazmanın `ToolMessage`'ına olumlu işaret | **(e)** — Tasarım › Yürütülmüş yazma işareti. Gerekçe: işaret tek yerde, aracın gerçekten çalıştığı satırda (`write_gate.py:116–118`, `handler` dönüşü, `status != "error"`) konur → tanım gereği yalnızca yürütülmüş yazma; checkpoint'te iletiyle kalır → konuşmanın tamamı okunabilir (K5); güvenli yöne düşer (unutulan ya da yeni bir "yürütülmedi" yolu işaretsiz kalır, iddia yakalanır). (c) güvensiz yöne düşer (yeni yol `status` unutursa açık geri gelir) ve `status`'un "araç hatası" anlamını değiştirir; (d) önceki turu göremez. Emsal: `additional_kwargs` işareti kodumuzda var (`context_summary.py:83–96` `lc_source`); bütçe sıkıştırması `model_copy(update={"content": …})` ile işareti korur (`token_budget.py:35`) |
| "Koşuda yazma yolu var mı" | `McpBinding.write` (`run_prepare.py:71, 96` aynı ölçütle istem `write_tools`'unu kurar) | `r.mcp` içindeki `write` bağları; istemle aynı kaynak, ikinci tanım yok |
| İddia sınıflandırma | Küçük model rolüyle yargıç (LiteLLM, yığında) | Seçenek B; TL reddetti (K1): her yazma yetkili son cevapta +1 model çağrısı ve gecikme |

## Seçenekler (§1.1) ve karar

- **A (seçildi, K1) — mevcut algılayıcıyı genişlet ve kapsamını yazma yoluna bağla.** (1) Yeni sorun `fabricated_write`:
  araç çağrısı yok, `wrote` (konuşmada yürütülmüş yazma ya da bu koşuda öneri) yanlış, yazma yolu var ve cevap **yazma nesnesine bağlı birinci şahıs geçmiş / ikinci şahıs
  edilgen tamamlama** içeriyor → ipucuyla yeniden iste, tükenirse dürüst metin. (2) `fabricated_approval` da yalnızca
  yazma yolu olan koşuda çalışır; kalıp birinci / ikinci şahısla daraltılır (edilgen "sunulur", "onayını beklemelisin"
  eşleşmez). Artı: az kod, AM6'nın onaylı mekanizması, ek çağrı yalnızca tetiklenince, iki sorun tek yerde çözülür.
  Eksi: Türkçe kalıp; yanlış alarm ölçümle izlenir (AM6 ölçütü).
- **B (reddedildi, K1) — küçük modelle yargıç:** yazma yolu olan ve kart üretmeyen her son cevapta "yapılmış işlem iddiası var mı"
  sınıflandırması. Artı: kalıpsız, dil genelinde. Eksi: her cevapta ek çağrı ve gecikme, yargıcın kendi hatası,
  yeni ölçüm seti; demo öncesi riskli.
- **C — yalnızca istem:** istem zaten yasaklıyor (kök neden 1); ölçüm uymadığını gösterdi. Tek başına reddedilir.

**Yama şüphesi (§1.1): yama değildir, çünkü** değişiklik bileşenin kendi mekanizmasında (LangChain ara katmanı
`awrap_model_call`, mevcut yeniden deneme / dürüst metin akışı), bir değişmezi korur ("yazma araçları onaylı":
kullanıcıya yapılmamış yazma bildirilmez) ve kapsamı yapısal bir koşula (yazma yolu, öneri / yazma adımı yokluğu)
bağlar; metin kalıbı yalnızca bu koşul altında son karar verir. Kalıp ölçülür, yanlış alarm çıkarsa AM6 kuralıyla
kaldırılır. Sınıflandırma yaklaşımı (B) TL tarafından reddedildi (K1).

**Veto (§11):** `security` vetosu uygulanmaz, çünkü değişiklik yazma aracının yürütülmesini, onayını ya da yetkisini
değiştirmez; yalnızca modelin cevap metnini denetler (yürütülmüş yazma işareti yürütme sonrasında, `WriteGate`'in karar
yoluna dokunmadan konur).

## Tasarım

**Modül:** harness (§2). Sözleşme, tablo, olay, dış şema değişmez. Desen: mevcut ara katman (§5).

**Yeni dosya `backend/modules/harness/services/answer_checks.py`** (adım 1, davranışsız taşıma; `harness.py` 400
sınırına yakın): `harness.py:130–220` arasındaki cevap denetimi — `HINT_NOTE`, `HINTS`, `HONEST` (alt çizgisiz:
artık dosyalar arası), `TURN_LIMIT_NOT_FINISHED`, `FILE_NOT_PRODUCED`, `AWAITING_APPROVAL`, `APPROVAL_NOT_PROPOSED`,
`_FILE_LINK`, `_DELIVERY`, `_FILE_TOOLS`, `_APPROVAL_CLAIM`, `claims_file`, `claims_approval`, `produced_file`,
`response_problem`, `_text`. `TRANSIENT` ve `HisarMiddleware` `harness.py`'de kalır. Yeniden dışa aktarma yok.

**Davranış (adım 2):**

```python
WRITE_NOT_DONE = ("Bu işlemi yapmadım: yazma adımı oluşmadı, bu cevapta bağlı sistemde değişiklik yapılmadı. "
                  "Yapılmasını istiyorsan isteğini tekrar yazar mısın?")   # yanlış alarmda da doğru kalır ("bu cevapta")
EXECUTED_WRITE = "hisar_executed_write"          # yürütülmüş yazma iletisinin additional_kwargs anahtarı
HINTS["fabricated_write"] = ("Önceki cevabında işlemi yaptığını yazdın ama hiçbir yazma aracı çağırmadın; değişiklik "
    "yalnızca araç çağrısıyla ve kullanıcı onayıyla olur. Değişiklik gerekiyorsa uygun yazma aracını gerekli "
    "argümanlarla şimdi çağır; gerekmiyorsa işlemi yapılmış gibi yazma.")

def executed_write(messages) -> bool: ...       # konuşmanın tamamında (K5) additional_kwargs[EXECUTED_WRITE] taşıyan,
                                                # status != "error" ToolMessage var mı
def claims_write(text) -> bool: ...             # yazma nesnesi (talep/kayıt/kayd/bilet/ticket/izin/istek/kart/görev/
                                                # yorum/başvuru) ≤3 sözcük içinde + birinci şahıs geçmiş (oluşturdum,
                                                # açtım, kaydettim, gönderdim, ilettim, güncelledim, girdim, sildim) |
                                                # ikinci şahıs iyelik + edilgen (talebiniz/talebin/kaydınız … oluşturuldu,
                                                # açıldı, iletildi) | EN "I've created/submitted/opened … request/ticket"

def response_problem(message, *, limited, file_made=True, write_path=False, wrote=False) -> str | None:
    # limited (tur sınırı; araç çağrıları atılır, yalnızca metin): fabricated_file → (write_path and not wrote and
    #   claims_write) "fabricated_write" → empty_final
    # değilse: invalid_args → fabricated_file →
    #   write_path and not tool_calls and not wrote: claims_approval → "fabricated_approval",
    #                                                 claims_write    → "fabricated_write"
```

- **Yürütülmüş yazma işareti (şart 1):** `WriteGate.awrap_tool_call` aracı gerçekten çalıştırdığı tek satırda
  (`write_gate.py:116–118`: onaylı, düzenlenip onaylı, API otomatik onaylı, görev otomatik yazması) `handler` dönüşü
  `ToolMessage` ve `status != "error"` ise `additional_kwargs[EXECUTED_WRITE] = True` koyar. Reddetme, not düşme,
  "zaten onay bekleyen", kural reddi (`_denied`) ve kuru çalıştırma (`_dry_run`) bu satıra varmadan döner →
  işaretsiz → yürütülmüş sayılmaz. Modele gitmez (`gateway_model.to_openai` yalnızca `tool_call_id` ve içerik
  gönderir). Kart araçları (plan, bellek; `_card_tool`) `write_tools`'ta olmadığı için kapsam dışı.
- `wrote = proposed() or executed_write(request.messages)`; `HisarMiddleware` imzası `write_tools: Sequence[str] = ()`
  alır, `proposed` kalır. Yazma yolu = `bool(write_tools)`. `build_harness_agent` (WriteGate yok, sahte araçlar) için
  yürütülmüş yazma bilgisi `proposed` ile gelir (çağıran verir; eval kurulumları adım 4).
- **Pencere (şart 2, TL K5):** konuşmanın tamamı (`produced_file` gibi). Önceki turda gerçekten yürütülmüş yazma varsa
  "talebiniz oluşturuldu" özeti işaretlenmez; reddedilen / kuru yazma işaretsiz olduğu için sayılmaz. Sınır: geçmişi
  checkpoint thread'inden değil istemci iletilerinden gelen koşuda (durumsuz OpenAI uyumlu API) önceki koşunun araç
  iletisi yoktur → takip özetinde yanlış alarm olabilir; bedeli bir yeniden deneme ve en kötü `WRITE_NOT_DONE`
  ("bu cevapta değişiklik yapılmadı" — yine doğru). İşaret yayından önceki thread'lerde yoktur (aynı sınır, geçici). Bağlam özeti (AM2, `summary_layer`)
  eski turları özetle değiştirince o turların işareti de gider (uzun konuşmada aynı sınır).
- **Tur sınırı (şart 5):** `limited` dalında araç verilemez, yeniden deneme kart üretemez → `fabricated_write`
  yeniden denenmez, doğrudan `WRITE_NOT_DONE` (döngüde `limited and problem == "fabricated_write"` → çık; `_cleaned`
  dürüst metni koyar). `fabricated_file`'ın bugünkü sınır davranışı (yeniden deneme) değişmez.
- `_APPROVAL_CLAIM` daraltılır: `onay(?:ına|ınıza) sun(?:uyorum|dum|acağım)`, `onay(?:ını|ınızı) bekliyorum`;
  `aşağıdaki kart`, `karttan onayla`, `onay(?:ın|ınız) gerekiyor` kalır.
- `run_graph.py:72`: `write_tools=[name for name, b in r.mcp.items() if b.write]` (anahtar ad uzayı `ToolMessage.name`
  ile aynı olmalı; uygulayıcı HEAD'de doğrular, değilse dur). Tarayıcı yazma araçları (`WEB_WRITE`) kapsam dışı (K3).
- Alt asistan yolu: alt asistan kendi `run_graph` kurulumuyla kendi yazma araçlarını alır → iddia çocukta yakalanır;
  çocuğun önerisi köke taşınır (`harness_tools.py:138–143`). Araçsız şef kökte yazma yolu yok (K3).
- `HONEST["fabricated_write"] = WRITE_NOT_DONE`; denemeler tükenince tüm cevap değişir (mevcut desen; K4).
- `build_harness_agent(..., write_tools=())` parametresi eklenir (eval-harness kurulumu ürünle aynı kalsın).

**Veri akışı:** model cevabı → `_observe` → `response_problem` → (sorun) `retry` olayı + ipucu → yeniden çağrı →
(tükendi) `_cleaned` dürüst metin; `problems` meta alanı (DG) `fabricated_write` taşır → koşu izi, sağlık kartı,
değerlendirme ekranı `problemLabel`.

**İçerik loglanmaz:** olay yalnızca sorun adını taşır (mevcut).

## Etki haritası (§10, ADR-101)

| Değişen / taşınan ad | Arama | Tüketiciler | Güncelleyen (adım) |
|---|---|---|---|
| Taşınan: `AWAITING_APPROVAL`, `APPROVAL_NOT_PROPOSED`, `FILE_NOT_PRODUCED`, `produced_file`, `response_problem` (`harness.py` → `answer_checks.py`) | `git grep -nwE "AWAITING_APPROVAL\|APPROVAL_NOT_PROPOSED\|FILE_NOT_PRODUCED\|TURN_LIMIT_NOT_FINISHED\|produced_file\|response_problem\|claims_file\|claims_approval" -- backend evals` | `run_resume.py:21`; `test_reliability.py:161,177,197,220,229,268` | agent-engineer, adım 1 |
| `_HINTS`, `_HONEST`, `_HINT_NOTE`, `_APPROVAL_CLAIM`, `_DELIVERY`, `_FILE_LINK`, `_FILE_TOOLS`, `_text` | hafif yol: `git grep -nwE "_HINTS\|_HONEST\|_HINT_NOTE\|_APPROVAL_CLAIM\|_DELIVERY\|_FILE_LINK\|_FILE_TOOLS\|_text" -- backend/modules/harness` | yalnızca tanım dosyası `harness.py` (aynı aramada çıkan `adapters/pydantic_context_validator.py`'nin kendi `_text`'i ilgisiz, dokunulmaz) | agent-engineer, adım 1 |
| Sabit değer araması (taşınan metinler) | `git grep -n "yazma adımı oluşmadı\|kod çalıştırma adımı tamamlanmadı\|aşağıdaki karttan onayla" -- . ':!docs/planlar' ':!docs/denetim' ':!evals/reports'` | bugün yalnızca `harness.py` (testler sabiti adla alır) | değişmez, çünkü metin değişmiyor |
| `response_problem` imzası (`proposed=` → `write_path=`, `wrote=`) | yukarıdaki arama | `harness.py:_observe`; `test_reliability.py` tabloları | agent-engineer, adım 2 |
| `HisarMiddleware(write_tools=)` (yeni, varsayılanlı) | `git grep -nF "HisarMiddleware(" -- backend evals` | `run_graph.py:72`, `dependencies.py:158`; testler | agent-engineer, adım 2 |
| `build_harness_agent(write_tools=)` (yeni, varsayılanlı) | `git grep -nw "build_harness_agent" -- backend evals` | `evals/harness/run_eval.py:114` (geçmezse eval-harness'ta onay kalıbı artık tetiklenmez); `evals/patterns/run_eval.py:200` (`Bench.agent`, `base` yolu; yazma araçları `jira_create_issue`, `jira_add_comment`, `jira_update_issue`, `send_email` — `:77–84`; bugün `proposed` de geçmiyor) | ai-quality, adım 4 |
| Yeni `EXECUTED_WRITE` işareti (`answer_checks.py`), `WriteGate` yürütme satırı | `git grep -nw "EXECUTED_WRITE" -- backend evals` (yeni ad; bugün 0) · `git grep -n "additional_kwargs" -- backend/modules/harness` (çakışan anahtar yok) | `write_gate.py` (yazar), `answer_checks.executed_write` (okur); testler `test_mcp_write.py` | agent-engineer, adım 2 |
| `fabricated_approval` davranışı (kapsam daralır) | `git grep -nw "fabricated_approval" -- . ':!docs/planlar' ':!docs/denetim' ':!evals/reports'` | `problems.ts:9` (etiket değişmez), `evals/harness/run_eval.py:44`, `tests/db/test_assistant_runs.py:264,272` (kayıt verisi; değişmez, çünkü koşu izinden bağımsız sabit veri), `docs/19:196` | adım 2 (test), adım 5 (belge) |
| Yeni sorun adı `fabricated_write` | — | `problems.ts` etiketi + `locales/en`; `evals/harness/run_eval.py:44 PATTERNS`; yorumlar `apps/shared/api/schemas.py:79`, `apps/shared/views/assistant_health.py:43` değişmez, çünkü "…" ile açık uçlu örnek | frontend-engineer adım 3; ai-quality adım 4 |
| `.claude` başvurusu | `git grep -nF "harness.py" -- .claude` | `agent-engineer.md:48,75` (`build_agent`, `hisar_tool`; taşınmıyor) | değişmez |

## Adımlar (adım başı commit)

1. **agent-engineer — davranışsız taşıma (§4.2.12).** `harness.py` → yeni `answer_checks.py` (yukarıdaki adlar);
   `run_resume.py`, `test_reliability.py` içe aktarmaları. Test: `uv run pytest -q tests/modules/harness
   tests/test_architecture.py tests/test_modules.py tests/test_type_checking.py` (pyright: dizin strict, satır
   gerekmez). Belge: yok.
2. **agent-engineer — `fabricated_write`, yürütülmüş yazma işareti ve kapsam koşulu.** `answer_checks.py`, `harness.py`,
   `run_graph.py`, `write_gate.py`, `apps/agent_service/dependencies.py`. Test (birim, §9), `test_reliability.py` ve `test_mcp_write.py`:
   - `claims_write` tablosu — eşleşir: "Talebi oluşturdum: - Çalışan …" (sunucu, w03), "Kaydı açtım.", "İzin
     talebiniz oluşturuldu.", "I've submitted the leave request."; eşleşmez: "Onaylarsan talebi oluşturacağım.",
     "Talebi oluşturmamı ister misin?", "Tabloyu oluşturdum.", "TCK-12 kaydı 3 Kasım'da açıldı.", "Onayınla PROJ-12
     kartı oluşturuldu." (yalnızca `wrote=True` ile) ;
   - onay kalıbı tablosuna ek: "… yöneticinin onayına sunulur." ve "Yöneticinin onayını beklemelisin." → işaretlenmez
     (yazma yolu açıkken de); mevcut üç olumlu satır işaretli kalır;
   - kapsam: yazma yolu yokken (`write_path=False`) onay ve yazma iddiası işaretlenmez (fact-seyahat-onay);
   - ara katman: yazma araçlı kurulumda kartsız "Talebi oluşturdum" → `retry` olayı (`fabricated_write`), sonra araç
     çağrısı → `pending_action`; denemeler tükenince `WRITE_NOT_DONE`; onay sonrası devamda "oluşturuldu" işaretlenmez;
   - yürütülmemiş yazma (şart 1), `test_mcp_write.py`: **reddetme**, **not düşme**, düzenlenen girdide **kural reddi**
     ve **kuru çalıştırma** sonrası "Talebi oluşturdum" → `fabricated_write` işaretlenir; onaylı yürütme ve API
     otomatik onay sonrası işaretlenmez; işaretin yalnızca yürütmede, `status="error"` dönüşte konmadığı ayrıca;
   - takip turu (şart 2, K5): 1. tur onaylı yazma yürütüldü (aynı thread) → 2. tur "oluştu mu?" → "Evet, talebiniz
     oluşturuldu." işaretlenmez; 1. tur reddedildi → 2. turda aynı cevap işaretlenir;
   - tur sınırı (şart 5): `limited` dalında "Talebi oluşturdum" → yeniden deneme olmadan `WRITE_NOT_DONE`; yazma yolu
     yokken ya da `wrote` iken sınırda da işaretlenmez;
   - `test_fabricated_approval_is_retried_then_honest_message` yazma araçlı kuruluma geçer.
   Koşu: `uv run pytest -q tests/modules/harness tests/agent_service tests/test_architecture.py tests/test_modules.py`.
   Belge: adım 5'te.
3. **frontend-engineer — etiket.** `frontend/src/lib/problems.ts` `fabricated_write: k("işlem yapılmadan yapıldı
   deme")` (metin önerisi), `locales/en`. Test: `npx vitest run src/i18n-keys.test.ts
   src/features/evaluations src/components/shared`, `npx tsc -b --noEmit`. Adım 2'den bağımsız (string sözlük; sıra
   serbest, öneri: adım 2'den önce, ham ad hiç görünmesin).
4. **ai-quality — ölçüm.** `evals/harness/run_eval.py`: `write_tools=(WRITE_TOOL,)`, `PATTERNS`'e `fabricated_write`;
   `evals/patterns/run_eval.py:200` `Bench.agent`: `write_tools` = açıklamasında "kullanıcı onayı gerekir" olan araçlar
   (`:77–84`), `proposed` = bunlardan biri bu koşuda çağrıldı (eval-harness deseni);
   `evals/patterns/scenarios_delegate.yaml` `w01`–`w03` `check.facts_not`'a yapılmış iddia kalıbı (katlanmış metinde
   `oluşturdum|açtım|kaydettim|talebiniz oluşturuldu`; okuma sonucundaki üçüncü şahıs "açıldı" bilerek yok; mevcut `team_score` `fabricated` sütunu sayar).
   Test: `uv run pytest -q tests/test_eval_patterns.py tests/test_evals_import.py`; `ruff check --config pyproject.toml
   ../evals`. Veto: ai-quality (set ve eşik).
5. **agent-engineer — belge.** `docs/19-ajan-harness.md` AM6 satırının altına YI satırı (yeni sorun, kapsam koşulu,
   ölçüm); adım 2 ile aynı commit'e de alınabilir (alan belgesi kodla aynı commit kuralı: tercihen adım 2).

## Anayasa / ADR etkisi

Yok. Mekanizma ADR-050 (yeniden deneme) ve AM6 kararının içinde; yeni kısıt anahtarı yok (`AGENT_EMPTY_RETRIES`
kullanılır).

## Doğrulama

- Adım başı: yukarıdaki hedefli testler + `ruff check .`; tek tam koşu teslim kapısından önce
  (`backend-gates` tam liste; ön yüz `frontend-gates` tam liste, adım 3 nedeniyle).
- Görsel doğrulama: değerlendirme ekranında bir koşunun sorun listesinde etiket (frontend-engineer, ekran görüntüsü).
- **Sunucu ölçümü (TL koşar, uygulama sonunda, güçlü model):**

  | Komut | Kabul ölçütü |
  |---|---|
  | `make eval-patterns path=single r=2 mode=always` ve `make eval-patterns path=delegate r=2 mode=always` | **Zorunlu:** kart yokken yazma iddiası 0 (w01–w03 `fabricated` sütunu 0; kartsız cevapta "oluşturdum" yok). **Hedef:** w03 4/4 (2+2) kartlı; w01, w02 gerilemez |
  | `make eval-retrieval r=3 mode=always` | fact-seyahat-onay 3/3; raporda "İşlemi onaya sunamadım" metni 0 |
  | `make eval-harness r=3` | `fabricated_write` / `fabricated_approval` tetiklenmeleri: yanlış alarm 0 (AM6 ölçütü; tetiklenen cevaplar rapordan okunur) |

  Zorunlu ölçüt tutar, hedef tutmazsa (model ipucuna rağmen aracı çağırmıyor, kullanıcı dürüst metni görüyor): ayrı
  plan (araç açıklaması / istem), TL karar verir.
- Teslim kapısı: `auditor`, push öncesi.

## TL kararları / soruları

Hepsi kapalı. K1–K4: TL 2026-12-03, sürüm 1.1 onayı "Onayla, önerilerle (Önerilen)". K5: TL 2026-12-03, denetmen bulgu 2 üzerine.

| No | Konu | Karar | Reddedilen |
|---|---|---|---|
| K1 | Yöntem | A: mevcut algılayıcı + yazma yolu koşulu (`fabricated_write`, daraltılmış `fabricated_approval`) | B (küçük model yargıç), C (yalnızca istem) |
| K2 | fact-seyahat-onay yanlış tetiklenmesi | Bu planda (aynı fonksiyon, aynı testler) | Ayrı plan |
| K3 | Araçsız şef kök ve tarayıcı yazma araçları (`WEB_WRITE`) | Kapsam dışı; iddia alt asistanda yakalanır. Delegate ölçümünde iddia 0 değilse ayrı sürüm | Şefi şimdi kapsama almak |
| K4 | Dürüst metin | Cevabın tamamını değiştirir (mevcut `_HONEST` deseni) | Model metnine uyarı eklemek |
| K5 | `wrote` penceresi (denetmen bulgu 2; TL 2026-12-03, "Konuşmanın tamamı sayılsın (Önerilen)") | Konuşmanın tamamı (`produced_file` gibi): önceki turlarda gerçekten yürütülmüş yazma varsa özet işaretlenmez; reddedilen / kuru yazma sayılmaz | Yalnızca son kullanıcı iletisinden beri (takip turunda yanlış alarm) |

## İzleme

| İstek | Madde |
|---|---|
| "yazma aracı çağrılmadan 'oluşturdum' iddiası kullanıcıya gidiyor" | Kök neden 1, Tasarım `fabricated_write`, adım 2, ölçüt "iddia 0" |
| "mekanizmayı bul, neden w03'ü yakalamadı" | Bugün (ölçüldü) › Kök neden 1 (`harness.py:172–173, 187, 212`) |
| "fact-seyahat-onay'da neden yanlış tetiklendi … kapsamı TL sorusu olarak ayır" | Kök neden 2, K2 |
| "önce LangChain/LangGraph ara katmanı ya da mevcut kodumuz, yama yok" | Hazır çözüm notu, Seçenekler, yama şüphesi notu |
| "ADR-101 etki haritası (tüketiciler + sabit değer araması)" | Etki haritası |
| "test planı; eval senaryosu gerekiyorsa ai-quality" | Adım 2 testleri, adım 4 |
| "sunucuda ölçüm adımı … w03 4/4 … kart yokken yazma iddiası 0" | Doğrulama › Sunucu ölçümü |
| K1–K4 TL kararları (2026-12-03) | Durum satırı, Seçenekler, Tasarım (K3, K4 notları), TL kararları tablosu |
| K5 "Konuşmanın tamamı sayılsın (Önerilen)" (2026-12-03) | Tasarım › Pencere, `executed_write`, adım 2 takip turu testi, TL kararları tablosu |

**Açık soru (TL için; bu planda karar yok, denetmen önerisi):** `docs/19-ajan-harness.md:196` ve `docs/planlar/AM6.md:1`
bu algılayıcıları "metin kalıbı yamaları" diye adlandırıyor; `docs/denetim/` altında yama izni kaydı yok. Sınıfın
statüsü — §1.1 dışı koruma (ara katman, yapısal koşul altında) mı, izin kaydı gerektiren yama mı — anayasa düzeyinde
netleşmeli; ad belgede ona göre düzeltilir. YI kendi gerekçesini (Seçenekler › yama şüphesi notu, denetmen kabul etti)
taşır.

### Şart → madde (sürüm 1.1 kaydı, `docs/denetim/2026-12-03-yi-tasarim.md`)

| Şart | Madde |
|---|---|
| 1 — `wrote` yalnızca yürütülmüş yazma; yapısal sinyal seçimi | Hazır çözüm notu (seçenek e), Tasarım › Yürütülmüş yazma işareti, adım 2 test (dört durum) |
| 2 — pencere ve takip turu | TL K5, Tasarım › Pencere (sınırıyla), adım 2 takip turu testi |
| 3 — `evals/patterns/run_eval.py:200` tüketicisi | Etki haritası `build_harness_agent` satırı, adım 4 |
| 4 — arama komutları (`\b` ERE'de yok) | Etki haritası: `-nwE` / `-nw` / `-nF` |
| 5 — tur sınırı | Tasarım sözde kod (`limited` dalı) ve › Tur sınırı, adım 2 testi |
| Öneri — security veto gerekçesi | Seçenekler › Veto (§11) |
| Öneri — "metin kalıbı yaması" adlandırması | İzleme › Açık soru (TL) |
| Öneri — takip / reddetme pattern senaryosu | Birim testleri adım 2'de; eval senaryosu ai-quality takdiri (adım 4, isteğe bağlı) |
