PLAN SÜRÜMÜ: docs/planlar/AS.md sürüm 5 @ 3a69dc0992b7e4f2fd8cf6c3ea46ea3e3b007465 ("Anayasa etkisi", 11 madde); incelenen commit ee060f389d56e6882ad2ea3da37a1d7df6d7a5d9 (AS adım 0: docs/ANAYASA.md, docs/adr/README.md ADR-098, CLAUDE.md)
KARAR: UYGUN
ÖZET: Planın 11 maddesinin hepsi metne girmiş. Ölçülü ifade farkları anlamı değiştirmiyor, hiçbir kapı daralmamış. Anayasa içinde çelişki yok. ADR-098 §10 biçiminde; sahiplik özeti plan matrisiyle çelişmiyor ve tam matrisi team-workflow'a bırakıyor. Kalan eski rol adları yalnızca planın sonraki adımlarında (4–6) değişecek dosyalarda ve kapanmış tarihçe belgesinde.
BULGULAR (önem sırasıyla):
Karar etkileyen ihlal yok. Doğrulananlar:
1. Commit iletisinde `TL onayı: 2026-11-23 — "13 artı dış api rolü agentları oluştur, kod örnekleri ve standartlarla birlikte"` ve `Denetim:` satırı var. `git diff 3a69dc09 ee060f38 -- docs/planlar/AS.md` boş, yani plan değişmemiş.
2. Madde → metin:
   - m1: §11 tablosu 14 ajan. voice → `voice-engineer`, marketplace → `platform-engineer`, dış API → `public-api-engineer`.
   - m2: Yetki sütununda "Dış sözleşme onayı". Vetolar (security, ai-quality) ve denetmenin UYGUN DEĞİL yetkisi korunmuş.
   - m3: bağımsızlık maddesi docs/ANAYASA.md §11'in "Kendi işini denetlememe" maddesine üç adla girmiş.
   - m4: sözleşme testi ve E2E sahipliği `test-engineer`'a geçmiş. `rag-engineer` satırındaki "`hisar_core/documents` dahil, taşınana kadar" silinmiş.
   - m5: son madde. Plandaki araç kısıtı paragrafı da eklenmiş, bu planla tutarlı.
   - m6: §10 adım 2 "(planner)". Yönetici kuralı ve test-engineer'ın isteğe bağlılığı "Kurallar"a yazılmış. Adım 7 değişmemiş.
   - m7: §10 › Kayıt metni "yönetici (ana oturum) … değiştirmeden yazar ve commit'ler".
   - m8: §10 Kapsam değişmemiş; `.claude/` (`agents/`, `skills/`) anayasa düzeyinde kalıyor.
   - m9: §17 satır 12'nin sahibi `public-api-engineer`, kapatılması DZ6. Geri dönüş sütunu korunmuş.
   - m10: ADR-098 eklenmiş.
   - m11: CLAUDE.md'de dizin satırı, `portal-screen` → `frontend-engineer`, `setup` → `devops`.
3. Yetenek iddiası birincil kaynaktan doğrulandı (code.claude.com/docs/en/sub-agents). `skills` alanı için belge: "The full skill content is injected, not only the description", ajan açılırken, ilk 32 ada kadar. Belgeye göre listedeki skill yoksa sessizce atlanıyor, yalnızca hata ayıklama loguna uyarı düşüyor; bu, planlanan önyükleme testini (adım 7) gerekli kılıyor. `tools` alanı araç adı düzeyinde.
4. ADR-098'de Durum (TL sözleri), Bağlam, Karar (7 kalem), Reddedilenler (her biri gerekçeli), Sonuçlar ve Geri dönüş koşulu var. Ayrı bir "Gerekçe" başlığı yok, gerekçe Bağlam'da ve reddedilenlerin parantezlerinde. Bu ADR-093 / ADR-095 emsaliyle aynı biçim, §10 "ADR gerekenler" karşılanıyor.
5. §11 ↔ plan matrisi: çelişen sahiplik yok. Özet satırlarda olmayan ama matriste olan yollar: `catalog/marketplace`, `apps/litellm_admin`, `apps/agent_service`, `infra/mcp-demo`, `update.sh`, ayrıca public-api-engineer'ın "dış API sözleşme testleri, docs/03 dış bölümleri, örnek istemciler" payı. §11 bunları açıkça team-workflow'a bırakıyor ("Sahiplik matrisinin tamamı … iç içe yolda en özgül yol kazanır"). devops satırındaki çıplak `infra/` da en özgül yol kuralıyla çözülüyor (voice-agent, watermark, mcp-egress kodu kendi sahiplerinde). Plan madde 7'deki eskime testi adları §11'le eşleştiriyor.
6. Diğer bölümlerle tutarlılık:
   - §2 süreçlerinin hepsi bir sahibe düşüyor; voice-worker `apps/voice_service` altında, runs-worker ve webhook-worker `apps/agent_service` altında.
   - §9, §12 ve §13'te rol adı geçmiyor ya da yeni adla uyumlu (§12 → `.claude/agents/auditor.md`).
   - `git grep` ile docs/ANAYASA.md ve CLAUDE.md'de eski rol adı (`backend`, `ai-engineer`, `frontend`) yok.
