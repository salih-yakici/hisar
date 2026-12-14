#!/bin/bash
# Yükseltme ön kontrolü (DP). UYGULAMA SUNUCUSUNDA; çalışan sisteme ve .env'e DOKUNMAZ, yalnızca okur ve raporlar:
#   bash ~/hisar/infra/host/preflight.sh 2>&1 | tee ~/hisar-preflight.txt
# Sır basmaz (.env'den yalnızca anahtar adları). Uzak depoyu `git fetch` ile okur (çalışma ağacı değişmez).
set -uo pipefail
INFRA=$(cd "$(dirname "$0")/.." && pwd)
cd "$INFRA"
source "$INFRA/host/common.sh"
ok() { printf '  %-28s %s\n' "$1" "$2"; }

adim "Kod"
ok "kurulu commit" "$(git -C .. log -1 --format='%h %ad %s' --date=short)"
ok "yerel değişiklik" "$(git -C .. status --short --untracked-files=no | wc -l | tr -d ' ') dosya (update.sh kenara alır)"
git -C .. status --short --untracked-files=no | sed 's/^/    /'
if git -C .. fetch -q 2>/dev/null; then
  ok "uzaktaki (origin/main)" "$(git -C .. log -1 --format='%h %ad %s' --date=short origin/main)"
  ok "aradaki commit" "$(git -C .. rev-list --count HEAD..origin/main)"
else
  ok "uzak depo" "OKUNAMADI (git fetch) — sunucudan GitHub'a 443 açık mı, kimlik bilgisi var mı"
fi

adim "Sistem"
ok "çekirdek" "$(uname -sr)"
ok "işlemci" "$(nproc) çekirdek"
ok "bellek" "$(free -g | awk '/^Mem:/ {print $2 " GB toplam, " $7 " GB boş"}')"
ok "disk (ev)" "$(df -h ~ | awk 'NR==2 {print $4 " boş / " $2}')"
ok "disk (docker)" "$(df -h /var/lib/docker 2>/dev/null | awk 'NR==2 {print $4 " boş / " $2}')"
for t in docker git curl openssl make python3 uv; do
  ok "$t" "$(command -v $t >/dev/null && ($t --version 2>/dev/null || $t version 2>/dev/null) | head -1 || echo YOK)"
done
ok "docker compose" "$(docker compose version --short 2>/dev/null || echo YOK)"

adim ".env (yalnızca adlar)"
python3 env_secrets.py report

adim "Çalışan konteynerler"
dc --profile app --profile monitoring --profile observability ps -a --format '  {{.Service}}\t{{.Status}}' 2>/dev/null \
  || echo "  compose okunamadı"

adim "Veri hacimleri"
docker volume ls --format '{{.Name}}' | grep -E "^$(basename "$(cd .. && pwd)")_|^hisar_" | sed 's/^/  /'
docker system df 2>/dev/null | sed 's/^/  /'

adim "Eski sürümden kalanlar (yeni sürümde yok)"
docker ps -a --format '{{.Names}}' | grep -E 'minio|arq|langfuse-v3' | sed 's/^/  /' || echo "  yok"

adim "Kod çalıştırma (DP K1 b: gVisor doğrulanana kadar SANDBOX_ENABLED=false)"
ok "runsc" "$(command -v runsc >/dev/null && runsc --version 2>/dev/null | head -1 || echo YOK)"
ok "docker çalışma zamanları" "$(docker info --format '{{range $k, $v := .Runtimes}}{{$k}} {{end}}' 2>/dev/null)"
if dc ps sandbox-k8s --format '{{.Status}}' 2>/dev/null | grep -q Up; then
  ok "k3s RuntimeClass" "$(dc exec -T sandbox-k8s kubectl get runtimeclass -o name 2>/dev/null | tr '\n' ' ')"
else
  ok "k3s" "çalışmıyor (yeni sürümle kurulur)"
