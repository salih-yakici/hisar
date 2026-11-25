PLAN SÜRÜMÜ: `302441952647a3731d112f77c05cab90f748c707` — `docs/planlar/BK-anayasa-A1-ek1.md` (taslak sürüm 2)
KARAR: UYGUN
ÖZET: Ek, `.claude` dosyalarında ve ANAYASA §15.7'de yalnızca yol atıflarını değiştiriyor. K19 kuralı kodu taşıyan commit'e yalnızca yol değiştirme izni veriyor; metin, örnek çiti, sembol adı ve kural değişikliği bu iznin dışında. Kapı atlatma sınırı diff denetimine bağlı. Tam tarama, test-engineer'ın `test_agent_docs` ayrıştırıcısıyla yapılmış; değişmesi gereken altı başvuru ve matris satırları doğru commit'lere atanmış.

BULGULAR (önem sırasıyla):
Yok.

İnceleme maddeleri:
1. **Kapı daraltma, muafiyet, yoruma açık ifade.**
   - K19 (§ 0) dar: yalnızca yol ve gerekirse `dosya::Sembol` çapasının dosya kısmı değişebilir.
   - Kapsam BK ile sınırlı ("BK'de kodu taşıyan ya da bölen her commit").
   - Her değişen satır commit iletisinde eski ve yeni yoluyla yazılıyor; reviewer ve teslim kapısı `.claude` farkının yalnızca yol belirtecinde olduğuna bakıyor.
   - Joker yolun reddi doğru (§1.1 madde 5).
2. **Çelişki.**
   - § 1.1–1.3'teki çapa yolları kapanış tablosuyla uyumlu: `PgTenantScope` ve `OutModel` `apps/shared`'e gidiyor.
   - `backend-gates:95`'teki `Page` ve `page` portalda kaldığı için değişmiyor.
   - § 2'deki "Ortak" matris satırından düşen yollar silinen dosyalar; yeni sahipsiz yol doğmuyor.
   - Ana A1 taslağı (`docs/planlar/BK-anayasa-A1.md` @ `5d64ba53`) değişmiyor.
   - §15.7 atfının adım 5'ten sonraki madde 9 kapanış commit'ine bırakılması doğru: dosya o ana kadar portalda duruyor.
3. **§8 tablosu:** yeni teknoloji yok.
4. **Yetenek iddiaları:** `test_agent_docs`'un yol, matris ve çapa denetimi ölçüldü (`backend/tests/test_agent_docs.py:78,206,680–750`). Matris kapsamı iddiası (adım 6, `apps/ops_api/wiring`) doğru.
5. **ADR:** yeni ADR eki yok. Değişiklik yalnızca yol ve BK kapsamında olduğu için bu yeterli. K19 BK dışına taşınırsa kalıcı bir süreç kuralı olur ve ADR eki ister (§10).
6. **§17:** taşınacak açık konu yok.

ÖNERİLER (karar etkilemez):
- **Başlık numarası:** taslakta iki ayrı "§ 4" başlığı var ("Kapsam dışı" ve "Tam tarama"). § 4.1 ve § 4.2 alt başlıkları yalnızca ikincisinin altında. Birincisi § 6 olarak numaralanırsa iletilerdeki `§ <n>` atfı tek anlamlı olur.
- **Adım 6'daki atıf:** BK sürüm 6'nın adım 6 satırı ops matris satırı için "A1 eki § 4.2" diyor. Bu satır ekin § 4.1 tablosunda ("Değişmesi gerekenler"); § 4.2 "Değişmesi gerekmeyenler". Adım 6'nın commit iletisinde § 4.1 yazılmalı.
- **İleti biçimi:** § 0'da iki ayrı `Anayasa metni:` biçimi tanımlı: satır başına `§ 0 (K19) <dosya>:<satır> <eski> → <yeni>` ve commit başına `§ <n> (inceleme …)`. Uygulayan ajanlar ikisini birlikte yazar; teslim kapısı her iki satırın da varlığına bakar.

Koşulan testler: koşulmadı (anayasa taslağı incelemesi). Okunanlar:
- `git show 30244195:docs/planlar/BK-anayasa-A1-ek1.md` (tamamı);
- `backend/tests/test_agent_docs.py:78,206,680–750`;
- `git show 5fedc1de -- .claude/skills/team-workflow/SKILL.md docs/adr/README.md`.

Ana ağaçta değişiklik yok.

Doğrulanamayan risk: `.claude/agents/agent-engineer.md:153`'teki örnek çitinin `run_graph.py`'de birebir yer alacağı. Bu dosya adım 9'da doğuyor; `test_example_anchors_resolve` o commit'te ölçer.
