# OpenBao (SG F1, ADR-091): tek düğüm, gömülü depolama, static seal ile otomatik kilit açma.
# Ağ: yalnızca `vault` (iç, dışarı rota yok) ve `metrics` (Prometheus); host'a port açılmaz. TLS kümede (F3, mTLS);
# tek sunucuda trafik Docker'ın iç köprüsünde kalır.

ui            = false
disable_mlock = true          # gömülü depolama (raft) mmap kullanır; belgelerin önerisi
log_level     = "info"
log_format    = "json"        # DZ1 B4: seviye alanı @level; Alloy ondan level etiketi çıkarır (ErrorLogBurst görür)

api_addr     = "http://openbao:8200"
cluster_addr = "http://openbao:8201"

listener "tcp" {
  address         = "0.0.0.0:8200"
  cluster_address = "0.0.0.0:8201"
  tls_disable     = true
  telemetry {
    unauthenticated_metrics_access = true   # yalnızca /v1/sys/metrics; metrics ağı Prometheus'a
  }
}

storage "raft" {
  path    = "/openbao/file"
  node_id = "hisar-1"
}

# Kilit anahtarı ayrı volume'da (baoseal), salt okunur; openbao-seal-init ilk kurulumda üretir (32 bayt).
# Sınır (ADR-091): sunucuda kök yetkisi alan anahtara da ulaşır. HSM gelince yalnızca bu blok değişir.
seal "static" {
  current_key_id = "hisar-seal-1"
  current_key    = "file:///openbao/seal/key"
}

# Denetim kaydı (OpenBao 2.x: yalnızca yapılandırmadan): her istek, değerler HMAC'li; stdout → Alloy → Loki
audit "file" "to-stdout" {
  description = "Hisar denetim kaydı (Loki)"
  options {
    file_path = "stdout"
  }
}

telemetry {
  disable_hostname          = true
  prometheus_retention_time = "60s"
}
