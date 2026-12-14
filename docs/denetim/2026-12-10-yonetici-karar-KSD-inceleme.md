# KSD inceleme bulguları — yönetici kararı (ADR-102 madde 2 (A))

Plan: `docs/planlar/KSD.md` sürüm 2 @ d92679e9. İnceleme: reviewer, `main(5059b3d3)..d558174b`, sonuç DÜZELTİLMELİ.

1. YÜKSEK 1 (S5 `_WORD` iki yerde; ayrıştırma kuralı harness'ta ikinci kopya): `hisar_core.gateway_errors` tek açık
   ayrıştırıcı sunar (`parse_block_message(text) -> tuple[str, str | None] | None`: tam eşleşme, kelime etiketi boş,
   taraf yalnızca input/output); `guardrail_block` onu kullanır (platform-engineer, commit 1). Harness `_block` /
   `_SYNTHETIC` / `_raise_stream_error` aynı işlevi kullanır; harness'taki `_WORD`, `_SIDES` ve ifade silinir
   (agent-engineer, commit 2). Davranışsız; var olan testler kanıt. Ara commit'te S5 ihlali sürer, hat sonu yeşil.
2. YÜKSEK 2 (`.claude/agents/agent-engineer.md:59` çapası kırık): `.claude` metni değişmez. Harness'ta çapalı satır
   korunur: notlar `messages` değişkenine önce yerleştirilir, `base = request.override(tools=tools, messages=messages)`
   satırı aynen kalır, girdi kipi ayarı ayrı bir `override(model_settings=…)` ile eklenir (agent-engineer, commit 2 ile
   birlikte ya da ayrı). Davranışsız.
3. ORTA (dış onay kayıtları): public-api-engineer'dan adım 8 son onayı ve 02c3e3c1 (akışta kelime engelinde
   `details` ilk kez dolu) onayı alınır, `docs/denetim/2026-12-10-ksd-public-api-8-b1.md` olarak aynen yazılır.
4. DÜŞÜK (ön yüz, frontend-engineer, tek commit): onay kartında "respond" kararı girdi engeline takılırsa kullanıcının
   yazdığı metin kutuya döner; sayfadan çıkıp dönünce düşen tur varken engel iletisi korunur. Testli.
5. DÜŞÜK (adım 4 test-engineer danışması kayıtsız): teslim raporunda belirtilir.
6. "Denetmene" notu (girdi kipi değer kümesi harness ve guard'da ayrı): teslim kapısında denetmenin kararına bırakılır.
