# TL kararı — GS 3b: Traefik izin listesi testi

Tarih: 2026-11-27

Bağlam: adım 3 commit'inden (bb2719bc) beri `backend/tests/test_proxy_allowlist.py::test_voice_face_exposes_only_the_public_speech_api`
kırmızıydı (voice-service'in her `/v1` yolu Traefik'te açık olmalı; görüşme sonucu yolları henüz yoktu; yöneticinin hedefli
setinde değildi). 3b'de test `PathRegexp` desenini okuyacak ve kapalı kalacak yolları sabitleyecek biçimde güncellendi
(security eki `docs/denetim/2026-11-27-gs-security-veto-2.md` DÜŞÜK önerisi). Dosyanın sahibi test-engineer; plan dosya
listesinde yok.

TL'ye soru: "… 3b'yi bu testle birlikte commit edeyim mi?" (seçenekler: "TL istisnasıyla commit (Önerilen)", "Önce göster")

TL'nin sözü (aynen): "TL istisnasıyla commit (Önerilen)"

Karar: test değişikliği 3b commit'ine `TL istisnası:` satırıyla girer (sahip test-engineer, yönetici yazdı).
