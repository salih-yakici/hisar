Sonuç: GEÇER. KRİTİK ya da YÜKSEK bulgu yok, yalnızca üç DÜŞÜK var.

Kapsam: AKT adım 1'in tek kod commit'i 9e3ccb8c (`git show HEAD`). Plan `docs/planlar/AKT.md` @ ba55a76b (sürüm 2), kayıt `docs/denetim/2026-12-02-akt-tasarim-2.md` (UYGUN). Commit yalnızca plandaki 6 dosyaya dokunuyor, kapsam dışı değişiklik yok.

**Doğrulananlar**
- **Senaryo kurulumu:**
  - Altı `trap-bos-*` senaryosunun da tek turu var ve `passages` alanı yok; `load_set` bunlarda `hits = []` kuruyor.
  - `trap-servis` ile birlikte boş grupta 7 senaryo var.
  - İki takip tuzağında ilk turun parçası tek bölüme eşleşiyor: Madde 6'da "iki gün", Madde 5'te "on iş günü" (derlemde kendim baktım). Son turlar boş.
  - Sekiz soru metni ve parça başvuruları plandaki TL onaylı tabloyla birebir aynı.
- **`group()`:**
  - Ham YAML alanı `passages`'a bakıyor. `load_set` bu alanı silmeden yanına `hits` eklediği için koşudaki `row()` içinde de doğru grubu veriyor.
  - Dry-run çıktısı: `chat 10, fact 7, follow 4, trap·parçalı 7, trap·boş 7, trap·takip 2`, 37 senaryo, 252 öğe. Planla tutuyor.
- **`guard_summary` ve verdict:**
  - Yalnızca always satırlarını sayıyor. Risk toplamı fact, follow ve trap gruplarından geliyor; chat ayrı bilgi satırı olarak kalıyor.
  - Always koşmadıysa sonuç `None` ve "—" oluyor.
  - Always koştu ama hiç karar yoksa sonuç `None` ve "0 (bekçi karar logu yok)" oluyor; boş koşu GEÇTİ basmıyor.
  - Karar varsa sonuç "risk ≤ guard_no_max" karşılaştırması. Verdict, mevcut ölçütlerdeki gibi `scoped` satırları kullanıyor.
- **`RouteLog`:** iki olayı `if/elif` ile ayrı alanlara yazıyor (`last`, `guard`). `turn()` ikisini de sıfırlıyor. `task()` üç dönüş yolunun hepsinde `guard` döndürüyor, `EMPTY_OUT` yolu dahil.
- **Rapor:** karar yokken not basılıyor ve sayılar 0 olarak yazılıyor. Başlıkta set bileşimi satırı var. Testler bunu biçimiyle denetliyor.
- **Eski testler:** `_row`'a eklenen `guard=None` ve `group=kind` varsayılanları eski 64 testin anlamını değiştirmiyor; hepsi geçiyor.
- **İçerik loglanmıyor (§4.3.6, §7.7):** yeni log yok. `RouteLog` yalnızca `search` ve `reason` alanlarını okuyor.
- **Satır sınırı (400):** scoring 195, rapor 135, koşucu 279, yeni test 104, eski test 341 satır.
- **Sahiplik:** `evals/` ai-quality'nin. Kök test dosyalarına ai-quality kendi değişikliğinin testi olarak dokunmuş, test-engineer danışılan olarak commit iletisinde yazılı (team-workflow › Testi kim yazar).

**Bulgular**

[DÜŞÜK] Verdict değerindeki `reason` kırılımı yalnızca HAYIR'ları değil bütün kararları sayıyor
Dosya: `/Users/salihyakici/Documents/hisar/.worktrees/akt/evals/retrieval_scoring.py:136-139`
Sorun: Kırılım risk gruplarındaki bütün kararları sayıyor, EVET'ler dahil. Testteki örnek değer `"1 (model 2)"`: 1 HAYIR, ama yanında "model 2". Raporu okuyan bunu "2 HAYIR" sanabilir (§4.2 okunabilirlik).
Çözüm: Kırılımı yalnızca `search` false olan kararlardan kur ya da etiketi açık yaz (ör. "1 HAYIR; karar: model 2").

