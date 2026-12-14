# Yönetici kararı — GGI aşama 1 hat sonu incelemesi (2026-12-14)

Reviewer: GEÇER (HEAD 914738bd; 2 ORTA, 3 DÜŞÜK; KRİTİK / YÜKSEK yok).

- ORTA-1 (test bitiş gününü geçerli sayıyor, Trivy saymıyor): düzeltilir. `test_pip_audit_ignore.py`
  `_end_date_problems` Trivy istisnalarında `end <= today` geçmiş sayar; kırmızı örnek buna göre. Başlık yorumuna
  ve docs/08'e "bitiş günü dahil değil (Trivy expired_at gün başında düşer)" bir cümle. Tür (A): ölçüt Trivy'nin gerçek
  davranışına hizalanır; ADR-079 ek 1 metni (en çok 45 gün) değişmez. Sonuç: 2026-12-31 satırları fiilen 12-30
  sonuna dek geçerli; adım 7 ve S2 takvimi buna göre (TL'ye raporlanır). pip-audit tarafının anlamı değişmez.
- ORTA-2 (loopback portları ikinci kopya): düzeltilir. `k8s_browser_check.py` hedefleri
  `modules.sandbox.domain.k8s` `SANDBOXD_PORTS` / `BROWSER_PORT`'tan kurar (§6 madde 0). Bugünkü değerlerle davranış
  aynı; tür (A).
- DÜŞÜK-2 (tarih olmayan expired_at): düzeltilir, aynı commit'te testle.
- DÜŞÜK-1 (etiket tutarlılığı testi): plan dışı; adım 7 öncesi öneri olarak TL'ye raporlanır, bu aşamada yapılmaz.
- DÜŞÜK-3 (914738bd Güvenlik danışması biçimi): teslim kaydında not; rebase yapılmaz.
- Denetmene not: sürümsüz purl satırları dış imaj işinde de bulgu gizliyor (security kabulü 683d945f); K1 planında
  `--show-suppressed`.
