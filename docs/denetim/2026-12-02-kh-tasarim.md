PLAN SÜRÜMÜ: `bbc7254a4a24fce6fee77c8092dba9d525640150` — `docs/planlar/KH.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Plan doğru modülde, yalnızca ön yüzde ve yığının içinde. Hazır çözüm notu doğru: mevcut AgentFlow deseni, lucide, kit-parts ve `formatSeconds` kullanılıyor; yeni paket yok. Taşıma davranışsız ve mimari sınırlara uyuyor. Etki haritasındaki "kalkan çeviri anahtarları" listesinde bir tüketici yanlış sınıflanmış: "Finans" anahtarı silinirse başka bir özellik İngilizce karşılığını kaybeder.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 › Etki haritası, ADR-101] docs/planlar/KH.md:61 — "Finans" anahtarı "Silinecek" listesinde. Oysa anahtar karşılama dışında da kullanılıyor.
   Kanıt: `git grep -nF '"Finans"' -- frontend/src frontend/e2e` şu satırları buluyor:
   - `frontend/src/features/ops/components/central-lexicon-panel.tsx:30` `finance: k("Finans")`
   - anahtarın tek İngilizce karşılığı: `frontend/src/locales/en/landing.json:80`
   Silinirse `i18n-keys.test.ts` › "koddaki her anahtarın İngilizcesi var" kırılır ve ops panelinde İngilizce metin kaybolur. Planın kendi arama komutu bu tüketiciyi buluyor; yani ölçüm yanlış okunmuş.
   Düzeltme: "Finans" satırı "Kalır" listesine taşınsın, gerekçesi `central-lexicon-panel.tsx:30` olarak yazılsın. Aynı satırda "Hukuk" anahtarının kalma gerekçesine de `central-lexicon-panel.tsx:31` eklensin. Plan sürüm 2 olarak commit'lensin, TL onayı alınsın ve denetmen yeniden çağrılsın.

Koddan yeniden ölçtüklerim (doğru çıktı):
- `LEVELS` tüketicileri yalnızca `task-detail.tsx:23,71` ve `tasks-panel.tsx:17,64`. `task-form.tsx:25` yerel ve ilgisiz.
- `lib/task-levels.ts` yalnızca `@/lib/i18n` alır, yani "lib özelliklere bağımlı olmaz" kuralına uyar. S16 kuralı da tutar: `TASK_LEVELS` başka dosyalarda kullanılıyor. Landing → `features/tasks` yasağı bu taşımayla çözülüyor.
- `models-agents-sections` başvurusu yalnızca `landing-page.tsx:13`.
- `AGENT_POINTS` ve `TEMPLATES` yalnızca tanım dosyasında. `lp-glow-violet-center` ve `lp-hub-glow` yalnızca eski `AgentFlow`'da.
- `SoonBadge` ve `Availability` başka yerlerde de kullanılıyor; şablonlarda "Yakında" kalkınca ölü kod oluşmuyor.
- S12 kuralı tutuyor: yeni dosya adlarıyla ana bileşen adları eşleşiyor (`model-hub-section` → `ModelHubSection`, `agents-section` → `AgentsSection`, `agent-flow` → `AgentFlow`).
- Diğer kalkan anahtarlar başka yerde kullanılmıyor: "İK", "zamanlanmış ya da olay", "yetki, kural, her adım kayıtta", "yazma işlemleri", `AGENT_POINTS` metinleri, eski başlık ve lead, "Masraf ve fatura kontrolü". "her gün", "Onay" ve "Otonom görevler" başka çeviri dosyalarında; plan da bunlara dokunmuyor.
- E2E: `landing.spec.ts` yalnızca hero `figure` sorgusunu yapıyor. Plan yeni `<figure>` eklemiyor, bu yüzden e2e etkilenmez.
- Bugün bölümündeki iddialar doğru:
  - lucide-react 1.50.0'da listelenen 18 ikonun hepsi var.
  - `formatSeconds` (`format.ts:60`) ve `"{{n}} sn"` (`common.json:63`) yerinde.
  - `.lp-flow` ve `.lp-pulse` `sections.css`'te tanımlı.
  - Azaltılmış hareket kuralı `index.css:310–316`'da.
  - `frame-layer.css` emsali `services-sections.tsx:10`'da.
  - Eski şema anlatımı `docs/10:155`'te.
- Yığın (§8), ADR, kural kapsamı, şema ya da kalıcı ad değişikliği yok. E2E planlanmamış.

Şartların durumu: önceki kayıt yok.

ÖNERİLER (karar etkilemez):
- docs/planlar/KH.md:102: kart zemini olarak yazılan `#0e1a3c` paletteki bir değişkene bağlansın; tanımlı değişken yoksa sihirli değer yerine CSS değişkeni olarak tanımlansın (§4.2). S2 kuralı CSS'teki renk değişmezine izin veriyor, bu yüzden bu bir ihlal değil.
- docs/planlar/KH.md:3: "TL onayı bekliyor" ifadesi artık eski; sürüm 2 commit'inde güncellensin.
- `agent-flow.tsx` iki yerleşim taşıyacağı için 400 satır sınırına yaklaşabilir; adım 2'de satır sayısı izlensin.

Koşulan testler: koşulmadı (tasarım kapısı; yalnızca `git grep`, `git show` ve kaynak okuması).
Doğrulanamayan risk: 1280 px ve üstündeki mutlak yerleşimde çizgi uçlarının kutuların altında kalması yalnızca görsel doğrulamayla ölçülebilir. Plan adım 2'de bunu ekran görüntüsüyle ölçmeyi planlıyor.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/KH.md
- /Users/salihyakici/Documents/hisar/frontend/src/features/ops/components/central-lexicon-panel.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/locales/en/landing.json
