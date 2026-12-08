PLAN SÜRÜMÜ: `2e7a49a97ba913b58d0468234a076d959d77eac2` — `docs/planlar/SAS.md` (sürüm 2) — teslim kapısı, aralık 7af3c9f9..ce00fcfd
KARAR: ŞARTLI UYGUN
ÖZET: Kod planlanan kapsamı yapıyor; iki teslim notu karşılanmış, kapılar yeşil, taşıma commit'leri davranışsız. Push'u iki şart bekliyor:
- Kart yüksekliği kabul ölçütü, uyarı satırlı kartlarda tutmuyor. Ölçütü yönetici kaydı yorumlayarak "karşılanmış" saymış; bu yetki yöneticide değil.
- Plan metninden sapan üç commit'in iletisinde `Yönetici kararı:` satırı yok.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10; team-workflow › Uygulamada çıkan değişiklik, ADR-102 madde 2: "kabul ölçütünü gevşetme … hiçbir türe girmez"; plan SAS.md:82–83] Kart yüksekliği.
   - Kayıt docs/denetim/2026-12-08-yonetici-karar-SAS-inceleme.md madde 4: uyarı satırlı kartın satırı 200 px (%58). Kayıt yine de "Kabul ölçütü sıradan kart üzerinden karşılanmış sayılır" diyor.
   - Plandaki ölçüt: "1440 px'te kart yüksekliği bugünkünün yarısı ya da altı (önce / sonra ekran görüntüsünde)".
   - Kanıt: scratchpad/sas-ekran/once-liste-1440.png'de kart satırları ≈345 px. sonra-liste-1440.png'de 1. satır ≈198 px. Bu satırda dört karttan üçü duruyor (İK asistanı: uyarı + grup kısıtı iki satıra kırılıyor), oran %57. Yalnızca 2. satır ≈162 px (%47).
   - Ölçütün hangi karta uygulanacağına yönetici karar veremez.
   - Düzeltme (biri yeterli):
     - (a) Kodda uyarı ve grup kısıtı olan kart da ≤ 173 px olur, ölçüm sonra görüntüsüyle raporlanır.
     - (b) TL'ye tek soru (ADR-102 madde 2 B, ölçüm ayrıntısı). Kayıt `docs/denetim/<tarih>-tl-karar-SAS-kart-yuksekligi.md`, TL'nin sözüyle.
2. [team-workflow › Kayıt ve trailer "Yönetici kararı"; ADR-102 madde 2 (A); teslim kapısı madde 10] Commit 6119e606, ace50148 ve 7b01eda2 plan metninden sapıyor:
   - 6119e606: plan dışı dosya wizard-values.ts;
   - ace50148: `status` prop'u → `summary`;
   - 7b01eda2: kart yerleşimi.
   - Kanıt: üç iletide de "yönetici kararı bekliyor" yazıyor, `Yönetici kararı: docs/denetim/…` satırı yok. Kayıt sonradan ce00fcfd'de eklendi; yalnızca 2d7b6c0b'de satır var.
   - Düzeltme (biri yeterli):
     - Push edilmemiş bu üç commit'in iletisine `Yönetici kararı: docs/denetim/2026-12-08-yonetici-karar-SAS-inceleme.md` satırı eklenir. Ağaçlar değişmez; `git diff <eski> <yeni>` boş olmalı. Ardından `tl_approval.py` tek başına koşulur.
     - Ya da TL bu sırayı yazılı olarak kabul eder.
3. [ANAYASA §10 › Kayıt; docs/denetim/README.md:7 "denetmen çıktısı değiştirilmeden"] docs/denetim/2026-12-08-sas-tasarim.md (7af3c9f9) metni değiştirilerek yazılmış.
   - Kanıt: başa iki satır eklenmiş ("# Denetim — …", "Tarih: …"). `PLAN SÜRÜMÜ` satırına "(sürüm 2; 0dcf40c3'te …)" eki girmiş. ÖZET yeniden yazılmış; "Doğrulananlar" ve BULGULAR kısaltılmış.
   - Karar, SHA ve iki teslim notunun anlamı korunmuş; `tl_approval.py` geçiyor.
   - Kayıt değiştirilemez (§12). Düzeltme: sapma TL'ye raporlanır; bu teslim kaydı ve sonrakiler aynen yazılır.

