PLAN SÜRÜMÜ: `1e57ac550a975a871dcce4db4075d7ffc0ccbfec` — ADR-098 ek 1 düzeltmesi: `docs/ANAYASA.md` §11, `.claude/skills/team-workflow/SKILL.md`, `.claude/agents/auditor.md`, `docs/adr/README.md` (anayasa değişikliği incelemesi, 2. tur; önceki kayıt `docs/denetim/2026-11-24-k9-anayasa-incelemesi.md` @ `7ad31272`)
KARAR: UYGUN
ÖZET: 1. turdaki dört şartın dördü de karşılandı. İstisna artık anayasada atıfla duruyor. Liste kapalı; skill ve ADR'de aynı. Taban dosyası cırcırı listede. Denetmen talimatında istisna koşulu ve ölçülebilir bir `Bağlı dosya:` satırı var. Kapı atlatma yolu ya da belgeler arası çelişki kalmadı.
BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt: docs/denetim/2026-11-24-k9-anayasa-incelemesi.md):
1. §11 madde 1 ile çelişki → karşılandı. docs/ANAYASA.md:756-757'de şu cümle var: "İstisna yalnızca kaynağa bağlı dosyaların kapalı listesidir (ADR-098 ek 1, `team-workflow` › Kaynağa bağlı dosyalar)". team-workflow SKILL.md:15-16'da da şu var: "İstisna yalnızca aşağıdaki 'Kaynağa bağlı dosyalar' kapalı listesi."
2. "Tek istisna" yanlış, taban cırcırı dışarıda → karşılandı. "Tek istisna" ifadesi kaldırılmış. SKILL.md:125'teki liste `backend/tests/baselines/*`, `frontend/src/baselines/*` ve ruff `noqa` tabanını kapsıyor; izin yalnızca "kodu düzeltilen ihlalin satırını silme ya da §15 madde 32'ye göre taşıma" için. Taban satırı ekleme izni yok, bu yüzden §15'teki "taban yalnızca küçülür" kuralı korunuyor.
3. Açık uçlu ve tutarsız liste → karşılandı. Skill (SKILL.md:125) ve ADR (docs/adr/README.md:4506) aynı kalemleri sayıyor: dört OpenAPI / tip dosyası (`ops-openapi.json` ve `ops-api-types.gen.ts` dahil), docs/03'ün üretilen bölümleri, yeni kısıt anahtarı satırı ve taban satırları. Liste "yalnızca" ile açılıyor. "Listeye ekleme ADR ekidir; listede olmayan yol için 'yalnızca kendi yolların' kuralı geçerlidir" cümlesi yazılı.
4. auditor.md madde 10 → karşılandı. auditor.md:106-107'de şu var: "istisna yalnızca `team-workflow` › Kaynağa bağlı dosyalar kapalı listesi ve commit iletisinde `Bağlı dosya:` satırı varsa".

İnceleme maddeleri (§10 Kapsam):
- Kapı daralıyor mu, muafiyet açılıyor mu: Hayır. İstisna kapalı bir listeye ve iz bırakan bir commit satırına bağlı. Listeyi genişletmek ADR eki ve TL onayı gerektiriyor.
- Çelişki var mı: ANAYASA §11, team-workflow (giriş satırı, matris satırı 33, Paralel çalışma bölümü), auditor.md, devops.md:116-117, platform-engineer.md:182-183 ve ADR eki birbirini tutuyor.
- ADR biçimi: Karar, gerekçe ve üç reddedilen seçenek yazılı ("her planda ayrı TL kararı", "açık uçlu sınıf", "kuralla belirlenen sahip"), her biri gerekçesiyle. Geri dönüş koşulu kalem bazında yazılı. TL sözü commit iletisinde.
- Yeni yetenek iddiası yok; birincil kaynak doğrulaması gerekmedi.
- §17'ye taşınacak açık konu yok.

ÖNERİLER (karar etkilemez):
- team-workflow SKILL.md:123-124'teki "Üretilen dosyalar … commit'ten hemen önce güncel HEAD'den yeniden üretilir" satırı hâlâ yalnızca `openapi.json` ve `api-types.gen.ts`'i sayıyor. Kapalı listeyle aynı olsun diye ops dosyaları da eklenebilir.
- Listede "ruff `noqa` tabanı" ifadesi `backend/tests/baselines/ruff_noqa.json`'u kastediyor; o dosya zaten `backend/tests/baselines/*` kapsamında. Kaynak dosyalardaki `noqa` yorumlarının başka sahibin yolunda serbestçe silinebileceği gibi yanlış bir okuma doğmasın diye yolun açıkça yazılması daha kesin olur.

Koşulan testler: cd backend && uv run pytest -q tests/test_agent_docs.py → çıkış 0, "19 passed".
Doğrulanamayan risk: yok.
