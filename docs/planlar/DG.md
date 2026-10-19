# DG — Ajan güvenilirliği ölçümü: yazma akışları, tekrar, başarı oranı (çekirdek)

**Durum: kod tamamlandı; ilk set (adım 5) sunucuda TL'de. Plan onaylandı (TL, 2026-10-19: "onaylıyorum başla").** Kaynak: TL (2026-10-18). Sıra: AY → **DG** → KK → OT. Boyut: M.
Herhangi bir bağlı sistem ve asistan için çalışır; Jira yalnızca ilk set.

## 1. Bugün

- Ajan değerlendirmesi var (ADR-047): soru başına beklenen araç (+ argüman örüntüsü, en az / en çok), yasak araç,
  davranış, adım ve token sınırı, kayıtlı yanıtlar (bağlı sisteme gitmez), yazma araçları kuru çalıştırmada.
- Ajan katmanı sorunları yakalıyor ve koşu izine yazıyor (boş cevap, geçersiz argüman, sahte dosya, sahte onay, ilan
  edip yapmama — `retry` olayı, `reason`), ama **toplu ölçü yok**: bir asistanın yazma akışında yüzde kaç başardığını
  bilmiyoruz. Bugünkü Jira sorunlarını kullanıcı buldu.
- Her soru bir kez koşuluyor: yerel modelin dalgalanması ("bazen çalışıyor") ölçülmüyor.

## 1b. Hazır çözüm ölçümü (§6, TL 2026-10-19: "tamam yap")

`agentevals` 0.0.9 (LangChain, MIT; son sürüm 2025-07; bağımlılığı `openevals` → `langchain-openai`, OpenAI istemcisi,
`rich`) projeye eklenmeden ayrı klasörde denendi; aynı 6 vakada bizim `agent_checks` ile karşılaştırıldı (superset iz,
argüman superset): **uyum 2/6.** agentevals argüman tipini yakalıyor (sayı ↔ metin; bizim örüntü denetimi metin
karşılaştırdığı için kaçırıyor); bizim denetim en çok çağrı sayısını, yasak aracı, alt asistan içindeki çağrıyı ve
davranışları (onay istedi mi, reddetti mi, soru sordu mu, bütçe) yakalıyor — agentevals'te karşılığı yok. LangSmith
(tekrar, karşılaştırma) bulut / kurumsal lisans: kapalı (ADR-016). **Karar önerisi:** agentevals eklenmez; tekrar ve
oran Langfuse deneyleriyle (yığında, H19), iz denetimi kendi modülümüzde + argüman tipi.

## 2. Karar

1. **Tekrarlı koşu:** set N kez (varsayılan 3, kısıt `eval_repeats_max`); soru başına başarı oranı ve kararsızlık
   (aynı soruda bazen geçip bazen kalan) ayrı raporlanır. Ölçüm betiklerinde (`evals/`) Langfuse deneyi olarak
   (`run_experiment`, koşular arası karşılaştırma Langfuse'ta); portal değerlendirmesinde aynı veri modeliyle.
2. **Yazma akışı ölçüsü:** kuru çalıştırmada yazma çağrısı **doğru araçla ve doğru argümanla** yapıldı mı (mevcut
   argüman örüntüsü + yeni "tip" denetimi: sayı / metin / dizi — sprint kimliği gibi hataları yakalar), sahte onay ya
   da ilan edip yapmama oldu mu, kaç turda bitti.
3. **Güvenilirlik özeti:** koşu izindeki `retry` / `fallback` nedenleri sayılır (içeriksiz): asistan başına "yeniden
   deneme oranı", "denemeler tükendi" sayısı. Analitik › asistan sağlığı kartına bir satır.
4. **Otonomi kapısının girdisi:** asistan başına son değerlendirmenin yazma akışı başarı oranı ve kararsızlığı
   saklanır; OT kademe 3–4 için eşik buradan okunur (yayın kuralı deseni, ADR-043 `min_eval_score`).
5. **Set üretimi kolay olmalı:** gerçek bir sohbetten "değerlendirme sorusuna çevir" (soru + beklenen yazma aracı +
   o koşunun araç yanıtları kayıtlı yanıt olarak; argüman değerleri yer tutucuyla, içerik kurumun kendi verisi —
   kurum ekranında, onayla).

## 3. Adımlar

1. Tekrar ve oran: değerlendirme koşusuna `repeats`; sonuç tablosunda soru başına oran / kararsız işareti.
2. Argüman tip denetimi (`args` örüntüsünde `{"tip": "sayı"}` gibi) + yazma akışı sonucu (doğru yazma çağrısı,
   sahte onay / ilan sayısı) — `checks.agent_checks` genişler.
3. Güvenilirlik özeti: koşu izinden nedene göre sayım (harness `run_stats`), asistan sağlığı kartı.
4. Sohbetten soru üretme (Analitik › Koşular → "değerlendirmeye ekle").
5. İlk set: Jira demo asistanı, 10 yazma senaryosu (kart açma, atama, story point, sprinte ekleme, yorum, durum
   değiştirme) × 3 tekrar — sunucuda, kayıtlı yanıtlarla; rapor `evals/reports/`.
6. Belge: ADR-047 eki, docs/07, docs/10 (ekran).

## 4. Kapsam dışı

Model değişikliği (ölçüm sonucu ayrı karar: daha güçlü model / ince ayar); LLM yargıç ile serbest metin puanlama
(var olan yargıç kalır).

## 5. Adım kanıtları

- **Adım 1:** `repeats` (göç 0061, `eval_repeats_max`), koşucu soru × deneme yazar ve kaldığı denemeden sürer;
  `unstable` SQL'de (kilitli okumada sayılmaz). Langfuse deneyi ölçüm betiklerinde zaten var (H19); portal
  değerlendirmesi kendi tablosunda.
- **Adım 2:** tip önekleri (`TYPE_PREFIXES`), kayıt önerisi tipli; `context.problems` (harness) → `ChatAnswer` →
  `ProbeReply` → `eval_results.problems`.
- **Adım 3:** `reliability` (koşu izindeki `retry` nedenleri; değerlendirme / önizleme hariç), sağlık kartı ve asistan
  analitiği; değerlendirme ekranında tekrar, oran / kararsız, sorunlar.
- **Adım 4:** sohbet adayından "Senaryo olarak kaydet" (mevcut kayıt özelliğine köprü; masraflı kayıt yöneticinin
  onayıyla başlar).
- **Otonomi kapısı girdisi:** ayrı saklama gerekmedi — son koşunun `passed/total` ve `unstable` değeri.
- **Testler:** arka uç 1929+ (birim, API, DB), ön yüz 183; e2e `agent-eval.spec.ts` (masaüstü) geçti, ekran görüntüsü
  kontrol edildi.
- **Adım 5 (sunucu):** Jira asistanında "Bağlı sistemden kaydet" ile 10 yazma senaryosu, `Tekrar: 3`.
