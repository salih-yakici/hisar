# CIH tasarım kapısı (2. tur) — 2026-12-04

Denetmen: auditor. Plan `docs/planlar/CIH.md` @ 0eafd54c (sürüm 2). Ajanın raporu aynen:

```text
PLAN SÜRÜMÜ: `0eafd54c2315c937d1a390f618bb613497e15be0` — `docs/planlar/CIH.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: Sürüm 1'in dört şartı plana işlenmiş. Eklenen "CI sonucu" işi doğru kurulmuş. Ancak sürüm 2 kendi koyduğu kuralı bozan bir boşluk açıyor: yeni eşitlik testi `test_ci_parts.py` bir belgeyi (`docs/adr/README.md` › ADR-103 madde 3) okuyor, ama ADR-103'teki belge testi listesinde yok. Yalnızca ADR-103'ün listesini değiştiren bir belge PR'ında bu test koşmaz. Listeye ekleme anayasa metnini değiştirdiği için uygulama kararıyla yapılamaz (ADR-102 madde 2 C).

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 › Anayasa değişikliği incelemesi md. 1–2; ADR-102 md. 2 (C)] CIH.md › Anayasa / ADR etkisi, ADR-103 madde 3 "Belge testleri" ve Adım 1 "eşitlik" — Adım 1'in eşitlik testi `docs/adr/README.md`'yi okuyor; `docs/**` belge tanımında. ADR-103 madde 3'teki belge testi listesi ise yalnızca dört test sayıyor: `test_agent_docs.py`, `test_modules.py`, `test_update_plan.py`, `test_tl_approval_check.py`. Somut sonuç: ADR-103 madde 3'ün listesini değiştiren (ve `ci_parts.py`'ye dokunmayan) bir PR `docs_only=true` alır. Böylece listeyi koruyan eşitlik testi tam da korumak için yazıldığı değişiklikte koşmaz ve kırmızı ancak `main` push'unda çıkar. Bu, §9 taslağının "belgeyi okuyan testler listede" iddiasıyla çelişir; "belge tanımını değiştirmek anayasa değişikliğidir" cümlesinin otomatik koruması da PR'da işlemez. Düzeltme: ADR-103 madde 3 "Belge testleri" satırına `backend/tests/test_ci_parts.py` eklenmeli; `DOCS_TESTS` ve eşitlik testi de buna uymalı. Tek satırlık bir plan sürümü (sürüm 3) yeterli.

Şartların durumu (sürüm 1 kaydı `docs/denetim/2026-12-04-cih-tasarim.md`):
- Şart 1 (belge tanımı ve belge testi listesi anayasada, değiştirmek anayasa değişikliği) → karşılandı. Listeler ADR-103 madde 3'te harfiyen; "anayasa değişikliğidir" cümlesi hem §9 taslağında hem ADR'de; eşitlik testi adım 1'de. Bulgu 1 bu şartın uygulanmasındaki eksik.
- Şart 2 (ADR-103 tam metin) → karşılandı. ADR-103'te bağlam, dört karar kalemi, ADR-101 / 102 ile ilişki, beş reddedilen seçenek ve geri dönüş koşulu var.
- Şart 3 (gerçek ağaç denetimi yalnızca `backend-check`'te) → karşılandı. Adım 1 testleri saf fonksiyonlarla ve sahte kimlik kümeleriyle; gerçek ağaçta `--collect-only` yok.
- Şart 4 (fark birleşme tabanıyla; boş fark ya da hata → tam koşu) → karşılandı. `scope` `BASE...HEAD` kullanıyor ve `fetch-depth: 0`; boş fark ya da `git` hatası `docs_only=false` veriyor; `is_docs_only([])` → `False` testte.
- Not ve öneriler (aynı commit'in tam sayısı, `$X` yazımı, tek kontrol adı) → işlenmiş.

Yeni öğeleri ölçtüm (bulgu değil):
- `result` işi doğru kurulmuş: `needs` bütün işler, `if: always()`; `failure` ya da `cancelled` → çıkış 1, `skipped` geçer. Bir matrix ayağı kırılınca `needs.<iş>.result` failure olur. `scope` kırılırsa ağır işler örtük `success()` yüzünden atlanır, ama `result` scope'un kırıldığını görüp kırmızı verir; hata sessiz kalmaz. Adımda `GATE_TOOL` jetonu olmadığı için `gate_steps` etkilenmez.
- `approval` ve `security` koşulsuz kalıyor. `main`'e push'ta `docs_only` her zaman false; tam takım garantisi korunuyor.
- `test_english_code.py`'nin listeden çıkması doğru: belge okumuyor. Liste bulgu 1 dışında tam; geçen turdaki ölçüm geçerli.
- §9 taslağı ve ADR-103, `CLAUDE.md`, ADR-101 (`docs/adr/README.md:5124`) ve ADR-102 (`docs/adr/README.md:5213`) ile çelişmiyor; ilişki ADR'de yazılı. ADR-103 numarası boş. `devops.md:181` metni A0'da.
- Kabul ölçütü ölçülebilir: duvar süresi `gh run view --json jobs` ile, eksiksizlik `backend-check` ile.

TESLİM NOTLARI: — (karar UYGUN değil)
ÖNERİLER (karar etkilemez):
- Bu üçüncü tur olacak. ADR-102 madde 5'e göre önce TL'ye "böl / daralt / devam" sorulmalı. Değişiklik tek satır (ADR-103 madde 3'e `backend/tests/test_ci_parts.py`); "devam" en ucuz yol.
```
