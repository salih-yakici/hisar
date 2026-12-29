#!/usr/bin/env bash
# Ters proxy yönlendirme regresyon testi (3. tur Z1). Çalışan app profiline karşı: make proxy-test
# Her satır: <beklenen kod sınıfı> <yöntem> <host> <yol>.  "deny" = 400 veya 403 (asla 2xx/3xx).
set -uo pipefail
BASE="http://127.0.0.1:${PROXY_PORT:-8088}"
P="${PORTAL_HOST:-portal.localhost}"; A="${API_HOST:-api.localhost}"
fail=0
check() {
  local want=$1 method=$2 host=$3 path=$4
  local code; code=$(curl -s -o /dev/null -w '%{http_code}' -X "$method" -H "Host: $host" --path-as-is "$BASE$path")
  local ok=0
  case $want in
    open) [[ $code =~ ^(2|3|401|404|405|422) ]] && ok=1 ;;   # proxy geçirdi, uygulama yanıtladı
    deny) [[ $code == 400 || $code == 403 ]] && ok=1 ;;
    spa)  [[ $code == 200 ]] && ok=1 ;;
  esac
  if (( ok )); then printf "  ok   %-4s %-6s %-22s %s\n" "$code" "$method" "$host" "$path"
  else printf "  HATA %-4s %-6s %-22s %s (beklenen: %s)\n" "$code" "$method" "$host" "$path" "$want"; fail=1; fi
}
# --- açık olmalı
check open GET  "$P" /api/health
check open GET  "$P" /api/auth/me
check open GET  "$P" /api/auth/login
check open GET  "$P" /api/tenants/me
check open GET  "$P" /api/tenants/me/general-assistant/collections   # GY aşama 1: genel asistan koleksiyonları
check open GET  "$P" /api/tenants/me/presentations   # GY 9d: kurum sunum anahtarı (yalnız PUT, 9e; GET 405)
check open GET  "$P" /api/tenants/me/image-input     # GR 5: kurum resim girdisi anahtarı (yalnız PUT; GET 405)
check open GET  "$P" /api/tenants/me/general-assistant/setup   # IKK: kurumun ilk kurulumu (yalnız POST; GET 405)
check open GET  "$P" /api/tenants/me/logo            # IKK: kurum logosu (yalnız PUT, DELETE; GET 405)
check open GET  "$P" /api/tenants/me/logo.webp       # IKK: kurum logosunun görseli
check open GET  "$P" /api/users
check open GET  "$P" /api/api-keys
check open GET  "$P" /api/presentation-templates      # SM: kurum sunum şablonları (portal-api)
check open GET  "$P" /api/projects                    # KPA 2: kişisel projeler (portal-api)
check open GET  "$P" /api/projects/00000000-0000-0000-0000-000000000000
check open GET  "$P" /api/chat-preferences              # GDS: genel sohbet tercihi (düşünme seviyesi)
check open GET  "$P" /api-keys
check spa  GET  "$P" /
check spa  GET  "$P" /users
check open GET  "$A" /health/liveliness
check open GET  "$A" /v1/models
check open POST "$A" /v1/embeddings
check open POST "$A" /v1/chat/completions
# Operatör konsolu (ADR-029): ops.* yalnızca giriş + /api/ops/*; portal.* ve api.* üzerinden kapalı
O="${OPS_HOST:-ops.localhost}"
check open GET  "$O" /api/health
check open GET  "$O" /api/ops/me
check open GET  "$O" /api/auth/login
check spa  GET  "$O" /ops
check deny GET  "$O" /api/auth/me
check deny GET  "$O" /api/users
check deny GET  "$O" /api/metrics
check deny GET  "$P" /api/ops/me
check deny GET  "$P" /api/ops/applications
check deny GET  "$A" /api/ops/me
# Sohbet agent-service'e gidiyor mu (LiteLLM değil): anahtarsız istekte bizim hata kodumuz döner
body=$(curl -s -X POST -H "Host: $A" -H "Content-Type: application/json" -d '{}' "$BASE/v1/chat/completions")
if [[ $body == *'"missing_api_key"'* ]]; then printf "  ok   agent  POST   %-22s %s\n" "$A" "/v1/chat/completions → agent-service"
else printf "  HATA agent  POST   %-22s %s (agent-service yanıtı değil)\n" "$A" "/v1/chat/completions"; fail=1; fi
# Gömme (ADR-020): portal-api'nin çerezsiz yüzü api.* üzerinde; anahtarsız oturum isteği bizim hata kodumuz
check open GET  "$A" /embed/v1/widget.js
body=$(curl -s -X POST -H "Host: $A" -H "Content-Type: application/json" -d '{"assistant":"x"}' "$BASE/v1/embed/sessions")
if [[ $body == *'"invalid_api_key"'* ]]; then printf "  ok   embed  POST   %-22s %s\n" "$A" "/v1/embed/sessions → portal-api"
else printf "  HATA embed  POST   %-22s %s (portal-api yanıtı değil)\n" "$A" "/v1/embed/sessions"; fail=1; fi
# Ses API'si (ADR-088) voice-service'e gidiyor mu (LiteLLM değil): anahtarsız istekte bizim hata kodumuz döner
body=$(curl -s -H "Host: $A" "$BASE/v1/audio/voices")
if [[ $body == *'"not_authenticated"'* ]]; then printf "  ok   voice  GET    %-22s %s\n" "$A" "/v1/audio/voices → voice-service"
else printf "  HATA voice  GET    %-22s %s (voice-service yanıtı değil)\n" "$A" "/v1/audio/voices"; fail=1; fi
check open POST "$A" /v1/audio/speech
check open POST "$A" /v1/audio/transcriptions
# Görüşme sonucu (GS, ADR-100): iki yol voice-service'e (anahtarsız → bizim kodumuz); bozuk kimlik uygulamanın 422'si
body=$(curl -s -H "Host: $A" "$BASE/v1/audio/calls/outcomes")
if [[ $body == *'"not_authenticated"'* ]]; then printf "  ok   voice  GET    %-22s %s\n" "$A" "/v1/audio/calls/outcomes → voice-service"
else printf "  HATA voice  GET    %-22s %s (voice-service yanıtı değil)\n" "$A" "/v1/audio/calls/outcomes"; fail=1; fi
body=$(curl -s -H "Host: $A" "$BASE/v1/audio/calls/00000000-0000-0000-0000-000000000000/outcome")
if [[ $body == *'"not_authenticated"'* ]]; then printf "  ok   voice  GET    %-22s %s\n" "$A" "/v1/audio/calls/<id>/outcome → voice-service"
else printf "  HATA voice  GET    %-22s %s (voice-service yanıtı değil)\n" "$A" "/v1/audio/calls/<id>/outcome"; fail=1; fi
code=$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $A" -H "Authorization: Bearer x" "$BASE/v1/audio/calls/abc/outcome")
if [[ $code == 401 || $code == 422 ]]; then printf "  ok   %-4s GET    %-22s %s\n" "$code" "$A" "/v1/audio/calls/abc/outcome → voice-service (uygulama yanıtı)"
else printf "  HATA %-4s GET    %-22s %s (beklenen: voice-service 401/422)\n" "$code" "$A" "/v1/audio/calls/abc/outcome"; fail=1; fi
# Koruma API'si (KS, ADR-104): guard-service yalnızca dış uçlarla
check open POST "$A" /v1/guard/check
check open POST "$A" /v1/moderations
check open GET  "$A" //v1/models          # sanitizePath → /v1/models (izinli yola normalleşme atlatma değil)
# --- kapalı olmalı (3. tur Z1 atlatmaları dahil)
for path in /api/metrics /apimetrics /api%2Fmetrics /api%2fmetrics /api//metrics /api/metrics/ \
            /api/x/../metrics /api/%6detrics /api/docs /apidocs /api%2Fdocs /api/redoc /api%2Fredoc \
            /api/openapi.json /apiopenapi.json /api%2Fopenapi.json /api/bilinmeyen /api/users%2F..%2Fmetrics \
            /api/health%3Bx /api/auth/me%00; do
  check deny GET "$P" "$path"
