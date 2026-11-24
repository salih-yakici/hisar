PLAN SÜRÜMÜ: `79f83b1c779a0891fa8d26d66b71e91b9d904081` — `docs/adr/README.md` (ADR-098 ek 2), `.claude/agents/planner.md`, `.claude/skills/team-workflow/SKILL.md` (anayasa değişikliği incelemesi; taban `017180cb`)
KARAR: ŞARTLI UYGUN
ÖZET: Ek 2, TL'nin (c) seçeneğini doğru yere yazıyor ve §11 ile ek 1'le çelişmiyor. Ancak kuralın tanımı ("OpenAPI'de zorunlu olmaz") RM kırığını önleyemezdi. RM'deki alan OpenAPI'de zaten zorunlu değildi; kırığı openapi-typescript'in varsayılan değerli alanı zorunlu üretmesi yaptı. Bu yüzden boşluk kapanmıyor. Bunun dışında kural yalnızca "yeni alan" durumunu kapsıyor; üretilen tipin tüketiciyi kırdığı öteki durumlar açık kalıyor.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 "testler yeşil"; §10 Yapay zekâ asistanlarına özel "Yetenek iddiasını birincil kaynakla yaz", §6] `.claude/agents/planner.md` (eklenen madde "OpenAPI'de zorunlu olmaz"), `.claude/skills/team-workflow/SKILL.md` (eklenen madde), `docs/adr/README.md` (ek 2 Karar) — "isteğe bağlı" yanlış katmanda tanımlanmış, kural olayı önleyemezdi.
   Kanıt:
   - `git show 9181fbb7:frontend/src/lib/openapi.json` › `DefinitionIO.retrieval_mode`: `required` listesinde yok, `{'$ref': RetrievalMode, 'default': 'routed'}`. Alan OpenAPI'de zaten isteğe bağlıydı.
   - Aynı commit'te `api-types.gen.ts:6391`: `retrieval_mode: components["schemas"]["RetrievalMode"];` (`?` yok). Teslim kaydındaki TS2741 hatası buradan doğdu.
   - Üretici `frontend/package.json` `gen:api` içinde `openapi-typescript@7.13.0`. Birincil kaynak (openapi-ts.dev/cli): `--default-non-nullable` varsayılanı `true`, açıklaması "Treat schema objects with default values as non-nullable (with the exception of parameters)". Varsayılan değeri olan alan üretilen TS tipinde zorunlu çıkar.
   - Sonuç: ek 2'nin "Böylece her commit'te bütün kapılar yeşil kalır" iddiası, RM'nin kendi durumunda yanlış.
   Düzeltme (ek 2 metninde ve iki rol dosyasında):
   - "İsteğe bağlı"yı üretilen tip düzeyinde tanımlayın: alan ilk adımda varsayılan değersiz `T | None = None` olarak çıkar, üretilen TS tipinde `?:` görünür. Gerekçeye openapi-typescript 7 `defaultNonNullable=true` kanıtını yazın.
   - Ölçüt "OpenAPI'de zorunlu değil" değil, "yeniden üretilen `*.gen.ts`'te alan `?:`" ya da daha doğrudan "kaynak adımın commit'inde `npx tsc -b --noEmit` yeşil" olsun.
   - Üreticinin `--default-non-nullable` ayarını değiştirmek ayrı bir devops/frontend kararıdır; bu ekle yapılmaz.
2. [ANAYASA §10 Yapay zekâ asistanlarına özel "Bulduğun boşluğu varsayımla doldurma"; §7.9] ek 2 Karar ve `planner.md` — kapsam boşluğun yalnızca bir alt durumunu kapsıyor.
   Boşluğun tanımı (`docs/denetim/2026-11-24-rm-teslim.md:111`) şu: "Üretilen tip, başka bir sahibin kodunu derleme dışı bırakırsa". Ek yalnızca "eklenen alan"ı düzenliyor. Açık kalan durumlar:
   - (a) **Mevcut alana yeni enum değeri.** Örnek: `frontend/src/components/shared/wait-phrases/wait-phrase-row.tsx:14` `WaitKind = components["schemas"]["WaitKind"]` ve `:18` `Record<WaitKind, …>`. Yeni değer eklenince tüketici derlenmez.
   - (b) **Alan kaldırma, yeniden adlandırma ya da tip daraltma.** Burada doğru sıra tersidir: önce tüketici, sonra sözleşme. Oysa `planner.md` "sözleşme ve göç önce, tüketici sonra" diyor.
   Düzeltme: kuralı genel ilkeyle yazın: "kaynak adımı, başka sahipli tüketicinin derlemesini kırmayacak biçimde sıralanır". Ardından durumları sayın:
   - yeni alan → `T | None = None`;
   - yeni enum değeri → önce tüketici uyumu (ya da tüketicinin kendi adımı aynı aşamada önce gelir);
   - kaldırma / daraltma → önce tüketici, sonra sözleşme (§7.9 ekle → dağıt → kaldır).
   Kapsam dışı bırakılan bir durum varsa ADR'de açıkça yazılsın.
