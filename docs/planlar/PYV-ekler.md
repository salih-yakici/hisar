# PYV ekleri — harfiyen metinler (plan `docs/planlar/PYV.md` sürüm 1)

Taslaktır. Yürürlük TL onaylı commit'le olur (§10, anayasa değişikliği incelemesi). ADR-109 madde 1'in metni
değiştirilmez; ek, ADR-109'un sonuna (**Sonuçlar** paragrafından sonra) eklenir.

## E1 — ADR-109 Ek 1 (`docs/adr/README.md`, ADR-109 sonu)

K1 öneri seçilirse aşağıdaki metin; K1 alternatif seçilirse son cümle ("Şablon kartı …") yerine şu cümle girer:
"Şablon kartında modu yazmayan şablonun `definition.plan_mode` değeri `null` kalır; ön yüz bunu `off` okur."

```markdown
**Ek 1 — yeni asistanda varsayılan `off` (PYV, 2026-12-19; plan `docs/planlar/PYV.md`, kayıt
`docs/denetim/2026-12-19-pyv.md`; TL kararı "Asistanlarda kapalı olsun. Genel de açık kalsın.").** Madde 1'deki
"Yeni asistanda varsayılan `when_needed`" yerine: yeni asistanda ve plan modunu yazmayan şablondan oluşturulan
asistanda varsayılan `off`; plan modunu açıkça yazan şablon (ör. zafiyet şablonu `when_needed`) kendi değeriyle
gelir. Genel asistan `when_needed` kalır, kurumun `plan_mode_allowed` anahtarı madde 10'daki gibi çalışır. Kayıtlı
asistanlar ve sürümleri değişmez, göç yoktur. Gerekçe: PY sunucu ölçümünde (A0.1, kabul 8) çok adımlı sette
`when_needed` plansız koşunun altında kaldı; plan modu, sahibinin bilerek açtığı ayar olur. Şablon kartında
"mod belirtilmedi" ayrımı (`plan_mode_given`) kalkar: modu yazmayan şablon `off` döner.
```
