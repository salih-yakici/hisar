# TL kararı: KV görsel doğrulaması sunucu provasına (2026-11-26)

Konu: plan KV › Doğrulama › "Görsel doğrulama: operatör konsolu "Ses" grubunda altı satır, etiketli (ekran görüntüsü;
adım 2)". Yerel yığın ve operatör girişi gerektirdiği için alınmadı (önceki teslimlerde de alınamamıştı:
`2026-11-25-tl-karar-son-gorsel.md`).

Soru (yönetici): sunucu provasına bırak (önerilen) · yerelde dene.

TL'nin sözü (aynen): "Sunucu provasına bırak (Önerilen)".

Yerine geçen kanıt: `frontend/src/lib/limits/labels.test.ts` "konuşmacı doğrulama kısıtlarının panel adı var (KV)";
`backend/tests/portal_api/api/test_ops_api.py` altı anahtar "voice" grubunda, ipucu etiketsiz, eşik tavanı 60, bayrak
tavanı 1 (adım 1b). Sunucu provasında TL konsolun "Ses" grubunda altı satırı ve `voice_speaker_check`'in 0 → 1
değiştirilebildiğini görür.

Kapsam: yalnızca KV teslimi.