3. [ANAYASA §11 Yetki (public-api-engineer); `review-format` › Dış API sözleşmesi "tipini daraltmak duyuru ister"] ek 2 "gerekirse ayrı adımda daraltılır" — daraltma adımı dış şemada ise (istek alanını zorunlu yapmak) geriye uyumsuzdur. Ek bunu söylemiyor. Düzeltme: "dış şemada daraltma public-api-engineer onayı ve docs/03 › Hata kodu değişiklikleri / duyuru ister" atfını ekleyin.

Sorulan noktalar:
- Boşluğu kapatıyor mu: hayır (bulgu 1 ve 2).
- ADR biçimi: karar, gerekçe (bağlam cümlesi), reddedilenler (a) ve (b), geri dönüş koşulu var; §10 › ADR gerekenler biçimi tam. Gerekçede yetenek kanıtı eksik (bulgu 1).
- §7.9 tutarlılığı: yön tutarlı (ekle → dağıt → kaldır'ın API şemasındaki karşılığı). Kaldırma durumu ise `planner.md` sıralamasıyla ters düşüyor (bulgu 2b).
- Ek 1 tutarlılığı: tutarlı. Kapalı liste genişletilmiyor; reddedilen (a) ek 1'in "genişlemeye açık sınıf" reddiyle aynı gerekçede. Ek 1'in `Bağlı dosya:` kuralı değişmiyor.
- §11 tutarlılığı: tutarlı. Ek 2 sahiplik istisnası eklemiyor; §11 madde 1 (istisna yalnızca kapalı liste) bozulmuyor; ANAYASA metni değişmediği için §11'de güncelleme gerekmiyor.
- Eskime testi: `cd backend && uv run pytest tests/test_agent_docs.py -q` → çıkış 0, "19 passed in 0.64s".
- Kayıt ve trailer: `python3 .github/scripts/tl_approval.py HEAD~1 HEAD` → çıkış 0, "1 commit denetlendi, 0 sorunlu". Commit yalnızca ajan dışı yollara dokunuyor (ADR, `.claude/`); `Denetim:` satırı gerekmez (§10 muafiyet).

Şartların durumu (önceki kayıt varsa): önceki kayıt yok. UYGUN için şartlar:
- Ş1: bulgu 1 düzeltmesi (tanım üretilen tip düzeyinde; openapi-typescript kanıtı ADR'de).
- Ş2: bulgu 2 düzeltmesi (genel ilke ve durumlar ya da açık kapsam dışı notu; `planner.md` sıralama maddesi kaldırma durumuyla uyumlu).
- Ş3: bulgu 3 atfı.
Hepsi TL onaylı yeni commit'le, ADR-098 ek 2'nin düzeltmesi olarak (ek 2'nin altına ya da ek 3). Değişiklik §10 › Anayasa değişikliğinin yürürlüğü gereği şu an yürürlüktedir. Şartlar karşılanana kadar planlar ek 2'nin bugünkü metnine dayanırsa RM kırığı tekrarlanabilir.

ÖNERİLER (karar etkilemez):
1. Teslim kaydındaki "denetmenin kendi payı" (`2026-11-24-rm-teslim.md:112`) ele alınmamış. Ek 1'de olduğu gibi `.claude/agents/auditor.md` tasarım kapısına bir kontrol eklensin: "başka sahipli tüketicisi olan şema değişikliğinde adım sırası tüketici derlemesini kırmıyor mu".
2. "Gerekirse daraltılır" açık uçlu. Kalıcı `| None` alanlar §4.2 tip tasarımında (`None` işleme) yük bırakır. Planda daraltma adımı ya da "daraltılmayacak, çünkü …" notu zorunlu olsun.
3. Mekanik koruma: kaynak adımın commit'inde ön yüz `tsc -b` koşusu (`backend-gates`'te üretilen tip değişince `frontend-gates` › tsc). Talimatın yerine geçmez ama kırığı commit anında yakalar. Kapsam devops/test-engineer kararı.

Dosyalar: /Users/salihyakici/Documents/hisar/docs/adr/README.md (satır 4515–4522), /Users/salihyakici/Documents/hisar/.claude/agents/planner.md (satır 90–92), /Users/salihyakici/Documents/hisar/.claude/skills/team-workflow/SKILL.md (satır 125–126), /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-24-rm-teslim.md (satır 30–32, 110–116).
