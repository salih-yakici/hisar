# Yönetici kararı — AKS: hat sonu inceleme ve security bulguları

Tarih: 2026-12-08 · Plan: docs/planlar/AKS.md @ e6d0efe5b32b583d9009ab4656818abb3a7d3ba4

Tür: (A) uygulama kararı — davranışsız / yalnızca sıkılaştıran, planın kapsamında, sahibin (devops) yolunda. TL'ye teslim raporunda tek tabloda bildirilir.

1. **Reviewer YÜKSEK — security onayı kanıtı yoktu** (f2783e27, c64017bf iletilerinde yalnızca yazan tarafın beyanı). Karşılandı: security kodu inceledi ve onayladı, kayıt `docs/denetim/2026-12-08-aks-security.md` (aralık f77e29af..cfa56a4c). Hafızadaki "aşama başına security turu yok" kararı ile planın "commit başına security onayı" maddesi arasındaki fark TL'ye raporlandı; bu işte TL onaylı plan izlendi.
2. **Reviewer DÜŞÜK × 2 — vekilsiz istek ve bekleme süresi iletisi.** cfa56a4c'de düzeltildi (devops); yerel doğrulama: gerçek geçitle 0 ve "yazıldı ve doğrulandı", sahte compose ile 120 sn sonra açık hata.
3. **Security DÜŞÜK — update.sh'te adım başarısızsa sonraki adımlar atlanır.** Değişiklik yapılmaz: plan kararı ("güvenlik ayarı, hata yutulmaz"); önceki güvenlik duvarı kuralları yerinde kalır, komut yeniden koşmaya güvenli. TL raporunda bilinen davranış olarak yazılır.
4. **Security DÜŞÜK — hedefi koşan otomatik test yok.** Değişiklik yapılmaz (altyapı betiği; docs/05 yükseltme doğrulaması yeterli).
5. **Tam koşu sırası.** Backend tam koşu (4340 geçti) cfa56a4c'den önce başladı; cfa56a4c yalnızca `infra/Makefile`'ı değiştirir ve hedefli testleri (test_update_plan, test_compose_hardening, ruff × 2) yeşil. Ayrı tam koşu tekrarlanmaz.
