# GD sunucu kaydı — GPU sunucusu (yzgpu), 2026-12-07

Plan: docs/planlar/GD.md @ b8cf0dcd (+ yürütme sırasında iki (A) denetim düzeltmesi: 8d8b1dd4 B2 `sudo du`, 188a5217 B5
FSROOT; bu commit'te B9 döngüsü yalnızca `vllm-*`). Yürüten: TL. Kayıt: yönetici.

- B0: `B0 TAMAM` (ilk koşu eski blokla yanlış DUR — snap birimleri; düzeltilmiş blokla tamam). containerd v2.3.6,
  util-linux 2.37.2, Docker 29.8.2 / iptables; sdb by-path pci-0000:02:00.0-scsi-0:0:1:0; 53 portu boş.
- B1: `B1 TAMAM` (TL onayı 2026-12-07 "Onaylıyorum, B1'i ver (Önerilen)"); sdb1 ext4 LABEL=hisar-data,
  UUID 136fe4a4-6624-4199-af4e-51b5afbf6db9.
- B2: modeller 6 (59,6 GB, 8 dk 22 sn, sağlama toplamı farksız), docker 5,6 G, containerd 77 G; blok `du` (sudo'suz)
  izin hatasıyla çıktı, TL `sudo du` ile doğruladı → B2 TAMAM.
- Pencere: B3, B4 TAMAM. B5: `What` denetiminde yanlış DUR (bind bağlamada systemd What=/dev/sdb1); TL salt okuma
  denetimiyle doğrulandı: /data sdb1, /data/models 6 model + MANIFEST, / root:root 755, fstab iki satır → B5 TAMAM.
  B6, B7, B8 TAMAM.
- Açılış: reranker (2), whisper (3), guard (1) yeniden başlama — eşzamanlı açılışta GPU belleği yarışı; hepsi healthy.
  Takip: modellerin sıralı açılışı.
- B9: kabul 1 (/data, kökten ayrı, nodev/nosuid/noexec) OK; kabul 2 altı vllm servisinde /models yalnızca modeller ve
  seçenekler OK (izleme servisleri için HATA satırları yanlış alarm — /models bağlamaları yok; döngü düzeltildi);
  kabul 3 Docker /data/docker, containerd /data/containerd OK; kabul 4 gpu-smoke 12/14 — whisper ve voxcpm2
  `Unauthorized`: `infra/gpu/smoke.py:161` ses isteğinde Authorization başlığı yok (GD öncesi hata, takip);
  kabul 5 fstab ve birim OK; Ş3 güvenlik duvarı OK; kabul 8 / root:root 755 OK. df: / 147G dolu (eski kopyalar, S6),
  /data 865 GB boş. Qwen 3.8 duman 85 token/sn.
- Uygulama sunucusu `make gpu-check`: 7/7 SAĞLIKLI. Pencere kapandı.
- Açık: S6 (eski kopyaların silinmesi) ayrı TL onayıyla; B-A (ilk gerçek yeniden başlatmadan sonra).

## S6 (eski kopyaların silinmesi)

- S6-ölç: kök dizindeki 6 model klasörü ~57 G (Reranker 1.2G, Qwen3.8 29G, Guard 16G, VoxCPM2 4.7G, bge-m3 4.3G,
  whisper 1.6G), /var/lib/containerd.gd-eski 76G, /var/lib/docker.gd-eski 1.6M; /mnt/gd-kok/data/models boş; "aynı
  dosya" değil; kök 147G dolu (%81) → S6-ölç TAMAM.
- TL yazılı onayı (2026-12-07): "Evet, sil (Önerilen)". Silme bloğu TL'ye verildi.
- S6: TL "S6 tamam sildim ve bileşenler sağlıklı" (2026-12-07). Kabul 6 (kök ≤ %20) TL beyanı; df değeri sonraki B-A / gpu-preflight ile kayda.
