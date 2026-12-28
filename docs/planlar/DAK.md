# DAK — Değerlendirme yalnız ölçer: kod internete çıkmaz

**Durum: sürüm 1, TL onayladı (2026-12-28, "başla uygundur."; S1 önerildiği gibi: kayıtta tarayıcı kapalı). Kayıt `docs/denetim/2026-12-28-dak.md`. Tasarım kapısı bekliyor.** Dal `claude/iak`, main c99bc763. IAK'tan önce girer. Kaynak: `docs/denetim/2026-12-28-iak.md` §4 B.

## Sayfa 1 — TL için

**İstek:** "ayrı bulgu da sadece ölçme olsun yazma olmasın, bir kontrol edersin"

**Kontrol sonucu.** Değerlendirmede bağlı sistemlere yazma zaten gerçek yapılmıyor. Bulunan tek açık yol: "İnternete çıkabilir" açık asistanda yazılan kod, internete gerçekten bağlanıyor; bağlandığı yere veri de gönderebilir. Alt asistanın kodu da aynı.

**Ne değişecek**
- Değerlendirmede kod çalışır, ama internete çıkamaz. Asistan, alt asistan ve "Bağlı sistemden kaydet" için aynı.
- Değerlendir adımında şu uyarı görünür: **"Değerlendirmede kod internete çıkmaz; internetten veri isteyen sorular geçmeyebilir."**
- Web araması gerçek kalır; yazma değildir, kapatılırsa araştırma asistanı ölçülemez. Ekran söyler: **"Web aramaları gerçek yapılır ve aylık haktan düşer."**
- "Bağlı sistemden kaydet" gerçek sistemden okumayı sürdürür, işi budur. Ekran söyler: **"Okuma işlemleri gerçek sistemde çalışır."**

**Bilmen gereken.** Kodla internetten veri çeken soruların puanı düşer; yayın için en düşük puan şartı koyan kurumda bu asistanın yayını engellenebilir. Önceki koşularla karşılaştırma bu asistanlarda yanıltır.

**Kabul:** değerlendirmede ve kayıtta kodun açtığı ortam ağsız · portal sohbeti, API ve görevde internet bugünkü gibi · bağlı sisteme ve tarayıcıya gerçek yazma yok, testle korunuyor.
**Riskli alan:** güvenlik; kalite (puan değişir). **Kapsam dışı:** asistan önizlemesi.
**Adım → sahip:** agent-engineer (kapatma, testler) · frontend-engineer (uyarılar). **Risk:** düşük.

**Soru**
- **S1 — Kayıt sırasında asistan tarayıcıyla gerçek sayfa açabilsin mi?** Öneri: hayır, kapansın; sayfa adresiyle dışarıya veri taşınabilir. Bedeli: tarayıcı kullanan soruların yanıtı otomatik kaydedilemez, elle yazılır. Alternatif: açık kalsın, ekran uyarsın.

## Teknik ek

### Bugün (ölçüldü, c99bc763)

`ToolSetup.code_tools` (`tool_setup.py:123`) alan listesini yalnız `code_network` ayarına göre verir, kanala bakmaz. Sahte sandbox ile denedim (depo dışında); oturumun açıldığı alan listesi:

| Kanal | İzin listesi kipi | Açık internet kipi |
|---|---|---|
| Değerlendirme | `pypi.org` | `*` (engel listesi dışında her yer) |
| Kayıt | `pypi.org` | `*` |
| Önizleme | `pypi.org` | `*` |

- Alt asistan: güvenlik denedi, aynı. Alt görev ve plan adımı aynı kurulumdan geçer (okudum).
- Çıkış vekili şifreli tünelin içini görmez; "yalnız GET" sağlanamaz. Güvenilir çözüm ağı kapatmaktır.
- **Kayıt ekranda kullanılıyor** (`record-panel.tsx`, `case-editor.tsx` içinden); güvenlik görüşündeki "ön yüzde çağıran yer bulamadım" doğru değil. Uyarı bu yüzden gerekli.
- Kayıtta tarayıcının okuması gerçek, yazması kuru (güvenlik denedi).

### Kararlar

| Konu | Karar |
|---|---|
| Kodun ağı | Değerlendirme kanalında alan listesi boş verilir; kural `domain/policy.py`'deki öteki kanal kurallarının yanında. Boş liste iki internet kipinde de ağsızdır; araç açıklaması modele "Ağ yok" der |
| Kayıtta tarayıcı | S1: kayıt kipinde tarayıcı araçları verilmez |
| Yanlış sınıflanmış araç (yazan ama "okuma" görünen) | Normal koşuda dışarı çıkmaz. Kayıtta gerçekten çalışır; portal sohbetinde de onaysız çalışır. Sunucunun beyanından gelir, kod güvenilir biçimde ayıramaz. Kod değişmez, ekran uyarır; doğrusu bağlantıda aracın düzeltilmesi |
| Önizleme | Aynı açık doğrulandı, kapsam dışı; ayrı iş olarak önerilir |

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Kodun dışarı çıkmaması | vekilde yöntem süzme (tünel şifreli); kod aracını kapatma (ölçümü bozar); var olan ağsız oturum | Ağsız oturum: hazır mekanizma, tek koşul. Yama, bağımlılık, göç, ayar yok |

### Adımlar ve etki

| Adım | Sahip | Kapsam | Test |
|---|---|---|---|
| 1 | agent-engineer | kanal kuralı, `code_tools`, kayıtta tarayıcı (S1); docs/03, docs/07 | Kök, alt asistan, plan adımı ve kayıtta alan listesi boş, iki internet kipinde · portal, API ve görevde ağ sürüyor · değerlendirmede tarayıcı okuma / yazma ve yanlış sınıflanmış araç: 0 dış çağrı · bellek ve webhook kapalı |
| 2 | frontend-engineer | Değerlendir adımında kod ve web araması uyarısı; kayıt panelinde okuma cümlesi; `locales/en` | vitest: ayar açıkken / kapalıyken; alt asistanda açıkken |

- **Tüketici:** `code_tools` kök, alt asistan, alt görev ve plan adımından çağrılır; sözleşme ve şema değişmez. Kod uyarısı asistanda ya da doğrudan alt asistanında ayar açıksa çıkar; alt asistan bilgisi var olan asistan listesinden okunur.
- **ADR-053 eki (TL onayıyla, adım 1 ile):** "Değerlendirme kanalında (kayıt kipi dahil) `code_network` açık olsa da oturum ağsız açılır: değerlendirme yalnız ölçer (DAK)."
- **Doğrulama:** hedefli testler; tam koşu IAK Aşama 1 ile sonda, DAK ayrı çıkarsa kendi sonunda. E2E yok. Gerçek sandbox'ta denenmedi.
- **Dağıtım:** IAK adım 0b ile aynı sunucu güncellemesinde olması iyi olur; ölçüm tabanı bir kez kırılır. Sürüm notuna yazılır.
