# Yönetici kararı — VS: güvenlik danışması DÜŞÜK'leri ve hat sonu DÜŞÜK

Tarih: 2026-12-07 · Plan: docs/planlar/VS.md @ 765d4fb3f7ebf431e3ff89072203100b308b94bf

Tür: (A) uygulama kararı — davranışsız / yalnızca sıkılaştıran, planın kapsamında, sahibin yolunda. Önceki iki kayıtta
(`2026-12-07-vs-security.md`, `-security-2.md`) "B türü" yazılmıştı; doğru sınıf (A): yeni davranış, sözleşme ya da
kabul ölçütü değişikliği yok. TL'ye teslim raporunda tek tabloda bildirilir.

1. Korunan GPU servis ayarlarının assert'leri ve `enable_ipv6` denetimi (aee7cbf5) — yalnızca test.
2. Üreteçte `enable_ipv6: false` (ed45cfee) — Docker varsayılanında IPv6 zaten kapalı; daemon `default-network-opts`
   açsa bile kapalı tutar (planın "dışarı çıkış yok" hedefini sıkılaştırır).
3. Hat sonu DÜŞÜK: `docker-firewall.sh` kullanım yardımı yeni başlık satırlarını basmıyor → devops aralığı düzeltir.
4. Adım 2 `test_docker_firewall.py` (sahibi test-engineer): plan "testi değişikliği yapan yazar, danışılan test-engineer";
   danışma bu kayıtla bildirilir, beklentiler zayıflatılmadı (reviewer doğruladı).
