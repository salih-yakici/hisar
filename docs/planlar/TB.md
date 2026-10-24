# Plan: TB — açık işler ve teknik borcun sıfırlanması

**Durum: onaylandı (TL, 2026-10-24: "bunları yapalım ve teknik borçları 0'layalım"; K-E maskeli metin, K-M kendi sunucumuz, K-S önerilenler, Grafana dokunulmaz).** Kaynak: TL (2026-10-24): "bunları yapalım ve teknik borçları 0'layalım" — 2026-10-24
yol haritası özetindeki dokuz açık iş + ANAYASA §15 / §17 / docs/09 açık maddeleri.

Kural: her aşama ayrı commit(ler), adım başı test; aşama sonunda rapor. Yeni bağımlılık ya da yığın değişikliği
(§8) yalnızca aşağıda adı geçen ve TL'nin onayladığı yerde.

## TB1 — Küçük ve görünür işler
1. **Yolsuz sahte dosya iddiası** (harness `harness.py` teslim denetimi): kod çalıştırma açık koşuda cevap Türkçe /
   İngilizce bir teslim iddia ediyor ("Excel dosyası:", "PDF'i hazırladım", "indirebilirsin" + uzantı) ve o koşuda
   teslim edilen dosya yoksa mevcut dürüst ileti yolu. Yanlış pozitif testleri ("Excel'e koyabilirsin" önerisi
   iddia değildir). `evals/harness` "sahte dosya" kategorisine örnekler. Açık öneri kartı kapanır.
2. **`pdf-rapor` skill'i** (`catalog/skills/pdf-rapor/`, `excel-raporu` deseni): `scripts/rapor.py` — DejaVu kaydı,
   başlık, tablo, grafik (matplotlib), varsayımlar; `girdi/` JSON ya da CSV'den. finans-raporu ve is-ozeti bu
   skill'i önerir. Sandbox imajında çalıştırılarak doğrulanır.
3. **Sihirbazda "Araç turu sınırı"** (Davranış adımı, 1–64, varsayılan 8; kod çalıştırma açılınca öneri 16).
   `MAX_TOOL_CALLS` 64, şema `le=64`; motor yeniden `min(asistan, kurum)` — kurum sınırı tavan. Mevcut asistanlarda
   kayıtlı 8 kalır; göçle değil, demo asistanında elle 16+ yapılır (sürüm notuyla). docs/11.
4. **`tasks-autonomy` e2e'si**: pilot eşikleri operatör aracı yerine Görev ayarları panelinden; görev ayrıntısında
   kademe 4 şart satırı yeni eşikle (hafıza notu kapanır).
5. **`make seed`** — TL kararı (2026-10-24): hedef kaldırılır, gerçek yerel akış belgelenir (docs/04 › Yerel demo
   kurumu: kayıt → `make tenant-approve` → `make eval-setup`); CLAUDE.md ve kurulum skill'i güncellenir.

## TB2 — Grafana: değişiklik yok (TL, 2026-10-24: "şimdiki gibi erişelim")
Tünelle erişim sürer. Yalnızca docs/08'e çerez notu: Grafana `Secure` çerezle çalışır; tünelde Chrome / Firefox ve
`http://localhost:3001`, karışırsa `localhost` site verisi silinir (yerel Grafana ile aynı adres).

## TB3 — Görev sonucunu e-postayla göndermek
Karar K-E (aşağıda). Öneri: görevde "Sonucu e-postayla gönder" seçeneği (varsayılan kapalı; kurum ayarı
`task_result_email` ile açılır). Cevap metni **koruma kurallarından geçmiş (maskeli)** hâliyle sahibine kurum SMTP'sinden
gider; ekler gitmez, bağlantı gider. Denetim kaydı; "içerik loglanmaz" kuralı değişmez (log değil, kullanıcının
kendi sonucu). ADR-073 eki.

