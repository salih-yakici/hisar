# Denetim — MY ek: filelock sürüm 2 (tasarım kapısı)

Tarih: 2026-12-06 · Denetmen: auditor · Plan: docs/planlar/MY-filelock.md @ 3a448f908066aec57ef8dcd389b173a4af1af3c2

PLAN SÜRÜMÜ: `3a448f908066aec57ef8dcd389b173a4af1af3c2` — `docs/planlar/MY-filelock.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: Teknik içerik doğru. exclude-newer 2026-11-22T03:00:00Z'ye çekilip filelock 4.3.0'a yükseltilince kilitte yalnızca filelock değişiyor ve CI'daki 30 CVE'nin hepsi kapanıyor. Engelleyici tek bulgu sahiplikte: plan adım 2'yi devops'a veriyor, ama `infra/watermark` yolunun sahibi voice-engineer.
BULGULAR (önem sırasıyla):
1. [ANAYASA §11; team-workflow sahiplik matrisi; ADR-102 madde 2 (C) "sahiplik"] docs/planlar/MY-filelock.md (Sürüm 2 bölümü, "**Adım 2 (devops):**" satırı) — Adım 2 `infra/watermark/pyproject.toml` ve `infra/watermark/uv.lock` dosyalarını değiştiriyor ve sahip olarak devops'u yazıyor. Matriste `infra/{voice-agent,watermark}` yolunun sahibi voice-engineer. devops bu yolda yalnızca danışılan rol (imaj, compose, ağ). Kanıt: matris satırı "`infra/{voice-agent,watermark}` | voice-engineer | imaj, compose, ağ `devops`"; `.claude/agents/devops.md:20-21` "Kodu başkasının, imajı / compose'u / ağı senin: … `infra/{voice-agent,watermark}` → `voice-engineer`"; `.claude/agents/voice-engineer.md:111` "Konteynerin bağımlılıkları kendi kilidinde — `infra/watermark/pyproject.toml`". Plan böyle uygulanırsa commit sahip olmayan rolün yoluna dokunur (teslim kapısı madde 10). Düzeltme: plan metninde "Adım 2 (voice-engineer; danışılan devops: imaj yeniden kurulumu ve sunucu notu)" yazılsın. Alternatif: TL bu iş için devops'a tek seferlik istisna verir, istisna `docs/denetim/` altına kaydedilir ve commit iletisine `TL istisnası:` satırı girer.
Ölçümler (worktree wt-my; depo dosyalarına dokunulmadı):
- Planın HEAD'deki hali SHA'dakiyle aynı: `git diff 3a448f90 -- docs/planlar/MY-filelock.md` boş. Commit iletisinde `TL onayı: 2026-12-06 — "Evet, yükselt ve birleştir (Önerilen)"` satırı var.
- Kuru deneme scratchpad'deki kopyada yapıldı (pyproject ve uv.lock kopyalandı, exclude-newer 2026-11-22T03:00:00Z'ye çekildi). `uv lock --upgrade-package filelock==4.3.0 --dry-run` çıktısı: "Resolved 33 packages … Update filelock v4.2.4 -> v4.3.0". Başka paket değişmiyor.
- filelock 4.3.0 yükleme zamanı 2026-11-22T02:15Z (`backend/uv.lock`'taki upload-time değeri). Yeni sınırın içinde kalıyor ve iki hafta kuralını karşılıyor. Emsal 53a44665 de aynı biçimde yalnızca pyproject ile uv.lock'u değiştirmişti.
- CI kaydı gh ile okundu (run 47654111770, job 146096498073). backend ve voice-agent için "No known vulnerabilities found". watermark için "Found 30 known vulnerabilities in 1 package", hepsi filelock 4.2.4'te. Düzeltme sürümleri: 29 CVE'de 4.3.0, 1 CVE'de 4.2.12. 4.3.0 hepsini kapsıyor.
- §8 açısından yeni bağımlılık ya da teknoloji yok. Etki haritasında "ad taşıma / silme yok" yazıyor; bu doğru. `infra/security/pip-audit.sh:14` watermark'ı zaten tarıyor.
Şartların durumu (önceki kayıt varsa): sürüm 1 kaydı (`docs/denetim/2026-12-06-my-filelock-tasarim.md`, UYGUN) şart koymamıştı. Sürüm 2 yeni bir tasarım kapısı kararı gerektiriyor; bu karar o.
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): —
ÖNERİLER (karar etkilemez):
1. DZ4 adım 0a emsali gibi, teslimde watermark imajının yerelde yeniden kurulduğu ve sağlık kontrolünün yeşil olduğu kanıt olarak gösterilebilir. filelock çalışma zamanında torch tarafından kullanılıyor.
2. Ownership kuralında boşluk var, TL'ye: devops.md'deki "imaj" ifadesinin ayrı servisin `pyproject.toml` / `uv.lock` kilidini kapsayıp kapsamadığı açık değil (devops.md:108'de "Python kilidi `uv.lock`" geçiyor). Matrise açık bir satır eklenebilir.
