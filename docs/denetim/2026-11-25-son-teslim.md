# SON teslim kapısı — denetmen kararı (2026-11-25)

PLAN SÜRÜMÜ: `5b70276a54bd941000066924c42b1e74b87d8a26` — `docs/planlar/SON.md` (sürüm 4); anayasa taslağı
`docs/planlar/SON-anayasa.md` sürüm 3; aralık `origin/main..db07676d` (54 commit).
KARAR: **ŞARTLI UYGUN**

Özet (denetmen): kod plan kapsamında, kabul ölçütleri tutuyor, kapılar yeşil. Push'u durduran beş şart; hiçbiri kod ya da
plan değişikliği istemiyor.

## Ölçümler (denetmen, db07676d)
- Plan değişmedi; tasarım kaydı UYGUN; `tl_approval.py origin/main HEAD` 54 commit, 0 sorunlu.
- Yönetici tam koşusu: pytest 3818 passed / 11 skipped; ruff (iki kapsam), tsc, lint, prettier, vitest (159 / 653) 0.
- Denetmenin ayrıca koştuğu: `gen:types` + `git diff --exit-code` 0; `enum-maps.test.ts` 5 passed (S18 0); voice-agent
  ruff 0 / pytest 32; watermark ruff 0; `pip-audit.sh` 0; `npm audit --omit=dev --audit-level=high` 0.
- Ara commit'ler 8688a43b, 5aa27ac7: tsc 0, eslint 0, vitest 159/159 (arşivde docs/03 yokluğundan errors.test.ts dışında).
- Kabul ölçütleri: P4, Q1, T4, G3, O4, O5, F4e (`test -e` 1), P6 (DTZ 0), alembic tek baş 0112, T2 (404 passed), T3
  collect-only, G1 (`webhook-worker` = harness, platform), P3 (3 dosya), `date.today()` 0, DZ6 `frontend/src` Türkçe
  değer 0 — hepsi tutuyor. İzsiz `noqa` 0; taban eklemesi yok; 400 satırı aşan yeni dosya yok; zincir sırası plana uygun.

## Bulgular ve şartlar
1. **fd919593 (+ ek c5e6521e) ek 5 madde 1 dışında**; olgu yanlış (gerçekte 10 dosyada 18 çağrı yeri; F4b ve F4c alanı).
   (c) listesine değmiyor. Şart 1: TL kararı doğru olguyla kayda.
2. **A2 § 11 harfiyen değil**: `docs/ANAYASA.md:934–935`'teki "(ADR-094 ek 10; dış sınırda tavanlı izin listesi)"
   parantezi onaysız düştü. Öteki A2 kalemleri harfiyen; sayılar kodla aynı. Şart 2: TL onaylı tek anayasa commit'i.
3. **Görsel doğrulama kaydı yok** (§13 › Ekran). Şart 3: kayıt + alınamayan ekranlar için TL vazgeçme kaydı ya da çekim.
4. **Kayıtta izi olmayan TL kararı ve zincir noktası**: (a) "Tam koşu yalnızca sonda (Önerilen)" kayıtta yok; (b) T3 → G3
   zincir incelemesinin zamanı belirsiz; (c) V3 ORTA bulgusu ayrı commit yerine V4'te kapandı (etkisiz sapma).
   Şart 4: (a) TL kaydı; (b), (c) teslim notunda sapma.
5. **Teslim notunda eksik kalemler**: voice-agent imajı yeniden kurulur; dış istemcilere docs/03 duyurusu; docs/03 Tarih
   hücresi; §15 madde 35 eşanlamlısının sonraki planda kalkması; K6 eski hata kodu adları (koşul bu dağıtımla sağlanır);
   ai-quality V3 şartlı onayının iki koşulu; `make migrate` çıktısı artık JSON; test_approvals ve reviewer DÜŞÜK İleride
   kalemleri. Şart 5: eksiksiz teslim notu.

