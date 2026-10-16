# KR — Koruma kuralları sessizce devre dışı kalmasın (LiteLLM geri çağrı sınırı)

**Durum: KR kapandı (2026-10-16; §7). Plan onayı (TL, 2026-10-16: "Evet, 1–5"; temizlik "Evet, sil").** Kaynak: UX1 §7 bulgusu. Boyut: S–M.
Çalışma biçimi (TL, 2026-10-15): adımlar durmadan, adım başı commit, sonunda tek rapor; sapmada sorulur.

## 1. Bulgu (2026-10-16)

- Koruma açık kurumda TCKN maskelenmedi: hem ajan yolunda hem doğrudan geçitte. Yanıt başlığı
  (`x-litellm-applied-guardrails`) iki koruyucuyu "uygulandı" gösterdi; geçidin deneme ucu (`/guardrails/apply_guardrail`)
  ikisi için 404 döndü.
- Neden: LiteLLM her koruyucuyu bir geri çağrı olarak kaydeder, üst sınır `MAX_CALLBACKS` = 100 (değişken
  `LITELLM_MAX_CALLBACKS`). Kurum başına 2 koruyucu (içerik filtresi, sağlama), koruma kapanınca ya da kurum askıya
  alınınca yalnızca bağ kalkıyor, koruyucu kalıyor; e2e kiracılarıyla 93 koruyucu birikti. Sınır dolunca yeni koruyucu
  belleğe yüklenmiyor (günlükte yalnızca uyarı), istek **korumasız geçiyor** (fail-open).
- Etki: ~45 kurumdan sonra korumayı açan her kurumun KVKK koruması fark edilmeden çalışmaz.

## 2. Karar (TL, 2026-10-16)

1. **Sınır yapılandırmadan:** `LITELLM_MAX_CALLBACKS` compose'ta `.env`'den (varsayılan 1000); bileşenin kendi ayarı.
2. **Sessiz geçiş kapanır:** kaydetmede her koruyucunun geçitte yüklü olduğu doğrulanır (`/guardrails/apply_guardrail`);
   değilse kaydetme `guardrail_not_loaded` (502) ile başarısız, tablo yazılmaz. **Koruma uzlaştırıcısı** (portal-api
   zamanlanmış işi, 10 dk; model uzlaştırıcısı emsali): istenen durum = etkin kurumların kayıtlı ayarları; eksik ya
   da yüklü olmayan koruyucu yeniden uygulanır; hâlâ yüklü değilse gösterge `hisar_guardrails_not_loaded` → alarm
   `GuardrailsNotLoaded`.
3. **Birikme önlenir:** koruyucu bağı kalkınca koruyucu ve politikası da silinir (geri çağrı serbest kalır).
   Uzlaştırıcı etkin olmayan (askıda, reddedilmiş) ya da veritabanında olmayan kurumların koruyucularını siler;
   kurum yeniden etkinleşince kayıtlı ayardan yeniden uygular.
4. **Tek seferlik temizlik:** uzlaştırıcının ilk koşusu askıdaki e2e kiracılarının koruyucularını siler (TL onayı);
   `acme-corparation-salih` ve `deneme-1884ab` etkin kaldıkça dokunulmaz. Ardından geçit yeniden başlatılır.
5. **Test:** birim (uzlaştırıcı, kaydetmede doğrulama, bağ kalkınca silme), alarm kural testi, e2e `guardrails`
   (Sohbet üzerinden) yeşil; canlı: koruyucu sayısı ve deneme ucu.

Kararı belli olanlar: yeni bağımlılık yok; ADR-019 yapısı (kurum başına koruyucu) korunur — ortak tek koruyucu
uzun vadeli seçenek olarak ADR'de not edilir; yama yok.

## 3. Adımlar

1. Port ve adaptör: `GuardrailGateway.apply` doğrular ve bağı kalkanı siler; `tenants()`, `missing()`, `remove()`.
2. Uzlaştırıcı + gösterge + alarm (kural testi) + zamanlanmış iş; ops CLI `guardrails-sync` (`make guardrails-sync`).
3. `LITELLM_MAX_CALLBACKS` (compose, `.env.example`); temizlik ve canlı doğrulama.
4. Kapanış: ADR-019 eki, docs/08 (izleme), docs/11 değil (kısıt değil), KR.md §7; e2e `guardrails`.

## 7. Adım kanıtları

- **Adım 1–3** (tek commit): adaptör (`missing`, `tenants`, `remove`; kapatılan koruyucu silinir; kaydetmede
  doğrulama), `GuardrailReconciler` (zamanlanmış iş, `make guardrails-sync`), gösterge ve `GuardrailsNotLoaded`
  (kural testi), `LITELLM_MAX_CALLBACKS`, hata kodu `guardrail_not_loaded` (docs/03, ön yüz iletisi).
- **Testler:** backend 1823 geçti (adaptör, API "yüklenmediyse kaydetme başarısız", uzlaştırıcı birim), ruff;
  `make alarm-test`; ön yüz vitest 172/172.
- **Temizlik (TL onayı):** ilk `guardrails-sync` 52 kurumun (askıdaki e2e) koruyucusunu sildi (93 → 2);
  `acme-corparation-salih`'in kayıtlı ayarı yok, dokunulmadı; `deneme-1884ab`'nin eksik sağlama koruyucusu geçit
  yeniden başlayınca (sınır 1000) yüklendi.
- **Canlı:** e2e `guardrails` (masaüstü, Sohbet'teki genel asistanla maskeleme + engel) iki kez geçti.
- **Kalan risk:** LiteLLM `input_callback` sızıntısı (silme başına 1; ADR-019 eki) — sınır ve alarm izler; üst
  projeye bildirilecek.
