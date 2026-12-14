PLAN SÜRÜMÜ: `a4a8e889d5eb413937d73ddabc8c8e94c54fca2e` — `docs/planlar/AKB.md` (sürüm 2) — teslim kapısı, aralık 93f6ee4a..ec82b775
KARAR: UYGUN
ÖZET: Planın üç adımı yazıldığı gibi uygulanmış; fazla ya da eksik iş yok. Tek sapma hat içi sıra (1 → 3 → 2): ADR-102 madde 2 (A) kapsamında, commit'lerden önce kayda geçmiş ve ilgili commit'lerde `Yönetici kararı:` satırı var. Kapıların hepsini kendim koştum, hepsi yeşil.
BULGULAR (önem sırasıyla): yok.

Kapı ön koşulları (§10):
- Tasarım kaydı `docs/denetim/2026-12-08-akb-tasarim-2.md` UYGUN @ a4a8e889.
- `git diff a4a8e889 HEAD -- docs/planlar/AKB.md` boş.

Kapsam (ADR-102 madde 2), `git diff --stat 93f6ee4a..HEAD`: 23 dosya, +307 / −446.
- Adım 1 (33f63d02):
  - `create-key-dialog.tsx`: `KeyUsage` ve `className` kalktı, K2 satırı geldi, Esc ve dışarı tıklama koruması aynen;
  - `key-usage.tsx` ve testi silindi;
  - `canSeeModels` `ApiKeysPanel`'den ve rotadaki çağrıdan kalktı;
  - yeni `create-key-dialog.test.tsx` planlanan altı beklentiyi taşıyor.
- Adım 3 (d08899fc):
  - `features/api-keys/start-links.ts`'te `START_LINKS`; Koleksiyonlar `knowledge.collections.manage`, sekme koşulu yorumuyla;
  - rotada `START_LINKS.filter((l) => can(me, l.perm))`;
  - `Quickstart({ links })`: cümle, adres, "Nereden başlamalı?" ve `Trans` ile `ASSISTANT_MODEL`;
  - `quickstart.test.tsx` planlanan dört izin durumunu kapsıyor.
- Adım 2 (31e55a92):
  - `SERVICE_IDS` dört değere indi;
  - asistan ve bilgi tabanı blokları, `searchExample` ve bilgi tabanı sabitleri silindi;
  - `reranker` gömme hizmetine taşındı ve K1 metni maketteki gibi;
  - gömme ayrıntısı "koleksiyonları yönetiyorsan" diyor;
  - `SERVICE_ICONS` ve sayfa etiketleri güncel;
  - `?model=knowledge` adresten düşme testi eklendi.
- ec82b775: `git diff --word-diff=porcelain` yalnızca boşluk değişikliği gösteriyor; sözcük ve davranış farkı yok.
- Silinen testler (`key-usage.test.tsx`, `searchExample` testi, asistan / bilgi tabanı beklentileri) planda adıyla silinmesi yazılı olan kodun testleri; kalan beklentilerde zayıflatma yok.

Uygulama kararı:
- `docs/denetim/2026-12-08-yonetici-karar-AKB.md` (42eba871) d08899fc ve 31e55a92'den önce yazılmış.
- Gerekçe doğru: S16 kuralı yalnızca testte kullanılan `lib` dışa aktarımını ihlal sayar. Önce tüketici eklenip sonra eski kullanım kaldırılınca her commit yeşil kalıyor.
- "Hat içi sıra" ADR-102 madde 2 (A) listesinde açıkça var; (C) listesindeki hiçbir konuya dokunmuyor.
- Yönetici kararının uygulandığı iki commit'te `Yönetici kararı:` satırı var.
- Tasarım kaydında `TESLİM NOTLARI` yok. Kayıttaki öneri (İngilizce çeviride `<code>{{model}}</code>`) karşılanmış: `locales/en/api-keys.json:49`.

Sahiplik ve kurallar:
- Kod commit'leri yalnızca `frontend/` ile alan belgesi `docs/10`'a dokunuyor (frontend-engineer, kodla aynı commit'te); kayıt `docs/denetim/` altında (yönetici).
- Taban, izin listesi ya da kural dosyası değişmedi. Arka uç, şema ve üretilen dosyalar değişmedi.
- 400 satırı aşan dosya yok.
- Özellikler arası içe aktarma yok: `features/api-keys` → `@/lib/api-examples/chat`.
- İzin denetimi `can()` ve tipli `Perm` ile; rol adı kullanılmıyor.
- Kaldırılan çeviriler başka yerde kullanılmıyor. `"(yeni sekmede açılır)"` `ops.json:95`'te kalıyor; "Geri alınamaz …" anahtarı yerinde, yalnızca sondaki virgül değişti.

Ölçüm (kendim koştum, wt-akb @ ec82b775, çalışma ağacı temiz):
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0 ("9 commit denetlendi, 0 sorunlu").
- `npx tsc -b --noEmit` → 0.
- `npm run lint` → 0.
- `npx prettier --check src e2e` → 0.
- `npx vitest run` → 0; 183 dosya, 810 test geçti. `src/enum-maps.test.ts`: 5 test geçti, bekleyen yok.
- `npx vite build` → 0; ardından `git status` temiz.
- E2E koşulmadı (plan gereği, TL istemedi).

ÖNERİLER (karar etkilemez):
- Kılavuz bağlantılarının mobilde dokunma hedefi yaklaşık 24 px (yönetici bildirdi; uygulamanın genel bağlantı deseni). Ortak bağlantı stilinde dokunma hedefi ayrı bir işte ele alınabilir.
