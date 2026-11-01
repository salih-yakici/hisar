---
name: change-request
description: >-
  BT değişiklik talebi (acil ya da olağan) hazırlar: gerekçe, etki, uygulama adımları, test, geri dönüş, iletişim;
  cihaz başına komut taslağı ve kullanıcı duyurusu. Değişiklik kaydı, CAB talebi, bakım planı ya da "bunu nasıl
  uygularız" istendiğinde yükle.
tool-scope: documents
metadata:
  title: Değişiklik talebi
  kind: task
  category: IT
  version: '1'
---

# Değişiklik talebi

## Talep biçimi
1. **Başlık:** ne, nerede (ör. "Acil değişiklik: 3 FortiGate'te SSL-VPN zafiyeti (CVE-…)").
2. **Tür ve öncelik:** acil / olağan; kurumun değişiklik politikasındaki kurala atıfla.
3. **Gerekçe:** risk tek paragrafta; kaynak (bülten, politika).
4. **Kapsam ve etki:** cihazlar, şubeler, iş servisleri, etkilenecek kullanıcı sayısı, beklenen kesinti süresi.
5. **Uygulama planı:** cihaz başına adım; zaman (bakım penceresi); uygulayan ekip.
6. **Test:** uygulama sonrası doğrulama (sürüm, servis, kullanıcı bağlantısı).
7. **Geri dönüş:** tetikleyici koşul ve adımlar (yedekten dönüş, önceki sürüm).
8. **İletişim:** kime, ne zaman; kısa kullanıcı duyurusu taslağı (teknik terim açıklanır). Verilmemiş kesinti süresi,
   etkilenmeyen servis, alternatif erişim ya da kişi yazma; bilinmeyeni `[doldurulacak]` bırak.

## Komut taslağı
Cihaz başına komut taslağı ayrı blokta, başında: "Taslaktır; çalıştırılmadı. Uygulayan mühendis doğrular." Komutları
üreticinin belgesine dayandır; emin değilsen adımı yaz, komutu yazma. Yapılandırma yedeği varsa söz dizimini ondan al.
FortiOS: `config vpn ssl settings` / `set status disable` / `end`; denetim `show vpn ssl settings`, `get system status`;
yükseltme `execute restore image tftp <imaj> <tftp-sunucu>` (cihaz kendisi yeniden başlar; ayrı `execute reboot` yok).

## Jira
Kayıt sistemi bağlıysa: bir değişiklik kaydı (açıklamada yukarıdaki biçim) ve cihaz başına alt görev. Kayıt açmak
yazma işlemidir, onay ister; onay gelmeden açıldığını söyleme. Bağlı değilse talebi metin olarak ver.
