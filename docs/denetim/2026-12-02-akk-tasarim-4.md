PLAN SÜRÜMÜ: `77fb6c4eeedf0587f9a0bb43d605e803b1aa98fd` — `docs/planlar/AKK.md` (sürüm 4)
KARAR: UYGUN
ÖZET: 3. tur kaydının (`docs/denetim/2026-12-02-akk-tasarim-3.md`) iki bulgusu ve önerisi plana işlenmiş. `git diff aba01b05 77fb6c4e -- docs/planlar/AKK.md` farkı yalnızca bu düzeltmelerden, durum satırından ve şart tablosundan oluşuyor; kapsam genişlemedi. Önceki turların şartları da yerinde duruyor.

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-12-02-akk-tasarim-3.md`):

| Şart | Durum | Kanıt |
|---|---|---|
| 1. Geçit adresi yanlış ayardan alınıyordu (`litellm_admin()`, litellm-admin kapısı) | karşılandı | Bağlama artık `httpx.AsyncClient(base_url=s.litellm_base_url, …)` kuruyor; aynı değişiklik dört yerde: Bugün, hazır çözüm satırı, etki haritası 5b satırı, adım 5b dosya listesi. Gerekçe olarak ADR-009 ve kapının müşteri anahtarını yalnızca MCP yolunda geçirdiği (`apps/litellm_admin/main.py:66–73`) yazılmış. Atıfları kendim doğruladım: `hisar_core/config.py:101` `litellm_base_url`; `infra/compose.yml:536` portal-api `LITELLM_BASE_URL: http://litellm:4000`; `:590` `llm` ağı; emsaller agent-service `main.py:53` ve `runs_worker.py:68`. Planda `litellm_admin()` ve `apps/shared/config.py` yalnızca tarihçe satırında (şart tablosu :427) ve kapının açıklamasında (:88) geçiyor; uygulama talimatında geçmiyor (`git show 77fb6c4e:docs/planlar/AKK.md \| grep -n "litellm_admin\|shared/config"`). |
| 2. `const _: never` kalıbı kapılardan geçmeyebilir (DÜŞÜK) | karşılandı | Tasarım §2 ve etki haritasının `RunEventOut` satırı artık kalıbı değil amacı yazıyor: "derleme anında kesin karşılıklılık denetimi", örnek olarak `e.k satisfies never`. Kesin biçimi `tsc -b` ve lint kapıları içinde frontend-engineer seçecek. Planda `const _` kalmadı. |
| Öneri: 5a için teslimde taşıma kanıtı | işlendi | Adım 5a notu: `git diff --color-moved=dimmed-zebra` ile gösterilecekler yazılı: taşınan gövde değişmemiş, `finally` bloğu ve kapatma sırası korunmuş (`engine.dispose()` en sonda), `by_org_alias` bulunamadığında `None` dönüşü aynı. |

ÖNERİLER (karar etkilemez):
- Teslim kapısında 5a commit'i yukarıdaki nota göre ölçülecek. `eval-mode` ilk kez sunucuda koşulduğunda gerçek geçide giden `/key/info` yolunun 200 döndüğü TL'nin ölçüm notuna eklenebilir; birim testler sahte doğrulayıcıyla koştuğu için bu yolu sınamıyor.

Koşulan ölçümler: `git log -1 77fb6c4e` (TL onayı satırı mevcut); `git diff aba01b05 77fb6c4e --stat` (plan ve 3. tur kaydı); `git diff aba01b05 77fb6c4e -- docs/planlar/AKK.md`; plan metninde kalan atıflar için grep; compose satır numaraları 536 ve 590 portal-api bloğunda doğrulandı. Kod yazılmadı, git durumu değişmedi.

İlgili dosyalar:
/Users/salihyakici/Documents/hisar/docs/planlar/AKK.md
/Users/salihyakici/Documents/hisar/docs/denetim/2026-12-02-akk-tasarim-3.md
/Users/salihyakici/Documents/hisar/backend/hisar_core/config.py
/Users/salihyakici/Documents/hisar/infra/compose.yml
/Users/salihyakici/Documents/hisar/backend/apps/litellm_admin/main.py
