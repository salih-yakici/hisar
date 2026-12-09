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
