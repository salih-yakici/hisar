# KSD tasarım kapısı (2. tur) — denetmen kararı (aynen)

PLAN SÜRÜMÜ: `fe143702b28cceca513533bbfe0374ebd8a7648a` — `docs/planlar/KSD.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: Sürüm 1 kaydının iki şartı ve iki teslim notu plan metninde içerik olarak karşılanmış. Teknik engel kalmadı. Ama sürüm 2 TL'ye gösterilmeden commit'lenmiş: commit iletisinde sürüm 1'in TL sözü yeniden kullanılmış ve "teslimde TL'ye raporlanır" yazıyor. Değişen metnin bir kısmı da yöneticinin kendi kararıyla yapabileceği değişiklik türünde değil. Bu yüzden UYGUN veremiyorum.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 › "ŞARTLI UYGUN kod izni değildir" ve "Karar plan sürümüne bağlıdır"; ADR-102 madde 2] commit `fe143702` iletisi: `TL onayı: 2026-12-10 — "Son mesajın önüne (Önerilen)" (KSD kararları değişmedi)` ve `Yönetici kararı: davranışsız plan metni tamamlaması; … teslimde TL'ye raporlanır`.
   Sorun:
   - §10'a göre şartlar plana işlenir ve değişen plan TL'ye gösterilir; ancak ondan sonra denetmen UYGUN verir.
   - ADR-102 madde 2'ye göre plan metni yalnızca (C) türünde değişir. (A) uygulama kararı, uygulamayla plan arasındaki farkı kayda geçirmek içindir; plan metnini değiştirme yolu değildir.
   - Sürüm 2'deki değişikliklerin bir kısmı açıkça (C) türünde:
     - ADR-104 ek metni değişti (anayasa / ADR metni).
     - Adım 10'a güvenlik davranışı eklendi: `judge` kipinde `text_roles` tutmazsa `ends_with_user` kuralına düşülüyor. Bu "güvenlik, kiracı ve yetki" maddesine giriyor.
     - Yeni bir dış API test adımı (8b) eklendi.
   - Sürüm 1'den kalan TL sözü, sürüm 2'nin onayı yerine geçmez. Satır `tl_approval.py` biçim denetiminden geçer, ama bu sürümün onay kanıtı değildir (§10: "TL onayının kanıtı … onaylanan plan commit'i").

   Düzeltme: sürüm 2'yi (özellikle ADR-104 ek taslağındaki reddedilenler ve geri dönüş koşulu ile adım 10'daki düşüş kuralını) TL'ye göster. TL'nin bu sürüme verdiği sözle yeni bir onay commit'i at. İçerik değişmezse yeniden çağrıldığımda yalnızca bu şartı doğrulayıp UYGUN veririm.

Şartların durumu (önceki kayıt `docs/denetim/2026-12-10-ksd-tasarim.md`, 9ae00159):
- Bulgu 1 (düz model akışındaki engel çerçevesi dış tüketici olarak etki haritasına girmeli) → içerik olarak karşılandı.
  - Etki haritasında yeni satır var: "düz model akış hatası çerçevesi `message` (dış yüzey, docs/03:2182-2185 S2)".
  - Adım 8: onay bu yüzeyi de kapsıyor.
  - Adım 9: `docs/03:2184` cümlesi ve "Dış sözleşme değişiklikleri" satırı.
- Bulgu 2 (ADR-104 ekinin biçimi) → içerik olarak karşılandı. Ek taslağında artık reddedilenler var: (a) Redis ile tekilleştirme, (c) ön aramayı öne almak, ayrıca işaret tanıma. Geri dönüş koşulu da yazılı: `input` iddiası kaldırılır, `ends_with_user` kuralına dönülür, not son kullanıcı iletisinin önünde kalır.
- Teslim notu a (`test_eval_patterns.py:272`) → karşılandı. Etki haritasındaki `HisarMiddleware` satırına girdi. Adım 3'te `Yönetici kararı:` kaydı ve ileti satırı var.
- Teslim notu b (`test_chat_api.py`'de `side` durumu) → karşılandı. Adım 8b'de agent-engineer yazar, public-api-engineer onaylar. `tests/agent_service` yolu test edilen kodun sahibinin olduğu için sahiplik doğru.
- Öneriler → plana işlenmiş:
  - Adım 7: mantık `use-chat-run.ts`'te (aynı sahip); dosya 400 satırı aşarsa durulur.
  - Kabul 4 ve K2 "Sınır": yeniden deneme sayımı yazıldı.
  - Adım 10: `text_roles` tutmazsa bugünkü kurala düşülür, test edilir. Bu, bugünkü davranışla eşdeğer bir açık-hata; security danışması adımda duruyor.
  - Adım 12: öykünme `litellm_body` ve `MEASURED` üzerinden kuruluyor.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok (karar ŞARTLI UYGUN). Sürüm 1 kaydının iki teslim notu sürüm 2'de plan maddesi oldu (adım 3 ve 8b). Teslimde bu adımlar olarak doğrulanacak.

ÖNERİLER (karar etkilemez):
- Adım 3'teki yönetici kararı kaydının yolu yer tutucuyla yazılmış: `docs/denetim/<tarih>-yonetici-karar-ksd-eval-patterns.md`. Uygulamada kayıt `docs/denetim/README.md` adlandırmasıyla, ilgili commit'ten önce yazılmalı.