## TB4 — Microsoft 365 (Outlook, Takvim) bağlantısı
Karar K-M. Öneri: açık kaynak `ms-365-mcp-server` (Softeria, MIT; Microsoft Graph: e-posta, takvim, OneDrive,
Teams) **kendi servisimiz** olarak Compose'da (sabit sürüm + özet), kurum ağında; kişisel hesap kipiyle (her
kullanıcı kendi Microsoft hesabıyla, Entra uygulaması — Bulutpark M365 yöneticisi açar). Katalog kartı
`kurum-ici` değil `bulut` (veri Microsoft'a gider), çıkış vekilinden. ADR (yeni) + §8 yığın tablosu satırı.
Mail.Send istenmez: yalnızca okuma ve taslak.

**Durum (TL, 2026-10-24): beklemede.** İndirme izni yok ("şimdilik bekle"). Kayıt altında:
- Sunucu: `@softeria/ms-365-mcp-server` (MIT), HTTP kipi (`--http`, uç `/mcp`), OAuth yetkilendirme kodu akışı
  (`/auth/*`, DCR açık) — bizim kişisel hesap kipimizle (ADR-072) uyumlu. Araçlar `--preset mail,calendar` +
  `--enabled-tools` ile gönderme hariç; sürüm en az 2 haftalık, sabit.
- Açık karar: dış adres — kullanıcının tarayıcısı Microsoft girişinden sonra sunucunun `/auth/*` adresine döner
  (seçenekler: `hisarapi.bulutpark.cloud/m365/…` yolu ya da yeni alt alan adı). TL: "şimdilik kayıt altına alalım".
- Entra uygulamasını Bulutpark M365 yöneticisi açar (Mail.Read, Mail.ReadWrite (taslak), Calendars.Read; Mail.Send
  yok); kurulum notu TB4 açılınca yazılır.

## TB5 — Teknik borç
1. **Eski koşu tabloları** (`assistant_runs`, `api_runs`; §15.25): göçle silinir, RLS/izin tanımları ve belgeler.
2. **Testler modül başına** (§15.20): `tests/modules/<modül>/` düzeni tamamlanır (harness, platform, conversations;
   portal_api / agent_service altındaki modül testleri taşınır), mimari test düzeni zorunlu kılar. Davranış değişmez.
3. **`__Host-` çerez öneki** (docs/09, 2. tur Y7): portal ve ops oturum / giriş çerezleri `__Host-` (Path=/, Domain
   yok, Secure). Geçişte herkes bir kez yeniden giriş yapar.
4. **`ensure_org`** (1. tur Ö2): var olan Keycloak organizasyonunu körce benimsemez — kurumun kaydındaki kimlikle
   eşleşmiyorsa hata; kurum kalıcı silinince organizasyon da silinir (AR silme yoluna eklenir).
5. **Süreç boşlukları** (§17.6, 7, 11) — karar K-S; §10'a taşınır, §17'den silinir. 6 için CI denetimi: commit
   mesajında `TL onayı:` satırı ve değişen dosyalar kapı kapsamındaysa zorunlu.
6. **docs/18 bilinen eksikler:** `.env` eskime (yeni değişkeni `make env-sync` ekler; `check-env` eksik adı da
   yakalar), `realm-hisar.json`'daki eski `hisar-grafana` istemcisi ve `platform-operator` rolü (realm dosyasından
   kaldırılır), yerel yedek şifresi (`BACKUP_PASSPHRASE` yerelde de zorunlu ya da belgede kabul), `owui_*` artıkları
   (yerel temizlik notu).
7. **Kapanış:** §15.20, 25 kapanır; §15.26 (pazaryeri) borç değil, §16 tetikleyicisine taşınır; M1 K6 (`noexec`)
   gVisor altında kabul edilen risk olarak ADR-065'e yazılır; docs/09 açık güvenlik tablosu boşalır.

## TB6 — AK aşama 2 sunucuda (kod yok)
TL'nin çalıştıracağı komut listesi (koruyucu modelin sunucuda açılması, `eval-guard`, alarm), çıktıyla birlikte
AK.md kapanır.

## Kararlar (TL)
- **K-E (görev sonucu e-posta):** öneri yukarıdaki (maskeli metin, varsayılan kapalı). Alternatif: yalnızca bağlantı
  kalır; ajan bağlı e-posta aracıyla onaylı gönderir.
- **K-M (Microsoft 365):** öneri kendi barındırdığımız açık kaynak sunucu. Alternatif: Zapier kartıyla yetinmek.
- **K-S (süreç):** öneri — 6: CI'da `TL onayı:` satırı denetimi; 7: acil = üretim kesintisi, önce düzeltilir, 24 saat
  içinde plan + kapı sonradan; 11: anayasa değişikliği TL onaylı commit'le yürürlüğe girer, denetmen UYGUN DEĞİL
  derse geri alma commit'i.
- **Grafana adresi:** öneri `hisarops` altında `/grafana` (DNS gerekmez).

## Sıra ve doğrulama
TB1 → TB5 → TB3 → TB4 (TB2 yalnızca belge notu) (TB6 TL'de, paralel). Her adımda birim + API testleri, ruff, tsc, eslint, prettier,
vitest; değişen ekranlar ve akışlar için e2e (iki boyut); göçlerde DB testleri; sunucu adımları komut listesiyle.
