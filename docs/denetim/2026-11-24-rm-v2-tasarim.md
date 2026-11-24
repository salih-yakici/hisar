PLAN SÜRÜMÜ: `d0115916b290cb30ebc92ba9747ab04fe867a25d` — `docs/planlar/RM.md` (sürüm 2)
KARAR: UYGUN
ÖZET: Sürüm 1 kaydının (`docs/denetim/2026-11-24-rm-tasarim.md` @ 533cc2c1, ŞARTLI UYGUN) yedi şartı da planda karşılandı ve dayandıkları kod iddiaları doğrulandı. TL'nin şart 1 ("İlk araç turu bitene kadar metni tut") ve şart 4 ("Şablon talimatını düzelt") kararları tasarıma, adımlara ve testlere işlendi. K9 anayasa boşluğu ADR-098 ek 1 ile kapandı (`docs/denetim/2026-11-24-k9-anayasa-incelemesi-2.md`, UYGUN); plan bu kurala bağlı.

Ön koşullar: Commit iletisinde `TL onayı: 2026-11-24 — "Onaylıyorum (Önerilen)"` satırı var. `git diff d0115916 -- docs/planlar/RM.md` boş. Sürüm 1 kaydı eklendiği commit'ten (d6d73335) beri değişmemiş.

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (sürüm 1 kaydı):
1. auto kipinde akış ile son cevabın tutarlılığı; kurtarılan ve alt görev devamı turları; adım 3 cümlesi → karşılandı.
   Kanıt: RM.md › Tasarım › "Akış: ilk araç turu bitene kadar metin tutulur". Kural tek yerde (`RunState`); araçla biten iletinin metni akmaz, araçsız ileti tek parça akar, arama zaten koşmuşsa tutma yapılmaz. Adım 3 › Test (motor ve akış) (a)–(h) çalışan davranışı ölçüyor. Eski "görünür davranışı değiştirmez" cümlesi kalkmış, yerine üç maddelik "Görünür değişiklik" gelmiş.
   Dayanaklar doğrulandı:
   - Kurtarmada adımlar akıştan önce geri yükleniyor: `restore_trail` (tool_middleware.py:247-255), çağrısı engine.py:357-361, `stream_graph`'tan önce.
   - "general" bekleme türü mevcut (domain/wait.py:30). `step_started` olayı araç adı taşımıyor (tool_middleware.py:120-129); yeni olay türü gerekmiyor.
   - İletinin bittiği anlaşılabiliyor: `GatewayChatModel._astream` her iletinin sonunda boş içerikli, `tool_call_chunks` taşıyan bir son parça üretiyor (gateway_model.py:108-114).
   "Yama değildir" gerekçesi (madde 3) doğru: kanala ya da asistana özgü bir dal yok, akış kapısı yeni kuralla tutarlı tutuluyor.
2. public-api-engineer onayının zamanı ve sürüm notu → karşılandı.
   Kanıt: Tasarım › Dış API ve adım 3 başlığı: onay adım 3'ün commit'inden önce alınacak. Sürüm notu satırına plan önceden karar vermiyor; kararı onayda public-api-engineer veriyor; satır eklenmezse gerekçesi kayda geçecek (adım 6, "Sonra" paragrafı). §11 Yetki ve §17 madde 12 ile uyumlu.
3. Kullanıcı tarafı sözleşme testi → karşılandı.
   Kanıt: Adım 1 › Test (sözleşme, kullanıcı tarafı): `tests/contracts/studio/test_definitions.py` modül belgesine harness maddesi; anahtar yokken ve saklı değer bilinmeyenken `ROUTED`; doğrulamada indirgeme; sahte ve Postgres kapsamında aynı test. Dosya listesinde de var. §9 ve §13 ile uyumlu.
