PLAN SÜRÜMÜ: `a4a8e889d5eb413937d73ddabc8c8e94c54fca2e` — `docs/planlar/AKB.md` (sürüm 2)
KARAR: UYGUN
ÖZET: Sürüm 1 kaydındaki üç bulgu ve iki öneri planda işlenmiş. Bulgu 1 ve 2'deki TL kararları ("Yönetme iznine bağla (Önerilen)", "Asistanlar yönlendirmesinde bir satır (Önerilen)") commit iletisinin `TL onayı:` satırında. Yeni sürümün getirdiği iddiaları kodda doğruladım. Yama, yeni bağımlılık, kural kapsamı değişikliği ya da başka sahipli tüketici yok.
BULGULAR (önem sırasıyla): yok.

Şartların durumu (önceki kayıt: docs/denetim/2026-12-08-akb-tasarim.md, ŞARTLI UYGUN @ ad34e555; 3de9c60f'den beri değişmemiş, `git diff 3de9c60f HEAD -- <kayıt>` boş):
1. Koleksiyonlar yönlendirmesi göremeyeceği sekmeye gönderiyordu → karşılandı.
   - Planda:
     - Kabul tablosunda Koleksiyonlar `knowledge.collections.manage`; görüp yönetemeyen kullanıcıda yönlendirme çıkmıyor (plan satır 81-87).
     - `START_LINKS` Koleksiyonlar satırında `perm: "knowledge.collections.manage"` ve sekme koşulu yorumu (satır 295-297).
     - Gömme cümlesi "koleksiyonları yönetiyorsan …" (satır 279-280).
     - Adım 3 testinde görüp yönetemeyen ve yalnızca yöneten durumları ayrı (satır 378-380).
   - Kodda: izin sekmenin görünme koşuluyla aynı. `collection-detail.tsx:155` → `access.ts:13` → `records.py:144-146` (`COLLECTIONS_MANAGE`).
2. Yerleşik doküman asistanının API bilgisi kayboluyordu → karşılandı.
   - Asistanlar açıklaması `assistant:document-assistant` adını taşıyor (satır 48, 308-309).
   - `ASSISTANT_MODEL` silinmiyor, tüketicisi değişiyor (etki haritası satır 232).
   - Adım 3 testi model adını denetliyor (satır 376).
   - Risk bölümünde, asistanları görme izni olmayanın bu bilgiyi portalda görmeyeceği açıkça yazılı (satır 113-114).
3. K1 metni durum satırı ile gövde arasında çelişiyordu → karşılandı. Durum satırındaki not kalkmış. Ne değişir 1, K1, Tasarım › adım 2, eklenen çeviri listesi ve adım 2 testi aynı metni taşıyor: "Arama sonuçları şu modelle sıralanır: <ad>". Bu metin maketteki metinle aynı.
- Öneri 1 (rotada süzülmüş liste) → benimsenmiş: `START_LINKS` ve rotada `filter(can)` (satır 291-298).
- Öneri 2 (izin yorumu) → benimsenmiş: `start-links.ts` yorumu ve test yorumu.

Yeni sürümün iddialarını şöyle doğruladım:
- `Perm` tipi var ve `can(me, perm: Perm)` imzası tutuyor: `frontend/src/lib/permissions.ts:66,72`.
- Değişken `i18nKey`: `i18n-keys.test.ts:19` anahtarı `k("…")` çağrısından topluyor, plan metinleri `k()` ile işaretliyor. `lib/i18n.ts:28-29`'da `keySeparator: false` ve `nsSeparator: false`; açıklamadaki ":" ad alanı ayırıcısı olarak okunmaz.
- `features/api-keys` → `@/lib/api-examples/chat` içe aktarımı katman kuralına uyuyor (emsal `collections/components/api-panel.tsx:8`). Rota `features/api-keys/start-links.ts`'i içe aktarabilir. Özellikler arası içe aktarma yok.
- Plan yalnızca bu commit'te değişti: HEAD = a4a8e889, plan SHA'dan beri değişmemiş.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok.
ÖNERİLER (karar etkilemez):
- `locales/en/api-keys.json`'daki Asistanlar açıklamasının İngilizce karşılığı `<code>{{model}}</code>` etiketini ve yer tutucusunu korumalı. `i18n-keys` testi etiket eşleşmesini denetlemiyor. Adım 3 testi model adını Türkçe dilde denetliyor; İngilizce çeviri görsel doğrulamada bakılsın.
