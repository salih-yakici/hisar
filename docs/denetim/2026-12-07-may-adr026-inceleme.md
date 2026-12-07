# Denetim — MAY: ADR-026 eki incelemesi

Tarih: 2026-12-07 · Denetmen: auditor · Commit: 6f212a71 · Plan: docs/planlar/MAY.md @ 277460f5addd214656878ceb581ef1c000bb12f4

PLAN SÜRÜMÜ: `6f212a71439e1d75b8f5fb15c10ede35023d987f` — `docs/adr/README.md` (ADR-026 eki, MAY; plan taslağı `docs/planlar/MAY.md` @ `277460f5addd214656878ceb581ef1c000bb12f4`)
KARAR: UYGUN
ÖZET: Ek, planın "Anayasa / ADR etkisi" taslağıyla kelimesi kelimesine aynı. Yalnızca iki fark var: tarih (2026-12-xx → 2026-12-07) ve sona eklenen plan/kayıt yolu cümlesi. Commit ADR-026'ya yalnızca ek getiriyor (§12) ve uygulanan kodla çelişmiyor. Engelleyici bulgu yok.
BULGULAR (önem sırasıyla): yok.
Ölçümler (kanıt):
- Kapsam: `git show --stat 6f212a71` yalnızca `docs/adr/README.md` dosyasını gösteriyor, +11 satır, silinen satır yok. Ek, ADR-026'nın (satır 981, "GPU sunucusu modelleri …") "Geri dönüş koşulu" paragrafından sonra, ADR-027 ayıracının önünde duruyor. Eski metin değişmemiş (§12).
- Taslakla karşılaştırma: plan satır 324–332 ile ek metni karşılaştırıldı. Yukarıdaki iki fark dışında metin aynı. `git diff --stat 277460f5 6f212a71 -- docs/planlar/MAY.md` boş, yani plan o SHA'dan beri değişmemiş.
- İleti: `TL onayı: 2026-12-06 — "Onaylıyorum (Önerilen)"` satırı var. ADR commit'i `Denetim:` istemiyor (muaf), yine de satır yazılmış.
- Kodla tutarlılık (5e16664c..de12f8e1 ve ara commit'ler 831dd530, ac097b3a):
  - `[<arka uç>.models."<anahtar>".sampling]` tablosu var: `infra/models.toml:86` ve `:188`.
  - Kapalı ad listesi var: `class SamplingName(StrEnum)`, `backend/modules/inference/contract.py:48`.
  - "Şemada olmayan değer gönderilmez" ilkesi kodda karşılanıyor: `clean_sampling` (contract.py:82–97), `run_graph.py:132` rolün bugünkü şemasıyla süzüyor; yedek modelde `model_kwargs={}`, `run_graph.py:88`.
  - Rol tutulmaya devam ediyor, ekranda yalnızca ad görünüyor: `AvailableModel.role/name` (contract.py:100–106), 317b8d0b.
  - `definition.sampling` var: studio tarafı 6469860b, ayrıca şablonda ret `template_rules.py:33`.
  - "Boş alan gönderilmez" ilkesi kodda karşılanıyor: `gateway_model.py:53`, varsayılan `{}`.
TESLİM NOTLARI: yok
ÖNERİLER (karar etkilemez): Kayıt dosyası `docs/denetim/2026-12-06-may-tasarim.md` "# Denetim — MAY sürüm 1 …" başlığıyla başlıyor; ajan tanımı ise ilk satırların `PLAN SÜRÜMÜ` / `KARAR` olmasını istiyor. Kod commit'lerinde `tl_approval.py` bu kaydı kabul ettiyse sorun yok; teslim kapısında betik çıktısıyla doğrulanmalı.
