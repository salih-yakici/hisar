PLAN SÜRÜMÜ: `ff43fdfcda7e71211d9b1267c404f05f796af8f7` — `.claude/agents/public-api-engineer.md` (rol dosyası değişikliği, §10 › Kapsam; taban `488097e2^` = `ff43fdfc^`)
KARAR: UYGUN
ÖZET: Tek satırlık bir örnek metni değişiyor: rol dosyasındaki örnek `curl` istemcisinde ortam değişkeni `$HISAR_API_KEY` yerine `$FABREON_API_KEY` oldu. Hiçbir kapı daralmıyor, muafiyet ya da yoruma açık ifade eklenmiyor. Değişiklik ADR-090 ek 3 ve MH K5 ile tutarlı. Commit iletisinde TL onayı satırı var.

BULGULAR (önem sırasıyla): yok.

İnceleme maddeleri (ölçüldü):
1. **Kapı atlatma yolu:** yok. Diff tek satır (`.claude/agents/public-api-engineer.md:132`), yalnızca örnekteki ortam değişkeninin adı değişiyor. Kural metni, onay, sahiplik ve dış sözleşme maddeleri aynı.
2. **Çelişki:**
   - **ANAYASA, CLAUDE.md, öteki rol dosyaları:** çelişki yok. `git grep -n "HISAR_API_KEY\|API_KEY" -- .claude CLAUDE.md docs/ANAYASA.md` yalnızca bu satırı ve ilgisiz `VLLM_API_KEY` geçişlerini buluyor (`devops.md:151`, `security.md:116`).
   - **ADR-090 ek 3:** "görünen metinlerde Hisar → Fabreon (… örnekler …)" diyor. Değişmeyen teknik adlar olarak `X-Hisar-*` başlıklarını, `Hisar.mount`'u ve sınıf / paket / realm kimliklerini sayıyor; müşteri örneğindeki ortam değişkeni bu listede değil. Değişiklik bu ekle uyumlu.
   - **Geçici fark:** örneğin dayandığı docs/03 › Genel ses API'si (docs/03:1722) hâlâ `$HISAR_API_KEY` yazıyor. Fark, UYGUN alan MH planının (`68aafbbb`) adım 8'inde (public-api-engineer) kapanır. Teslim kapısında `git grep -n "HISAR_API_KEY" -- docs/03-api-sozlesmesi.md` boş olmalı.
3. **§8 tablosu:** etkilenmiyor (teknoloji ya da bağımlılık değişikliği yok).
4. **Yeni yetenek iddiası:** yok.
5. **ADR:** ayrı ADR gerekmiyor. Değişiklik ADR-090 ek 3'ün kapsamında, yeni karar değil, var olan kararın bir örneğe uygulanması.
6. **§17:** etkilenen açık konu yok.

Onay kanıtı: İletide `TL onayı: 2026-12-08 — "FABREON_API_KEY (Önerilen)"` satırı var. Yönetici, TL'nin önce kendisinin `$API_KEY` yazdığını, sonra bu seçeneği seçtiğini bildirdi; son seçimle commit içeriği aynı. Commit yalnızca `.claude` yoluna dokunuyor, bu yüzden `Denetim:` satırı aranmaz.

TESLİM NOTLARI: yok (MH teslim kapısında docs/03:1722'nin adım 8 ile güncellendiği ayrıca doğrulanır).

ÖNERİLER (karar etkilemez):
- Commit tasarım kaydından (`488097e2`) önce atılmış. Rol dosyasında önce değişiklik, sonra inceleme sırası §10 › Kapsam'ın "TL onayı + denetmen incelemesi" şartını sonradan karşılıyor. Bundan sonra `.claude` commit'leri incelemeden sonra atılsın ya da inceleme aynı tura bağlansın.
