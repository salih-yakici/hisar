PLAN SÜRÜMÜ: `bfa759304b279349c09131c91ad76900e4c31685` — `docs/planlar/GS.md` (sürüm 8)
KARAR: UYGUN
ÖZET: Önceki teslim kapısının (`docs/denetim/2026-11-27-gs-teslim-faz1.md`, ŞARTLI UYGUN @ bbca434f) iki şartı a0b1356b'de karşılandı. Bu commit yalnızca belgeye dokunuyor: mimari harita, ADR-100 md. 7 ve önceki kapı kaydı. Plan değişmemiş, kayıt betiği 0 döndü. Kodda değişiklik olmadığı için bbca434f'teki tam koşu geçerli.

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-27-gs-teslim-faz1.md`):

1. Şart 1 (mimari harita) → karşılandı. `docs/mimari-harita.md`'de şunlar güncellendi:
   - webhook-worker satırı (:106): çalıştırma olayları ve modül olayları. Zincir `voice.call_outcome_recorded` → `harness.on_call_outcome` → içeriksiz `voice.call.outcome_recorded`; kayıt tekil, teslim en az bir kez. Tüketici sütununa voice-worker (olay) eklendi.
   - voice-service satırı: `/v1/audio/calls/{id}/outcome` ve `/v1/audio/calls/outcomes`, yalnızca kurum API anahtarıyla.
   - voice-worker satırı: görüşme sonucunun çıkarılması ve tek transaction'da olay yazımı.
   - harness tablo listesine `webhook_deliveries` eklendi.
   - voice tablo listesine `voice_calls`, `voice_call_turns` ve `voice_call_outcomes` eklendi.
   - Modül olay grafiğine `voice -. "voice.call_outcome_recorded" .-> harness` kenarı eklendi.
   - Bildirimlerdeki webhook maddesi (:276) ile bağlantı listesi güncellendi: traefik iki yol; voice-worker → postgres ve voice-worker → dbos olayı.
   - Tarihçe tablosuna "GS Faz 1 (2026-11-27)" satırı eklendi.

   Kanıtlar:
   - Adlar kodla ve anayasayla tutarlı: ANAYASA §2:91 voice satırı; `webhook_deliveries` için `harness/adapters/pg_webhooks.py:40`; olay adı için `portal_api/api/harness/schemas.py:15` ve göç 0113.
   - Artifact'in aynı adreste sürüm 28 olarak güncellendiği ve TL'nin bunu kararlaştırdığı yöneticinin bildirimidir. Artifact'i kendim açıp doğrulamadım.

2. Şart 2 (ADR-100 md. 7) → karşılandı. `docs/adr/README.md:5025-5029` aralığına üç parça eklendi:
   - Gerekçe: iç anahtar kişiye ya da işe bağlıdır; kurumun toplu okuması kurumun bilinçli verdiği anahtarla yapılmalı (en az yetki, §7).
   - Reddedilen seçenek: "izinli portal / sohbet anahtarıyla okuma (`voice.calls.view`)", gerekçesiyle.
   - Geri dönüş koşulu: "K4 (a) anahtar kapsamı mekanizması gelince".

   Commit'te TL onayı satırı var: `TL onayı: 2026-11-27 — "Commit et, kapıyı yenile (Önerilen)"`.

Kapsam: `git diff --stat bbca434f..a0b1356b` → 3 dosya, 180 ekleme, 8 silme:
- `docs/adr/README.md`: +5
- `docs/denetim/2026-11-27-gs-teslim-faz1.md`: +164, yeni kayıt
- `docs/mimari-harita.md`: +11 / -8

Kod, test, taban, kural dosyası, `.claude/` ve `CLAUDE.md` değişmemiş. Anayasa değişikliği incelemesi açısından (ADR eki):
- Eklenen metin bir kapıyı daraltmıyor, muafiyet eklemiyor.
- Kodla çelişmiyor: `public.py` `org_api_key` sırası önceki kayıtta doğrulanmıştı.
- §17'ye taşınacak yeni bir açık konu yok.

ÖNERİLER (karar etkilemez):
- ADR-100'ün genel "Reddedilenler:" satırı (:5033) değişmedi; md. 7'nin reddedileni madde içinde yazılı. Bu kabul edilebilir. İleride ADR okurunun tek yerden bulması için genel satırda md. 7'ye bir atıf düşünülebilir.
- Önceki kaydın öneri bölümü (anayasa boşluğu: "kod ana oturumda" istisnasının yinelenmesi, kayıt başlığı biçimi, 2b zincir kaydı, Faz 2'de `ports.py` bölünmesi, `/v1/runs` `_api_only` plan adayı, `add_delivery` `RuntimeError` dalı) açık duruyor. TL listesine taşınmaları gerekiyor.

Koşulan testler:
- `python3 .github/scripts/tl_approval.py main HEAD` → çıkış 0, "29 commit denetlendi, 0 sorunlu".
- `git diff bfa75930 -- docs/planlar/GS.md` → boş (plan değişmemiş).
- `git diff bbca434f..a0b1356b --stat` → yalnızca yukarıdaki üç belge.
- Tam koşu yeniden yapılmadı. Gerekçe: a0b1356b yalnızca Markdown belgesine dokunuyor. bbca434f'teki kendi koşumum (backend pytest 3973 passed, ruff, alembic tek baş, frontend tsc, lint, prettier, vitest 661 passed, bağımlılık taramaları) geçerli.
- E2E kural gereği koşulmadı.

Doğrulanamayan risk:
- Artifact içeriğinin (https://claude.ai/artifact/UyS11irbJnetu3fgHGoRBN, sürüm 28) `docs/mimari-harita.md` ile aynı olduğunu doğrulamadım; bu yöneticinin bildirimi.
- Önceki kaydın doğrulanamayan riskleri aynen geçerli.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/mimari-harita.md
- /Users/salihyakici/Documents/hisar/docs/adr/README.md (ADR-100 md. 7, satır 5020–5029)
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-teslim-faz1.md
- /Users/salihyakici/Documents/hisar/docs/planlar/GS.md