fi

adim "Dışa çıkış (443; imaj ve paket indirme)"
for u in https://github.com https://ghcr.io/v2/ https://registry-1.docker.io/v2/ https://pypi.org/simple/ \
         https://files.pythonhosted.org https://cdn.dl.k8s.io; do
  ok "$u" "$(curl -s -o /dev/null -m 8 -w '%{http_code}' "$u" || echo 'ULAŞILAMADI')"
done

adim "Alan adları (üretim: Let's Encrypt HTTP-01 için WAF'a çözülmeli, WAF 80'i sunucuya iletmeli)"
for h in $PORTAL $API $GIRIS $OPS; do
  ok "$h" "$(getent hosts "$h" | awk '{print $1}' | tr '\n' ' ' || true)$(getent hosts "$h" >/dev/null || echo 'ÇÖZÜLMÜYOR')"
done
ok "http://$PORTAL (WAF üzerinden)" "$(curl -s -o /dev/null -m 8 -w '%{http_code}' "http://$PORTAL/.well-known/acme-challenge/deneme" || echo 'ULAŞILAMADI')"

adim "SMTP"
smtp_host=$(python3 env_secrets.py value SMTP_HOST); smtp_host=${smtp_host:-?}
[[ "$smtp_host" =~ ^(\?|localhost|mailpit)$ ]] && smtp_host=$SMTP_DEFAULT_HOST
ok ".env'deki" "$(python3 env_secrets.py value SMTP_HOST):$(python3 env_secrets.py value SMTP_PORT) (mailpit ise update.sh sorar)"
ok "$smtp_host:$SMTP_DEFAULT_PORT" "$(timeout 5 bash -c "</dev/tcp/$smtp_host/$SMTP_DEFAULT_PORT" 2>/dev/null && echo 'TCP açık' || echo 'ULAŞILAMADI (çıkış 25)')"
ok "STARTTLS sertifikası" "$(echo QUIT | timeout 10 openssl s_client -starttls smtp -connect "$smtp_host:$SMTP_DEFAULT_PORT" 2>/dev/null | openssl x509 -noout -subject 2>/dev/null || echo 'alınamadı')"

adim "GPU sunucusu ($GPU_IP) ve modeller"
# Yalnızca açık modellerin portu (beklemedeki model GPU'da çalışmaz). Süzgeç kurulu sürümün gpu/model_states.py'si:
# yeni sürüm yeni bir durum değeri getirirse ön kontrol bir sürüm boyunca okunamadı der (rapor betiği, değişiklik yok)
for port in $(git -C .. show origin/main:infra/models.toml 2>/dev/null | python3 gpu/model_states.py ports served -); do
  ok "vLLM :$port /health" "$(curl -s -o /dev/null -m 5 -w '%{http_code}' "http://$GPU_IP:$port/health" || echo 'ULAŞILAMADI')"
done
echo "  Yeni sürümün istediği modeller (origin/main:infra/models.toml):"
git -C .. show origin/main:infra/models.toml 2>/dev/null | grep -E '^\[vllm\.(roles|models)|^(strong|medium|embedding|reranker|guard|stt|tts|hf|port|state) *=' \
  | sed 's/^/    /' | head -40
ok "GPU'daki ağırlıklar" "GPU sunucusunda: ls /data/models (hf satırlarındaki dizinler var mı)"
if dc ps litellm --format '{{.Status}}' 2>/dev/null | grep -q healthy; then
  echo "  Şu anki LiteLLM üzerinden model sağlığı (make gpu-check):"
  make -s gpu-check 2>&1 | sed 's/^/    /' | tail -15
else
  echo "  LiteLLM çalışmıyor: model sağlığı yükseltmeden sonra make gpu-check ile"
fi

adim "Bitti"
echo "  Bu çıktıyı paylaş (~/hisar-preflight.txt). Hiçbir şey değiştirilmedi."
