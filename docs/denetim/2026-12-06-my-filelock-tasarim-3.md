# Denetim — MY ek: filelock sürüm 3 (tasarım kapısı)

Tarih: 2026-12-06 · Denetmen: auditor · Plan: docs/planlar/MY-filelock.md @ 2ce00534d0735d866b9688490ba002c8cf334d46

PLAN SÜRÜMÜ: `2ce00534d0735d866b9688490ba002c8cf334d46` — `docs/planlar/MY-filelock.md` (sürüm 3)
KARAR: UYGUN
ÖZET: Sürüm 2'nin tek şartı karşılandı: adım 2 artık voice-engineer'ın, devops danışılan rolde. Teknik içerikte değişiklik yok. exclude-newer 2026-11-22T03:00:00Z'ye çekilip filelock 4.3.0'a geçilince kilitte yalnızca filelock değişiyor; bu, CI'da watermark kilidinde bulunan 30 CVE'nin hepsini kapatıyor.
BULGULAR (önem sırasıyla): yok.
Şartların durumu (önceki kayıt: sürüm 2 @ 3a448f90, ŞARTLI UYGUN):
- Bulgu 1 (adım 2'nin sahibi) → karşılandı. Kanıt: `git diff 3a448f90 2ce00534 -- docs/planlar/MY-filelock.md` çıktısında adım 2 satırı şöyle: "**Adım 2 (voice-engineer; danışılan devops: imaj yeniden kurulumu ve sunucu notu):**". Bu, team-workflow sahiplik matrisindeki `infra/{voice-agent,watermark}` | voice-engineer | imaj, compose, ağ `devops` satırıyla uyumlu.
- Diff'te bundan başka iki değişiklik var: Durum satırı ve yeni "**Teslim kanıtı:** watermark imajı yerelde yeniden kurulur, sağlık kontrolü yeşil" satırı. İkisi de davranışı ya da kapsamı değiştirmiyor; kanıt satırı benim önceki önerimdi. Adım içeriği, exclude-newer değeri, yükseltme komutu ve etki haritası sürüm 2 ile aynı. Bu yüzden sürüm 2'de yaptığım ölçümler geçerli:
  - Kopyada kuru deneme: "Update filelock v4.2.4 -> v4.3.0", başka paket değişmiyor.
  - 4.3.0'ın yükleme zamanı 2026-11-22T02:15Z, yani yeni sınırın içinde.
  - CI run 47654111770 / job 146096498073: 30 CVE'nin hepsi filelock 4.2.4'te. Düzeltme sürümü 29'unda 4.3.0, birinde 4.2.12.
- Plan, değerlendirdiğim SHA'dan beri değişmedi: `git diff 2ce00534 -- docs/planlar/MY-filelock.md` boş. 3a448f90, 2ce00534'ün atası. Commit iletisinde `TL onayı: 2026-12-06 — "Evet, yükselt ve birleştir (Önerilen)"` satırı var.
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok.
ÖNERİLER (karar etkilemez):
1. Anayasa boşluğu (TL'ye, sürüm 2'den devam ediyor): devops.md'deki "imaj" ifadesinin ayrı servisin `pyproject.toml` / `uv.lock` kilidini kapsayıp kapsamadığı yazılı değil (devops.md:108). Sahiplik matrisine bunu açıkça söyleyen bir satır eklenebilir.