ÖNERİLER (karar etkilemez):
1. Geçiş dönemi kırık atıfları. CLAUDE.md:62 `.claude/agents/frontend-engineer.md`'yi, CLAUDE.md:15 ve ANAYASA §11 de `.claude/skills/team-workflow`'u gösteriyor; ikisi de henüz yok (`ls .claude/agents .claude/skills`: 9 eski ajan, 6 eski skill). CLAUDE.md:60 altyapı akışı için `devops` ajanını gösteriyor, ama setup içeriği adım 6'ya kadar `.claude/skills/setup`'ta. Plan CLAUDE.md'nin adım 0'da değişmesini öngörüyor, bu yüzden ihlal değil. Yine de AS teslim kapısına kadar ana oturum bu atıflarla yanlış yere gidebilir. Teslim kapısında bu üç atfın çözüldüğü özellikle denetlenmeli; kırık atıf testi yalnızca `.claude/skills/<ad>` biçimini kapsıyor, `.claude/agents/<ad>.md` atfını kapsamıyor.
2. Terim tutarlılığı (docs/ANAYASA.md:652). Adım 6 hâlâ "Öz-kontrol (uygulayan)", adım 5 artık "(sahip ajan)". Bir sonraki anayasa düzeltmesinde aynı terime çekilebilir.
3. Plandaki iki ince nokta metne girmemiş. m3'teki "testi başka rol de koşar" ve m2'deki "alan" sözcüğü yok. İkincisi "dış şema" ile kapsanıyor; birincisi "veto kararı bağımsız incelemedir" ile anlamca korunuyor.
4. Sözleşme testi ayrımı. §11'deki "Sözleşme testleri değişikliği yapan rolün işidir" ile plandaki "dış API sözleşme testleri public-api-engineer" ayrımı team-workflow'da açık yazılmalı. Örnek durum: agent-engineer `chat.py`'de dış alanı değiştirdiğinde testi kim yazar.
5. CLAUDE.md:15'teki "Ekip (ADR-098)" özet maddesi plan m11'in listesinde yoktu. İçerik §10 kuralının ve ADR-098 Sonuçlar'ının özeti, sapma değil; kapsam kaydı için not.
6. Kalan eski adlar.
   - `.claude/README.md:11-17` (`backend`, `ai-engineer`, `frontend`; E2E bakımı `ai-quality`'de) ve `.claude/agents/{ai-engineer,ai-quality,backend,devops}.md`'deki atıflar plan adım 4–6'da değişecek.
   - `docs/20-donusum-plani.md:398` ("kodu `backend` yazar") ADR-093 ile kapanmış dönüşüm planı, tarihçe sayılabilir. Kırık atıf testinin tarama dışı listesine girmediği için, eski rol adı taraması eklenirse dikkate alınmalı.

Dosyalar: docs/ANAYASA.md (§10 satır 636–733, §11 satır 735–770, §17 satır 12), docs/adr/README.md (ADR-098), CLAUDE.md, .claude/README.md
