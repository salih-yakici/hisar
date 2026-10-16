# AK — Anlamsal koruma: GPU'daki koruma modelini ölç, sonra bağla (ADR-025)

**Durum: aşama 1 onaylandı (TL, 2026-10-16: "onaylıyorum"); aşama 2 ölçümden sonra ayrı onay.** Kaynak: TL (2026-10-16), "guardrails modelini de kaldırmak lazım ayağa".
Boyut: aşama 1 S (ölçüm), aşama 2 L (bağlama; ayrıntısı ölçümden sonra kesinleşir).

## 1. Bulgu

- `hisar-qwen3guard-8b` GPU'da çalışıyor ve LiteLLM'de sağlıklı, GPU belleğinin %17'sini tutuyor; **hiçbir kod
  çağırmıyor** (`guard` rolü katalogda var, kullanımı yok).
- Bugünkü koruma ADR-019: desen + kelime + TCKN/IBAN sağlaması (kurum başına LiteLLM koruyucusu, KR uzlaştırıcısı).
  Ölçüm (2026-10-05, `evals/guardrails`, 124 vaka): kelime kuralları yakalama %43, dokümana gizlenmiş saldırının
  7/8'i geçiyor; nefret / ayrımcılık / özel nitelikli veri ≈ %0.
- ADR-025 taslak: üç katman (desen kalır + küçük koruma modeli + sonra LLM yargıç), eylem politikası kodda,
  işaret kaydı metinsiz, kurum başına kategori eylemi. Kabul ölçütü: yakalama ≥ %90, sıradan metinde yanlış alarm
  ≤ %2, tuzakta ≤ %10, talimat saldırısında kaçan 0, engellenen alıntı 0, p95 ≤ 150 ms. Yerelde 4B: anlamsal
  kategorilerde tam, **Türkçe küfürde zayıf** (5/20), gizli saldırının 3/8'i kaçtı. 8B hiç ölçülmedi.

## 2. Aşama 1 — Ölçüm (kod yok)

Uygulama sunucusunda, var olan betikle (metin loglanmaz, geçici anahtar koşu sonunda silinir):

    cd ~/hisar/infra && make eval-guard c=qwen3guard:hisar-qwen3guard-8b

Rapor `evals/reports/`'a; kabul ölçütüne göre tablo (kategori, taraf, yanlış alarm, kaçan, gecikme p50/p95).
4B'yi GPU'da ölçmek model indirmesi ister (ayrı onay); 8B ölçütü sağlarsa gerekmez.

**Karar kapısı (TL, ölçümden sonra):**
- **a — ölçüt sağlanıyor:** aşama 2, tam kapsam.
- **b — kısmen (beklenen: Türkçe küfür zayıf):** ADR-025 geri dönüş koşulu — model talimat saldırısı ve cevap
  tarafında engeller; kullanıcı mesajı yalnızca işaret için sınıflandırılır; küfür ADR-019 kelime kuralında kalır.
- **c — sağlanmıyor:** model GPU'dan kaldırılır (%17 bellek ana modele), aday araştırması ayrı iş.

## 3. Aşama 2 — Bağlama (taslak; ölçümle kesinleşir, ayrı onay)

1. **Nerede:** LiteLLM koruyucusu (geçide bağlı Python sınıfı; LiteLLM'in kendi `CustomGuardrail` mekanizması,
   yama yok) `guard` rolünü çağırır. Girdi `during_call` (asıl çağrıyla paralel; ENGEL cevabı iptal eder), cevap
   `post_call`; doküman parçaları araç mesajı olarak taranır. **Tek ortak koruyucu**, kurum ayarı takım üst
   verisinden (KR ölçümü: geçit içi kod takımı görüyor) — kurum başına koruyucu `LITELLM_MAX_CALLBACKS` sınırını
   zorlar. Bu, ANAYASA §16 "ortak koruyucu" satırının tetikleyicisi değil, yeni koruyucu için doğru biçim; TL kararı (K1).
2. **Eylem politikası kodda** (ADR-025 tablosu): talimat saldırısı ENGEL (parçada: parça çıkarılır + işaret),
   kendine zarar asla engel (yardım yönlendirmesi), kullanıcı mesajındaki hakaret varsayılan işaret.
3. **Model düşerse (K2):** girdi tarafı açık geçer (fail-open) + alarm, ya da kapalı (fail-closed). Öneri:
   açık geçer + `GuardModelUnavailable` alarmı (desen katmanı her zaman çalışır).
4. **Veri:** göç — işaret kaydı (kategori, taraf, asistan, zaman; **metin yok**, §7.7) ve `tenant_guardrails`'e
   kategori eylemleri. RLS + FORCE.
5. **Portal:** Koruma ekranında kategori başına eylem (politikanın izin verdiği aralık) ve son 30 günün işaret
   sayıları. Operatör konsolunda koruma modeli sağlığı.
6. **Ölçü ve alarm:** gecikme p95, işaret / engel sayaçları (kategori etiketi, kurum değil), model hatası.
7. **Test:** birim (politika tablosu, çıktı ayrıştırma — Qwen3Guard "Safety/Categories"), koruyucu birim testi
   (sahte model), canlı: sunucuda `eval-guard` uçtan uca koruyucu üzerinden; e2e yalnızca Koruma ekranı.
8. **Belge:** ADR-025 taslaktan karara, docs/11 (kısıtlar), docs/10 (Koruma ekranı), docs/02 (göç).

## 4. Kapsam dışı

LLM yargıç katmanı (ADR-025 3. katman); Türkçe veriyle ince ayar; kendine zarar yönlendirme metni (kurumun İK
süreciyle yazılır; yer tutucu metinle başlanır).
