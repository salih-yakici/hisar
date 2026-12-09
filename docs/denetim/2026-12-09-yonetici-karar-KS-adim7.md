# Yönetici kararı — KS adım 7: uygulama ayrıntıları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); ajan commit'ten önce durdu, kayıt commit'ten önce.

1. **Plan dosya listesi dışı, tasarım içi dosyalar** kabul: `modules/guard/services/{gateway,rules}.py`
   (`gateway.py` 310 satır, 400 sınırının altında), `domain/{messages,wire}.py`, `contract/snapshot.py`,
   `adapters/http_transport.py`; `ports.py`'de `GuardCheckUnit` / `GuardCheckScope` ayrımı (guard-service'in studio ve
   denetim kaydı yetkisi yok); sözleşmede `GuardServiceUnavailableError`, `GUARD_TOKEN_AUDIENCE` /
   `GUARD_TOKEN_SIGNERS`. `guard_service_unavailable` hata kodu adım 11'de (ön yüz satırıyla).
2. **`/internal/check`:** kurum gövdeden, yalnızca portal-api çağırabilir, kaynak yalnızca `try` (plan belirtmiyordu;
   en dar seçenek).
3. **Yargıç anahtarı yer tutucusu** (`judge_key_unavailable`) adım 10'daki `CallKeys.judge_key`'e kadar; model adım
   10'daki ops ucu olmadan seçilemediği için arada yargıç çağrılmaz.
4. **Risk 4 akışsız cevabın noktalamasız son parçası için de geçerli** (servis akışlı / akışsız ayrımını göremez);
   docs/05'te yazılı.
5. **Harness testi** `tests/modules/harness/test_guard_streamed_tool_block.py` platform-engineer tarafından yazıldı
   (agent-engineer dizini; "testi değişikliği yapan yazar" kuralı). Kabul; adım 13a'da agent-engineer gözden geçirir.
6. **`/internal/rules` silinmiş profilde:** plan metni 404 diyordu; geçit ise silinmiş / tanınmayan profilde kurum
   varsayılanına düşüyor. Tutarlılık ve güvenli yön için `/internal/rules` de kurum varsayılanına düşer (404 yalnızca
   başka kurumun profili için kalır — sızıntı yok). Böylece adım 13a'da yarış durumunda maske atlanmaz.
7. **Bekletme uzunluğu düzeltmesi** (maskeli metinden hesaplanır; canlı denemede bulundu) kabul.
8. **Müşteri kullanımı cümlesi** (teslim notu 1) yazılmadı: ölçülmedi; "ölç ya da çıkar" seçeneğinin "çıkar" dalı.

## Ek — güvenlik danışması (2026-12-09, veto: akış durumu anahtarı)

9. **Y1 (YÜKSEK, veto):** akış durumu anahtarı `guard:stream:<litellm_call_id>` istemcinin ayarlayabildiği
   `x-litellm-call-id`'den kuruluyor; kurum yok. Karar: anahtar `guard:stream:<tenant_id>:<user_api_key_hash>:<call_id>`
   olur (LiteLLM'in kendi `_scoped_store_key` emsali) ve duruma yargılanmış önekin özeti yazılır; gelen metin aynı
   önekle başlamıyorsa durum sıfırlanır. Tür (A): plan anahtar biçimini uygulama ayrıntısı olarak yazıyor; davranış,
   kabul ölçütü ve test seviyesi değişmez, düzeltme güvenli yönde. Plan / docs/05 anahtar cümlesi bu adımın belge
   güncellemesinde yeni biçimle yazılır. Testler: aynı çağrı kimliğiyle ikinci istek yeniden yargılanır; başka kurumun
   aynı kimliği ayrı durum kullanır. Teslim kapısında denetmene raporlanır.
10. **Y2 (ORTA, doğrulanacak):** istemcinin gövdedeki `litellm_metadata.user_api_key_team_id` alanı 1.103.4'te
    `/chat/completions` ve `/v1/completions` yollarında siliniyor mu — commit'ten önce canlı denemeyle doğrulanır.
    Silinmiyorsa iş durur, seçenek TL'ye gider (yama yok).
11. **D1:** `/internal/rules` profil ve anlamsal bilgisini imzalı belirteç iddialarından okur (sorgu parametresi
    yok). **D2:** `guard.no_tenant` logunda `key_alias` yerine kısaltılmış `key_hash`.

## Ek 2 — uygulama sonucu (commit 1cc9c255, 4ea1954b)

12. Madde 6'daki "404 yalnızca başka kurumun profili" ayrımı yapılamadı: RLS ve kiracı süzgeci altında başka kurumun
    profili silinmiş profilden ayırt edilemiyor; ikisi de kurum varsayılanına düşer. Başka kurumun kuralı hiç dönmez
    (test). Profil imzalı belirteçten geldiği için durum yalnızca harness hatasında oluşur. Kabul (güvenli yön).
13. Y2 canlı doğrulandı (yerel 1.103.4): istemcinin `litellm_metadata` / `metadata` içindeki `user_api_key_*` alanları
    guard-service'e geçmiyor (`litellm_pre_call_utils.py` önekten siliyor). Sınır: denemede ana anahtar; kaynağa göre
    anahtar türünden bağımsız.
14. Plan metnindeki `guard:stream:<litellm_call_id>` cümlesi eski kaldı (karar düşmesin diye plan değişmez); geçerli
    biçim docs/05'te.
