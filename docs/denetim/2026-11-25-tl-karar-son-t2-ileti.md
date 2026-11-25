# TL kararı — SON T2 commit iletisindeki `TL istisnası:` satırının düzeltmesi teslim notunda (2026-11-25)

Bağlam: reviewer (T2 hat sonu, ORTA) — 4f898c91 iletisindeki ilk satır
`TL istisnası: docs/denetim/2026-11-25-tl-karar-son-t2.md (T2 dosya listesi büyür)` ADR-098 ek 5 madde 4 biçiminde değil;
tarih, TL'nin sözü, yol ve sahip yok. İzin kayıtla ve danışmayla mevcut; eksik yalnızca ileti biçimi.

Soru (yönetici, aynen): "SON T2'de (4f898c91) ilk 'TL istisnası:' satırı kurala uygun biçimde yazılmamış. Satırda tarih,
sizin sözünüz ve dokunulan iki dosya yok. Bu iki dosya platform-engineer'a ait: test_platform_records.py ve
test_settings.py. İzin aslında var (kayıt ve danışma tamam); sorun yalnızca iletinin biçimi. Reviewer bunu ORTA buldu.
Ne yapalım?"

TL cevabı (aynen): "Teslim notuna yaz (Önerilen)"

Seçeneğin metni: "Geçmiş yeniden yazılmaz. Doğru iki satırı docs/denetim'deki bir ek kayda yazarım; teslim kapısı
sahiplik sayımını o kayıttan yapar. Hızlı, ajanların çalışması bozulmaz."

4f898c91 için geçerli satırlar (teslim kapısı sahiplik sayımı bunları esas alır):

```
TL istisnası: 2026-11-25 — "Sabitleri bağla (Önerilen)" — backend/tests/contracts/platform/test_platform_records.py (sahip: platform-engineer, danışıldı; kayıt docs/denetim/2026-11-25-tl-karar-son-t2.md)
TL istisnası: 2026-11-25 — "Sabitleri bağla (Önerilen)" — backend/tests/contracts/studio/test_settings.py (sahip: platform-engineer, danışıldı; kayıt docs/denetim/2026-11-25-tl-karar-son-t2.md)
TL istisnası: 2026-11-25 — "Add support.py, approvals later (Recommended)" — backend/tests/contracts/conversations/support.py (sahip: platform-engineer, danışıldı; kayıt docs/denetim/2026-11-25-tl-karar-son-t2-support.md)
```