## İstenen kararlar
| Karar | Sonuç |
|---|---|
| fd919593 (+ ek) | madde 1 dışında (şart 1) |
| f8e07d21 (V4 docs/03 portal satırları) | uygun (§13'ün zorunlu uygulaması) |
| F2 `voice-library-panel.tsx` | uygun (plan Bugün § 1 tüketici listesinde) |
| F4e `lib/groups.ts`, `errors-connections.ts` yorumu | uygun |
| fc05def1 (liste 4→3, tavan 8→3) | uygun (ek 10 madde 3 ve A2 § 15 metni) |
| ac990fc3, 040d5725 | uygun |
| A2'yi yöneticinin uygulaması | kabul edilebilir; harfiyenlik şart 2 |
| "Tam koşu yalnızca sonda" | §9 içerikte ihlal yok; eksik yalnızca kayıt (şart 4a) |

Anayasa boşluğu (TL karar verir): uygulama sırasında plan dosya listesini büyüten ya da kapıyı değiştiren TL kararlarının
plan sürümü mü kayıt mı istediği yazılı değil (T2, tam koşu sıklığı).
Öneriler: §15.32'de küçük harf / art arda parantez yazımı sonraki anayasa turunda; `Anayasa metni:` kalıbı aynen; T2
türü üç `TL istisnası:` için ADR eki önerisi; yöneticinin kapı listesi planın § Doğrulama listesiyle aynı (VG, watermark,
pip-audit, npm audit, gen:types diff).

## Şartların kapanışı (yönetici, 2026-11-25)
1. `2026-11-25-tl-karar-son-f4b-session-state.md` — TL: "Olduğu gibi onayla (Önerilen)".
2. Anayasa düzeltme commit'i (parantez geri) — TL: "Evet, geri koy (Önerilen)".
3. `2026-11-25-son-gorsel-dogrulama.md` + `2026-11-25-tl-karar-son-gorsel.md` — TL: "Sunucu provasına bırak (Önerilen)".
4. (a) `2026-11-25-tl-karar-son-tam-kosu.md`. (b) T3 → G3: T3 (ca2734bb) için ayrı zincir incelemesi yapılmadı; G3
   (d38a4cc8) T3'ten sonra commit'lendi ve ikisi hat sonu arka uç turunda birlikte incelendi (GEÇER) — sapma, TL'ye
   raporlandı. (c) V3 ORTA bulgusu V4'te kapandı — sapma, TL'ye raporlandı.
5. Teslim notu TL'ye (oturum mesajı) ve `bk-followups` belleğinde; kalemler aşağıda.

### Teslim notu — sunucu ve açık kalanlar
- Bakım penceresi (O3 işareti `infra/host/maintenance-required`), uygulama dururken `make migrate` (0110–0112 tek
  seferde; 0111/0112 ACCESS EXCLUSIVE kilit süresi büyük veride ölçülmedi). Çıktı artık JSON (ayrıştıran yok).
- `make db-module-roles` (G1 webhook-worker → harness, platform; BK REVOKE'ları), ardından 15 dk Grafana
  `permission denied` = 0.
- voice-agent imajı yeniden kurulur (V2 `agent/services.py`, V3 `agent/session.py`).
- Dış istemcilere docs/03 › Dış sözleşme değişiklikleri duyurusu; dağıtımdan sonra Tarih hücresi ("SON sürümü") gerçek
  tarihle.
- ai-quality V3 şartlı onayı: (1) strong modelle görüşme ve toplu iş analizi, ~10'ar örnek (invalid_model_output,
  not_applicable vs eski gecersiz, puan / duygu dağılımı, kanıt / tur, Türkçe metin); (2) voice çağrı analizi
  değerlendirme seti (İleride).
- Sunucu provasında: F2 tını seçimi + kaydetme, F4e değerlendirme paneli, F4d operatör kurum sayfası.
- Sonraki planlar: §15 madde 35 `voice="varsayilan"` eşanlamlısının kaldırılması; K6 eski iki hata kodu adı (sunucu
  DZ4+ ile sağlanır).
- İleride: test_approvals sıra bağımlılığı; MCP "Hazır sistemler" 390 px taşma; `_seed_tenant` → `seed_tenant`; kontrol
  sonucu geri düşüşü için içeriksiz sayaç; reviewer DÜŞÜK: draftOver iç içe nesne, tını kümesi elle
  (voice-design-panel, tts-panel), EVAL_TARGETS eksiksizlik, ayrıştırıcı kopyaları, T3 conftest ölü `# type: ignore`,
  0112 f-string tablo adı (gerekçeli bırakıldı); G2 PDF tarihi UTC; anayasa boşluğu ve öneriler (yukarıda).
