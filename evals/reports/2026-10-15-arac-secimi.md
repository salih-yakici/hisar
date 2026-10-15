# Araç seçimi ölçümü — 2026-10-15

Katalog: 12 sistem, 92 araç · 40 soru · gömme `hisar-bge-m3` (kosinüs).

| Ölçü | Değer |
|---|---|
| Recall@1 | 0.72 (29/40) |
| Recall@3 | 0.88 (35/40) |
| Recall@8 | 0.97 (39/40) |
| MRR | 0.81 |
| Doğru aracın benzerliği ≥ 0.30 (eşik) | 1.00 |

## İlk 8'de olmayanlar (`arac_ara` ile bulunması gerekenler)

- “SCRUM projesinde açık hataları listele” → beklenen `searchJiraIssuesUsingJql` 9. sırada (benzerlik 0.47); ilk: `createJiraIssue`