Şartların durumu (önceki kayıt varsa) — tasarım kaydının TESLİM NOTLARI:
- Not 1 (yayın kuralları tazeleme hook'ta, rotada useQueryClient yok) → karşılandı. Kanıt:
  - features/assistants/hooks/use-assistants.ts'de `useRefreshPublishCheck(id)` var: `useCallback` içinde `invalidateQueries({ queryKey: assistantKeys.publishCheck(id) })`.
  - assistant-page.tsx:36 hook'u erken dönüşlerden önce çağırıyor; :115'te `onRunsSettled={refreshPublishCheck}`.
  - Rotada `@tanstack/react-query` içe aktarımı ve rota bağlamı kullanımı yok.
  - eec25ec3 iletisinde `Tüketici:` satırı var.
- Not 2 (docs/07:555) → karşılandı. Kanıt: docs/07-ajan-katmani.md:555 artık "asistan formunun "Değerlendir" adımında koşar" diyor; değişiklik eec25ec3'te, `Tüketici:` satırıyla.

Ölçüm (kendim koştum, wt-sas @ ce00fcfd):
- `npx tsc -b --noEmit` → 0.
- `npx vitest run src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts src/enum-maps.test.ts src/features/assistants src/features/evaluations src/routes` → 0; 46 dosya / 251 test geçti, bekleyen (todo) yok.
- `npx eslint src/features/assistants src/features/evaluations src/routes/_app` → 0.
- `npx prettier --check src e2e` → 0.
- `python3 .github/scripts/tl_approval.py 74d22905 HEAD` → 0 ("14 commit denetlendi, 0 sorunlu").
- Plan, onay SHA'sından beri değişmemiş: `git diff 2e7a49a9 HEAD -- docs/planlar/SAS.md` boş.
- Taban dosyaları değişmemiş: diff --stat'ta `frontend/src/baselines` yok.
- Tam takımın kendisini (vitest 759 test, vite build, gen:types) koşmadım; o sonuçlar yöneticinin raporundan.

Kapsam ve yapı (doğrulandı):
- Taşıma commit'leri davranışsız. 6f885336, c07c20a7, 6119e606 ve b37c8793'te taşınmayan satırlar yalnızca içe aktarma, bileşen kabuğu ve prop adlandırması. c07c20a7'de `filter(Boolean)` aynı süzmeyi tipli yüklemle yapıyor.
- Tüm dosyalar 400 satırın altında (assistant-wizard.tsx 358).
- Özellikler arası içe aktarma yok. `PublishChecks` ve `usePublishCheck` tekrar kullanılmış; ikinci kopya yok.
- Davranış adımı açıkta Model, Çıktı biçimi ve Talimat; altında iki kat ve Kişisel veri koruması (sonra-davranis-1440.png).
- Değerlendir adımında yayın kuralları kutusu ve panel var (sonra-adim-evaluate-1440.png).
- Kartta en çok iki görünür rozet var (`AssistantBadge` + `StatusBadge`).
- Sahiplik doğru: e2e yalnızca 91bb4ad9'da (test-engineer); geri kalan yollar frontend-engineer'da. Yeni bağımlılık ve şema değişikliği yok.
- Eskimiş başvuru kalmamış: `git grep` ile "⑤ Koruma", "Değerlendir sekmesi" ve "son adımında "Değerlendir"" bulunmuyor.

TESLİM NOTLARI: — (karar UYGUN değil)

ÖNERİLER (karar etkilemez):
- 2d7b6c0b'deki `CapabilitySection` düzeltmesi Davranış katlarıyla birlikte Yetenekler gruplarını da etkiliyor (Araçlar, mcp-picker, delegates-card). Hata düzelince kat açık kalıyor; hata varken kullanıcı katı kapatabiliyor. Planın etki haritası bu tüketiciler için "değişmez" diyordu. Commit iletisi bunu söylüyor, yönetici kaydının 5. maddesi yalnızca "kat" diyor. TL'ye verilecek tabloda bu etkinin açıkça yazılması önerilir.
- `useRefreshPublishCheck`, rotadaki `assistantId` parametresini kullanıyor; `usePublishCheck` ise `assistant.id`'yi. Bağlantıların hepsi kimlikle kurulduğu için ikisi aynı değer. İleride adreste kısa ad kullanılırsa anahtar ayrışır; `current.id` ile hizalamak daha sağlam olur.
