PLAN SÜRÜMÜ: `a2f65fca7f3027623ce97195b4e131cacd6cf211` — `docs/planlar/GS.md` (sürüm 14)
KARAR: UYGUN
ÖZET: 1354159f yalnızca `docs/mimari-harita.md` dosyasında 2 satır ekliyor, 1 satır siliyor. Bunlar portal-api satırına eklenen CSV ucu ve "Son eklenenler"e eklenen GS Faz 2 satırı. Her iddia origin/main (9cc02395) koduyla doğrulandı ve anayasa ihlali yok. GS planı bu kayıt için uygun dayanak: plan, `docs/mimari-harita.md` güncellemesini kendi etkisi olarak listeliyor (satır 310), a2f65fca'dan beri değişmedi (`git diff a2f65fca origin/main -- docs/planlar/GS.md` boş) ve 1354159f'nin atası. Ancak 1354159f bu hâliyle geçemez (bulgu 1).

BULGULAR (önem sırasıyla):
1. [ANAYASA §10, ADR-093] 1354159f commit iletisi — alan belgesi kapı kararından önce commit edilmiş ve iletide `Denetim:` satırı yok.
   Kanıt: `python3 .github/scripts/tl_approval.py origin/main 1354159f` → "iletide `Denetim: …` satırı yok", EXIT=1. Commit `origin/claude/harita-gs2`'ye de gönderilmiş (HEAD = origin = 1354159f). Kaydın commit'in atasında bulunması gerektiğinden 1354159f'ye sonradan satır eklenemez.
   Düzeltme: önce bu kayıt `docs/denetim/` altına yazılıp commit edilir. Ardından aynı belge değişikliği kaydın üstüne yeniden commit edilir. Yeni commit'in iletisinde `TL onayı: 2026-11-28 — "güncelle"` ve `Denetim: docs/denetim/<bu kayıt>.md @ a2f65fca7f3027623ce97195b4e131cacd6cf211` satırları bulunur. Gönderilmiş dalın yeniden yazılması (zorla push) ya da 1354159f'yi geri alıp yeniden uygulama TL'nin kararıdır. Bu UYGUN kararı içerik içindir; 1354159f'yi bu hâliyle geçerli kılmaz.

Doğrulanan iddialar (origin/main = 9cc02395; yerel `main` geride, 4105ba02, GS Faz 2'yi içermiyor):
- Uç `GET /voice/calls/outcomes.csv`: `backend/apps/portal_api/api/voice/calls.py:247`, `access_map.py:301` (VOICE_CALLS_VIEW). `/api` öneki portal-api satırının "tüm `/api` uçları" ifadesiyle tutarlı.
- Asistan zorunlu (`assistant: str = Query(min_length=1)`) ve kurum saat dilimi kullanılıyor (`tenant_timezone`): `calls.py:248-256`.
- Denetim kaydı akıştan önce yazılıyor: `outcome_schemas` → `pg_call_insights.py:231` `_audit(...).append`, ardından `StreamingResponse`.
- Anahtar kümeli akış: `pg_call_outcomes.py:32-33` `(o.created_at, o.call_id) > (:at, :cid) ORDER BY … LIMIT :n`.
- `backend/modules/voice/ports/{__init__,core,calls}.py` var, `ports.py` yok. `StoredOutcome` / `ExportedOutcome` `modules/voice/contract/calls.py:27,40`'ta.
- `evals/voice_outcome/{README.md,cases.json,run_outcome.py}` ve `infra/Makefile:191` `eval-voice-outcome` hedefi var.
- `catalog/satisfaction-survey.yaml:10` `verified: false`; belgedeki "doğrulanmamış" ifadesi doğru.
- `voice_call_analysis` portalda: `apps/portal_api/api/platform/schemas.py:74`, `frontend/src/lib/tenant-limits/defaults.ts`, `outcome-card.tsx`.

ÖNERİLER (karar etkilemez):
- Portal-api satırının "Barındırdığı modüller" hücresinde voice yok. Ama `apps/portal_api/api/voice` ve `wiring/voice.py` var ve CSV ucu da voice'un. Bu eksik GS Faz 2'den önce de vardı; bir sonraki harita güncellemesinde "voice yönetim / görüşme uçları" eklenebilir.
- Etkileşimli harita (sürüm 29) depo dışında olduğu için denetlenmedi.