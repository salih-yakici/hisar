# Anayasa incelemesi — DZ2 adım 4b, ikinci tur (8062a59d)

Tarih: 2026-11-23

PLAN SÜRÜMÜ: `docs/planlar/DZ2.md` @ eb95ddf1edb20dac8f5834d4b0c63055e12dea16 (tasarım kapısı UYGUN: `docs/denetim/2026-11-23-dz2-v5-tasarim.md`)

İncelenen commit: `8062a59d8fcd7f0fcd6520c117fb07b66167ef88`.
- Değişen dosyalar: `docs/ANAYASA.md`, `docs/adr/README.md` (ADR-094 ek 3). İzin kaydı `docs/denetim/2026-11-23-dz2-izin.md` → `docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md` olarak yeniden adlandırıldı.
- İletideki onay satırı: `TL onayı: 2026-11-23 — "Hatalı dosyalar tabanda" · "DZ4 adım 10'a ekle" · "Daralt" · "İzin listesine al"`.
- Önceki tur: `63641799`, ŞARTLI UYGUN (`docs/denetim/2026-11-23-dz2-4b-anayasa-incelemesi.md`, kayıt `f049e21e`).
- `git log 63641799..8062a59d` aralığında DZ2 planına dokunan commit yok. Aradaki commit `546ee33d` (DZ5 sürüm 10).
- Metni `git show 8062a59d` ile kendim okudum.

KARAR: **UYGUN**

ÖZET: Önceki turun beş şartının beşi de karşılanmış, öneri de işlenmiş. Ek 2'deki geçersiz kalan S5 satırı silinmemiş, yerinde işaretlenmiş ve ek 3'te düzeltilmiş (ADR dosyasının kuralına uygun). §1.1 izni artık yalnızca onaylı tanımda da kaynakta da olmayan S12 girdilerini kapsıyor. Kaldırma koşulu, TL onaylı DZ5 planında yazılı bir işe bağlı. DZ2 adım 5 ve 7b başlayabilir.

## Şartların durumu

1. **S5 playground (önceki bulgu 1): karşılandı.**
   - Girdi kalıcı izin listesine taşınmış. Dayanağı kaynak tanımdaki "`side-panel` ve izinli playground" ifadesi; "Yama değildir, çünkü …" gerekçesi ek 3'te.
   - Girdi §15.34'ten ve izin kaydından çıkmış.
   - S5 tavanı (1 → 3) ek 3'te; §4.2 › İzin listesi kuralının istediği ADR eki + TL onayı yolu kullanılmış. TL onayı: "İzin listesine al".
   - Ek 2'deki çelişkili kaldırma koşulu ("DZ5 adım 3 `side-panel`'e taşır") ek 3'le geçersiz sayılmış.
   - Geri dönüş koşulu tutarlı: kaynak tanım değişirse ya da `SidePanel` tetikleyicili kip kazanırsa girdi silinir.
   - §15.34'teki "onaylı tanımda (DZ2 sürüm 3 C2) olmayan girdiler" ifadesi doğru.

2. **Kaldırma koşulu (önceki bulgu 2): karşılandı.**
   - DZ5 `546ee33d` adım 11'e "DZ2 izin listesi girdilerinin kaldırılması" maddesi eklenmiş. Kanıt: `git show 546ee33d:docs/planlar/DZ5.md` satır 349–353; commit'te TL onay satırı var.
   - §15.34 ve izin kaydı bu maddeye atıf veriyor. Tarih (en geç 2027-01-31) korunmuş.

3. **§4.2 S11 (önceki bulgu 3): karşılandı.**
   - Tablo ek 2'deki tanıma çekilmiş: "en fazla / en çok / en az <sayı>" yasak, `.max(<sayı>)` taban listeli.
   - `.min(<sayı>)` kalkmış.

4. **§15.32 (önceki bulgu 4): karşılandı.**
   - Sahipsiz tabanlar DZ4 adım 10'a bağlanmış (sürüm 12 @ `b0b65134`). Kalemler DZ4 satır 571–589 ile eşleşiyor: N818 10, tests N801 2, infra N806 6 + N803 1, BLE001 6 / 3 / 1, `evals/` 18, `infra/` 43, tests C901 2 / PLR0915 1.
   - Planı olmayan tek kalem `infra/` E501 16 + E741 1. Kodda ölçtüm (`git grep "DZ2 taban" -- infra`): E501 16, E741 1. B006 / B904 için taban girdisi yok, metin doğru.

5. **İzin kaydının adı (önceki bulgu 5): karşılandı.**
   - Yeni ad `docs/denetim/README.md` satır 20'deki `<tarih>-yama-izni-<konu>.md` biçimine uyuyor.
   - §15.34, ADR-094 ek 2 ve kaydın içindeki atıflar güncellenmiş; eski ad kayıtta yazılı. Kodda henüz `YAMA(TL izni: …)` işareti yok (7b ile konacak), bu yüzden yeniden adlandırmanın maliyeti olmadı.

**Öneri (işlendi):** §4.2'deki pyright satırı artık şöyle: "tek CI kapısı `tests/test_type_checking.py` (pyright `--outputjson`, `pyright_errors.json` ile tam eşitlik; pyright çıkış kodu 2–4'te kırmızı)". Bu, §8 satırındaki "tek CI adımı" ve §15 girişiyle tutarlı. pyright çıkış kodlarının anlamları `docs/command-line.md`'den doğrulandı.

## BULGULAR

Yok.

## ÖNERİLER (karar etkilemez)

- **§15.34 ve izin kaydındaki plan atfı:** İkisi de `docs/planlar/DZ5.md` "sürüm 10 @ `546ee33d`" diyor. O sürüm ŞARTLI UYGUN aldı (`docs/denetim/2026-11-23-dz5-v10-tasarim.md`) ve içinde yanlış bir yol var: `features/voice/components/voice-charts.tsx`; gerçek yol `features/analytics/…`. Yol, sürüm 11'de (`6ee2a318`) düzeltildi; sürüm 11 tasarım kapısını bekliyor.
  - Anayasa doğru yolu kendisi yazdığı için karar etkilenmiyor.
  - Sürüm 11 UYGUN aldığında atfın "DZ5 adım 11 (sürüm 10+)" ya da UYGUN sürümün SHA'sı olarak güncellenmesi, okuyanı yanlış yollu sürüme göndermez.
- **Ek 2'deki başlık:** "§1.1 yazılı izin kalemleri (kaynakta olmayan genişletmeler …)" başlığı S5 satırı işaretli hâliyle duruyor. Ek 3 bunu açıklıyor; değişiklik gerekmez.

## Kaynaklar

- `git show 8062a59d`; `git log --oneline 63641799..8062a59d`; `git show 546ee33d:docs/planlar/DZ5.md` (satır 19–20, 349–353); `git diff 546ee33d 6ee2a318 -- docs/planlar/DZ5.md`
- `docs/denetim/2026-11-23-dz2-4b-anayasa-incelemesi.md` (önceki tur); `docs/denetim/2026-11-23-dz5-v10-tasarim.md`
- `docs/denetim/2026-11-22-duzenli-kod-standardi-onyuz.md`, S5 satırı ("`side-panel` ve izinli playground")
- `docs/planlar/DZ4.md` satır 571–589 (sürüm 12 @ `b0b65134`); `git grep "DZ2 taban" -- infra` (E501 16, E741 1)
- `docs/denetim/README.md` satır 20
- https://github.com/microsoft/pyright/blob/main/docs/command-line.md (`--outputjson`, çıkış kodları 0–4)