[DÜŞÜK] Grubu `GROUPS` içinde olmayan satır toplam `n`'ye giriyor ama hiçbir gruba girmiyor
Dosya: `/Users/salihyakici/Documents/hisar/.worktrees/akt/evals/retrieval_scoring.py:113-123`, `/Users/salihyakici/Documents/hisar/.worktrees/akt/backend/tests/test_eval_retrieval.py:45`
Sorun: `_row`'un varsayılanı (`group=kind`) trap satırına `"trap"` grubunu veriyor; bu ad `GROUPS`'ta yok. Böyle bir satır `n`'de sayılıyor, grup tablosundan sessizce düşüyor. Ürün satırında `row()` her zaman geçerli grup verdiği için bugün gerçek etkisi yok. Ama özet tutarsız girdiyi fark etmiyor (§4.2.6 sessiz varsayılana yakın). Varsayılan plandan geliyor.
Çözüm: `guard_summary` içinde bilinmeyen grubu `ValueError` ile reddet ya da `_row` varsayılanını gerçek gruba eşle (trap → `trap·parçalı`).

[DÜŞÜK] Bekçi kaydında `search` alanı yoksa karar EVET sayılıyor
Dosya: `/Users/salihyakici/Documents/hisar/.worktrees/akt/evals/patterns/run_retrieval.py:127-129`
Sorun: `getattr(record, "search", True)` alan adı kayarsa HAYIR'ı EVET'e çeviriyor ve risk 0 görünüyor. Yönlendirici satırındaki mevcut desenin aynısı.
Çözüm: AKK K3 bağlama testi (gerçek `needs_documents` çağrısı → `RouteLog.guard`) bu riski kapatır. AKK sürüm 5'te adım 7 kalemi olarak girdiğini denetle. İstenirse alan yoksa `reason="unparsed"` yazılabilir.

**Denetmene:** yok.

**Koşulan testler** (worktree `/Users/salihyakici/Documents/hisar/.worktrees/akt`)
- `cd backend && uv run pytest -q tests/test_eval_retrieval.py tests/test_eval_retrieval_guard.py tests/test_evals_import.py tests/test_logging.py` → 0, 64 passed.
- `uv run ruff check --config pyproject.toml ../evals ../infra` → 0.
- `uv run ruff check tests/test_eval_retrieval.py tests/test_eval_retrieval_guard.py` → 0.
- `PYTHONPATH=.:../evals uv run python ../evals/patterns/run_retrieval.py --dry-run` → 0; 37 senaryo, 45 tur, öğe 252 × tekrar 3.
- `uv run pytest -q tests/test_type_checking.py tests/test_code_standard.py tests/test_architecture.py` → 1. Kırmızı olan 3 test pyright kapısı; neden: "pyright kurulu değil" (worktree'de `tools/pyright/node_modules` yok, dosya yazmadığım için kurmadım). Pyright'ın `include` listesi `hisar_core, modules, apps, scripts`; `evals/` ve `tests/` kapsam dışı, yani bu commit'i etkilemiyor. Geri kalan 118 test geçti, 10 atlandı.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0, 5 commit denetlendi, 0 sorunlu.
- Tam takım koşulmadı; plana göre teslim kapısından önce koşulacak.

**Doğrulanamayan risk**
- `GUARD_EVENT = "agent.grounding_route"` değerinin AKK'daki ürün loguyla aynı olduğu bu dalda doğrulanamaz; main'de bu olay yok. Bağlama testi AKK'nın işi (plan K3).
- Gerçek koşuda HAYIR davranışı ancak AKK birleştikten sonra sunucuda ölçülebilir.
