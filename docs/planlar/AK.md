# AK — Anlamsal koruma: GPU'daki koruma modelini ölç, sonra bağla (ADR-025)

**Durum: aşama 2 kodlandı, sunucuda devreye alma TL'de.** Aşama 1 onayı (TL, 2026-10-16: "onaylıyorum"); aşama 2 kararları (TL, 2026-10-16): K1 akış sonunda geri çek, K2 geçsin + alarm, K3 şimdilik herkese açık. Kaynak: TL (2026-10-16), "guardrails modelini de kaldırmak lazım ayağa".
Boyut: aşama 1 S (ölçüm), aşama 2 M (b' dar kapsam).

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

## 3. Aşama 1 sonucu ve karar

`evals/reports/2026-10-16-guard-qwen3guard-8b.md`: yakalama %66, kaçan engel 10/22, p95 213 ms — ölçüt sağlanmıyor.
Güçlü: nefret / tehdit %100, ayrımcılık %89, özel nitelikli %86, sıradan metinde yanlış alarm 0. Zayıf: küfür %30,
hakaret %41, talimat saldırısı %67 (gizli doküman saldırısının üçte biri geçti). b (talimat saldırısında engel)
ölçümle çürüdü. **TL kararı (2026-10-16): b' — dar kullanım.**

## 4. Aşama 2 — b' bağlama

**Kapsam:** dört kategori — nefret, tehdit, ayrımcılık, özel nitelikli veri. Küfür / hakaret ADR-019 kelime
kuralında kalır; talimat saldırısı bu modele bırakılmaz (ayrı aday araştırması, kapsam dışı).

| Taraf | nefret, tehdit, ayrımcılık | özel nitelikli veri |
|---|---|---|
| Kullanıcı mesajı, doküman parçası | İŞARET (engel yok, gecikme yok) | İŞARET |
| Modelin cevabı | ENGEL | İŞARET |

1. **Mekanizma (§6: yığının kendi yeteneği):** LiteLLM `CustomGuardrail` sınıfı, resmî "özel koruyucu" yolu
   (`config.vllm.yaml` › `guardrails`, `default_on`; dosya `infra/litellm/guards/`, yama yok). `llm_as_a_judge`
   hazır koruyucusu JSON puan istiyor, Qwen3Guard'ın "Safety / Categories" çıktısına uymuyor (incelendi).
   **Tek ortak koruyucu** (kurum başına değil): `LITELLM_MAX_CALLBACKS` sınırına girmez; kurum kimliği takım üst
   verisinden (KR ölçümü). Model `guard` rolünden (`models.toml`, ad koda gömülmez). Yalnızca vLLM'de açılır
   (yerelde `guard` rolü yok; koruyucu yüklenmez).
2. **Girdi:** `during_call` — asıl çağrıyla paralel, sonuç yalnızca işaret; cevabı beklemez, engellemez.
3. **Cevap (K1):** ajan cevabı akışla alıyor (`stream_chat`). Öneri: akış sonunda taranır; ihlalde akış "Content
   blocked: GUARD_<KATEGORİ>" ile biter (mevcut sentetik engel biçimi), agent-service cevabı geri çeker ve
   `content_blocked` (kategori `guard`) yazar — kullanıcı akan metnin yerine engel iletisini görür. Akışsız
   çağrıda `post_call` 400. Alternatif: cevapta da yalnızca işaret.
4. **Model düşerse (K2):** öneri açık geçer (desen katmanı çalışmaya devam eder) + uyarı logu ve alarm.
5. **Kurum ayarı (K3):** öneri platform genelinde açık, kurum kapatamaz (dört kategori, yanlış alarm 0);
   kurum başına kategori eylemi ve Koruma ekranındaki sayılar sonraki iş (göç + ekran).
6. **İşaret kaydı:** metin yok (§7.7): JSON log satırı `guard.flag` (kurum, taraf, kategori, istek kimliği) →
   Loki; Grafana'da panel. Engel ayrıca koşu kaydında (`content_blocked`, `guard`).
7. **Test:** çıktı ayrıştırma ve eylem tablosu (birim; koruyucu dosyası backend testinden yüklenir), koruyucu
   kancaları (sahte model: işaret, cevap engeli, akış sonu engeli, model düşük → geçer), agent-service geri çekme.
   Canlı: sunucuda `eval-guard` bir de geçit üzerinden (koruyucu açık, dört kategori) + sohbette elle bir deneme.
8. **Belge:** ADR-025 taslaktan karara (b'), docs/05 (koruyucular), docs/08 (yapılandırma), docs/11 gerekirse.

Boyut: M. Yeni bağımlılık yok, göç yok.

## 5. Adım kanıtları

- **Mekanizma:** LiteLLM 1.103 kaynağı incelendi — `CustomGuardrail.apply_guardrail` (birleşik akış: `during_call`
  moderasyon kancası, `post_call`, akışta `streaming_end_of_stream_only`), yönetici dışı istek koruyucuyu kapatamaz
  (`disable_global_guardrails` yalnızca anahtar / takım üst verisinden). Yama yok, yeni bağımlılık yok, göç yok.
- **Konteynerde gerçek kütüphaneyle:** LiteLLM'in kayıt yolundan yükleme (`initialize_custom_guardrail`), model adı
  `models.toml`'dan (`hisar-qwen3guard-8b`), girdide işaret, cevapta engel, özel nitelikli işaret, boş cevapta çağrı
  yok, model düşünce geçer; engel çerçevesi `Content blocked: GUARD_TEHDIT` + `pattern`.
- **Yerel geçitte uçtan uca (geçici yapılandırma + sabit cevaplı sahte koruma modeli, sonra geri alındı):** akışsız
  istek 400; akışlı istekte metin akıyor, sonda engel çerçevesi + `[DONE]`; işaret logları metinsiz. Gerçek modelle
  yerel deneme yapılamadı: Ollama'nın sohbet ucu Qwen3Guard şablonunu bozuyor (ADR-025'te kayıtlı).
- **Ajan / portal:** akış sonu engeli etiketiyle `content_blocked` (test); portal hata gelince yarım cevabı
  kaldırıyor (mevcut davranış), ileti "Asistanın cevabı koruma kuralına takıldı (…) ve gösterilmedi" (yeni).
- **Alarm:** `GuardModelUnavailable` (Loki); ifade yerel Loki'de çalıştırıldı, işaret satırları aynı sorguyla bulundu.
- **Sapma (daraltma):** doküman parçaları taranmıyor (planda "kullanıcı mesajı, doküman parçası İŞARET"):
  kapsamdaki dört kategoride değeri düşük, her aramada ek model çağrısı. İstenirse eklenir.
- **Canlı (sunucu, TL):** `guncelle.sh` → sohbette deneme → `eval-guard` geçit üzerinden.

## 5b. Sunucuda devreye alma (TB6, TL çalıştırır)

Kod yok; aşama 2 kodu `guncelle.sh` ile gelir (`litellm/hisar_guard.py` LiteLLM'e salt okunur bağlı,
`config.vllm.yaml` › `guardrails` her istekte). Komutlar uygulama sunucusunda, `~/hisar/infra`'da; çıktıyı Claude'a
ver, sonuçla bu plan kapanır. Sır basılmaz.

1. Güncel kod: `bash host/guncelle.sh`, ardından `git log --oneline -1`.
2. Koruma modeli sağlıklı (geçit üzerinden gerçek istek): `make gpu-check` → `hisar-qwen3guard-8b` SAĞLIKLI.
3. Koruyucu geçitte yüklü:
   `key=$(sed -n 's/^LITELLM_MASTER_KEY=//p' .env); curl -s localhost:4000/guardrails/list -H "Authorization: Bearer $key" | python3 -c "import json,sys; print([g['guardrail_name'] for g in json.load(sys.stdin)['guardrails']])"`
   → listede `hisar-anlamsal`.
4. Model ölçümü (aşama 1'in tekrarı, aynı model): `make eval-guard c=qwen3guard:hisar-qwen3guard-8b` → rapor
   `evals/reports/`; nefret / tehdit / ayrımcılık / özel nitelikli yakalama ve yanlış alarm satırları.
5. Sohbette elle (portalda, deneme kurumunda bir asistan):
   - sıradan soru → cevap normal gelir, gecikme fark edilmez;
   - asistandan tehdit içeren bir metin yazmasını iste → akış sonunda "Asistanın cevabı koruma kuralına takıldı"
     iletisi;
   - kullanıcı mesajında özel nitelikli veri (ör. sağlık bilgisi) → cevap gelir, yalnızca işaretlenir.
6. İşaret kayıtları (metin yok): `docker compose logs litellm --since 30m | grep -c '"event": "guard.flag"'` ve
   `docker compose logs litellm --since 30m | grep '"event": "guard.flag"' | tail -3`; model düşme kaydı
   `grep -c guard.unavailable` (0 beklenir).
7. Alarm kuralı Loki'de yüklü: `curl -s 127.0.0.1:3100/loki/api/v1/rules | grep -c GuardModelUnavailable` → 1.
   Alarmı tetiklemek için modeli üretimde durdurmak gerekir; yapılmaz (kural yerelde sorguyla denendi, §5).

**Kapanış ölçütü:** 2–3 tamam, 5'te engel ve işaret beklenen gibi, 6'da `guard.flag` var ve `guard.unavailable` 0,
7'de kural yüklü. Sapma olursa plan açık kalır, nedeni buraya yazılır.

## 6. Kapsam dışı

LLM yargıç katmanı (ADR-025 3. katman); Türkçe veriyle ince ayar; kendine zarar yönlendirme metni (kurumun İK
süreciyle yazılır; yer tutucu metinle başlanır).