done
for path in /api/auth/backchannel-logout /api%2Fauth/backchannel-logout /apiauth/backchannel-logout \
            /api/auth/backchannel-logout/; do
  check deny POST "$P" "$path"
done
for path in /key/list /ui /team/list /spend/logs /model/info /v1/model/info /v1/files /v1/batches \
            /v1/assistants /v1/fine_tuning/jobs /V1/models /v1%2Fmodels /v1/../key/list \
            /health /v1/chat/completions/x /docs /openapi.json \
            /assistants /api-keys /auth/me /embed /embedv1/widget.js /v1/embed /v1/embed/sessions/x \
            /v1/audio/translations /v1/audio/voices/x /v1/audio \
            /v1/audio/calls /v1/audio/calls/x /v1/audio/calls/x/outcome/x /v1/audio/calls/x/outcome/ \
            /v1/audio/calls/outcome /v1/audio/calls/a%2Fb/outcome /internal/voice/calls \
            /v1/guard /v1/guardx /v1/moderations/x; do
  check deny GET "$A" "$path"
done
# /v1/completions dışarıya kapalı (LHR, ADR-104 madde 11 eki): biçim ve önek atlatmaları dahil, iki yöntemle
for path in /v1/completions /v1/completions/ /V1/completions /v1%2Fcompletions /v1%2fcompletions /completions \
            /engines/x/completions /openai/deployments/x/completions; do
  check deny POST "$A" "$path"
  check deny GET  "$A" "$path"
done
# Kapalı yanıt Traefik'in düz metin 403'ü (litellm-closed / deny); LiteLLM'e ya da bir uygulamaya ulaşmaz (JSON yok)
resp=$(curl -s -w '\n%{http_code}' -X POST -H "Host: $A" -H "Content-Type: application/json" -d '{}' "$BASE/v1/completions")
code=${resp##*$'\n'}; body=${resp%$'\n'*}
if [[ $code == 403 && $body != *'{'* ]]; then printf "  ok   %-4s POST   %-22s %s\n" "$code" "$A" "/v1/completions → Traefik düz metin 403"
else printf "  HATA %-4s POST   %-22s %s (beklenen: Traefik düz metin 403)\n" "$code" "$A" "/v1/completions"; fail=1; fi
# Koruma Servisi'nin geçit ucu (yalnızca LiteLLM, iç ağ) ve iç uçları (Dene, kurallar) dışarı kapalı
for path in /internal/check /beta/litellm_basic_guardrail_api /v1/guard/../../internal/check; do
  check deny POST "$A" "$path"
done
(( fail )) && { echo "YÖNLENDİRME TESTİ BAŞARISIZ"; exit 1; }
echo "yönlendirme testi geçti"