4. Şablondaki "önce ara" talimatı → karşılandı (TL seçeneği a).
   Kanıt: Tasarım › Kök şablon talimatı ve adım 5. `catalog/general-document.yaml` (bugün `version: 2`, satır 18'de talimat) `version: 3` olacak. Sahibi platform-engineer, veto ai-quality (team-workflow matrisi `catalog/*.yaml`). Mevcut asistanların kopyalanmış talimatı değişmeyecek, yalnızca `available_update` bildirimi görecekler (studio/domain/template_update.py:6). Ölçüm setinde "şablon talimatlı asistan × chat" ekseni var (adım 8).
5. Radyo grubu bileşeni → karşılandı.
   Kanıt: Dosya listesinde ve adım 7'de `frontend/src/components/ui/radio-group.tsx` var. Yeni bağımlılık gerekmediği doğrulandı:
   - `shadcn` kurulu (frontend/package.json:65), `components.json` var.
   - `radix-ui` RadioGroup'u dışa açıyor; `node_modules/@radix-ui/react-radio-group` mevcut.
   - Proje kalıbı (`import { cn } from "cn"`, `from "radix-ui"`) switch.tsx'te.
   Adım 7'de `git diff package.json package-lock.json` boş olmalı. Klavye testi eklenmiş.
6. Hazır çözüm notunda `response_format` → karşılandı.
   Kanıt: Notta "sağlayıcı tarafında kısıtlanması" satırı var. Gerekçe doğru: `GatewayChatModel._body` yalnızca `model`, `temperature`, `messages`, `max_tokens`, `metadata`, `user`, `tools` alanlarını yazıyor (gateway_model.py:67-82); Ç1 sınırı; vLLM'de json_schema bu depoda ölçülmedi.
7. ai-quality kendi adımını incelemesin → karşılandı.
   Kanıt: Adım 8 başlığına göre inceleme reviewer'da. "Sonra" paragrafında ai-quality vetosu yalnızca adım 3, 4 ve 5'i kapsıyor (§11 Kendi işini denetlememe).

Sürüm 1 önerileri: K4'ün sonucu docs/07 ve docs/03'e yazılacak. `DefinitionIO.retrieval_mode: RetrievalMode` (sözleşmedeki enum doğrudan). `parse_template` yolu düzeltildi (`studio/domain/template_rules.py:13-19`). `ROUTER_MAX_TOKENS` ile `enable_thinking: false` bağımlılığı ve `unparsed` oranı yazıldı ve test edilecek. Dördü de işlenmiş.

K9: ADR-098 ek 1 yürürlükte (`.claude/skills/team-workflow/SKILL.md:125-128`, ANAYASA §11 satır 757). Kapalı listede `frontend/src/lib/{openapi.json,ops-openapi.json,api-types.gen.ts,ops-api-types.gen.ts}` ve `infra/limits.toml`'da yeni kısıt anahtarı satırı var. Adım 1 ve 2 bu listeye uyuyor.

ÖNERİLER (karar etkilemez):
- Adım 1 ve 2'nin commit iletisine, kaynağa bağlı her dosya için kuralın istediği satır yazılsın: `Bağlı dosya: <yol> (sahip: <rol>, danışıldı)`. Teslim kapısı commit sahipliğini bu satırla ölçecek; plan satırı adıyla anmıyor.
- Tutma başlarken yazılacak `step_started` (`kind: "general"`) olayı, `started_event`'e uydurma bir araç adı verilerek üretilmesin. Türü doğrudan alan küçük bir yol tercih edilsin. Aksi hâlde `wait_kind`'ın "bilinmeyen araç → general" dalına yaslanan örtük bir bağ oluşur.
- İletinin bittiğini anlamak için çerçevenin alanı (`AIMessageChunk.chunk_position = "last"`, langchain_core messages/ai.py:430) `GatewayChatModel`'in son parçasında işaretlenebilir. Böylece `stream_graph` kendi sezgisine dayanmaz.
- public-api-engineer'ın adım 3 onayına ilk iletinin tek parça gelmesi de açıkça dahil edilsin: /v1/chat/completions akışında parçalanma değişiyor, biçim değişmiyor.
- Planın Durum satırında hâlâ "TL onayı (sürüm 2): —" ve "TL'ye gösterilecek" yazıyor. Onayın kanıtı commit iletisi (§10); bir sonraki plan dokunuşunda Durum satırı güncellensin. Bu kararı etkilemez; satırı şimdi değiştirmek plan sürümünü değiştirir.
- Adım 5 sonrası `backend/tests/contracts/studio/fakes/template_catalog_store.py:25` (`"general-document": (2, 5)`) ile şablon sürümü arasında bir bağ varsa güncellensin; testin gevşetilmeden geçtiği teslim kapısında ölçülecek.
