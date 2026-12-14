# TL kararı — GGI yerel tarayıcı denetiminde SAPMA (2026-12-14)

Yerel `make sandbox-browser-check` (k3d, hisar-sandbox-browser:2) çıkış 2. Şema satırı SAPMA (`browser_wait_for.time`;
denetim şemayı 12-03 tarihli agent-service imajından okuyor). Düz HTTP ve üç loopback denemesi SAPMA: vekil günlüğü
`egress.denied reason=method` gösteriyor, sızıntı işareti yok; 0.0.86 konsol içeriğini yanıta değil dosyaya yazdığı
için yanıtta `sandbox-egress: method` yok. Kural ve kod değişmedi; iş durdu.

TL: "Derle + seçenekleri araştır (Önerilen)". Backend imajı dal koduyla Mac'te derlenir, şema satırı yeniden denenir;
devops + security 0.0.86 yanıt biçimini (konsol çıktısını yanıta alan ayar / kanıtın başka yerden okunması / modelin
çalışma anına etkisi) araştırır; sonuç plan sürüm 7 olarak TL onayına gelir.
