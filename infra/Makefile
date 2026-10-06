SHELL := /bin/bash
COMPOSE := docker compose --env-file .env -f compose.yml

.PHONY: help lint init check-env up up-obs up-mon up-all alarm-test alarm-fire kc-ops-cleanup kc-smtp kc-password-policy kc-operator up-app down-app kc-portal eval-search eval-long eval-assistant eval-guard proxy-test db-service-roles test test-live limits limit-set limit-reset limits-sync tenant-pending tenant-list tenant-approve tenant-reject tenant-resume tenant-suspend tenant-reactivate mcp-pending mcp-approve mcp-reject ingest-key down restart logs ps migrate seed clean nuke log-forget log-forget-status backup backup-verify models models-sync gpu-up gpu-ps gpu-check gpu-down

help:
	@grep -E '^[a-z-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-12s %s\n", $$1, $$2}'

init: ## .env oluştur (sırlar rastgele, izin 600), imajları çek (kendi derlediklerimiz hariç: make up derler)
	@python3 env_secrets.py init
	$(COMPOSE) pull --ignore-buildable

check-env: ## .env'de 'degistir' yer tutucusu kaldıysa dur (make up* önce bunu koşar); izni 600 yapar
	@python3 env_secrets.py check

up: check-env ## Çekirdek servisler (postgres, redis, minio, litellm)
	$(COMPOSE) up -d

up-obs: check-env ## Çekirdek + Langfuse (ClickHouse, worker): yapay zekâ izleri
	$(COMPOSE) --profile observability up -d clickhouse langfuse langfuse-worker

up-mon: check-env ## Çekirdek + izleme: Prometheus, Loki, Alloy, Alertmanager, Grafana (ADR-016)
	$(COMPOSE) --profile monitoring up -d

kc-ops-cleanup: ## Müşteri realm'inden eski operatör rolü ve Grafana istemcisini kaldır (Y2; operatörler hisar-ops'ta)
	$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-ops.sh cleanup

kc-portal: ## Var olan realm'e konteyner adresleri: hisar-portal yönlendirmeleri + arka kanal portal-api (idempotent)
	$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-portal.sh

kc-smtp: ## Keycloak realm'lerinin SMTP ayarını .env'den yaz (SMTP_STARTTLS/SSL/AUTH/USER/PASSWORD; Ö10)
	@$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-ops.sh smtp

kc-password-policy: ## Var olan realm'lere yaygın parola kara listesi (Ö11; yeni kurulum içe aktarmada alır)
	@$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-ops.sh password-policy

kc-operator: ## Operatör hesabı (hisar-ops realm'i, konsol + Grafana): make kc-operator email=<e-posta>; geçici parola bir kez
	@test -n "$(email)" || (echo "email=<kullanıcı> gerekli" && exit 1)
	@$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-ops.sh operator "$(email)"

alarm-test: ## Alarm kurallarının promtool birim testleri (metrik kuralları, ADR-016)
	$(COMPOSE) --profile monitoring run --rm --no-deps --entrypoint promtool prometheus check rules /etc/prometheus/rules/services.yml /etc/prometheus/rules/infrastructure.yml /etc/prometheus/rules/gpu.yml
	$(COMPOSE) --profile monitoring run --rm --no-deps --entrypoint promtool prometheus test rules /etc/prometheus/tests/rules_test.yml

alarm-fire: ## Uçtan uca alarm denemesi: Loki'ye 25 sentetik hata satırı (service=alarm-test) → ErrorLogBurst → e-posta
	@now=$$(date +%s)000000000; lines=""; for i in $$(seq 1 25); do lines="$$lines[\"$$now\",\"{\\\"level\\\":\\\"error\\\",\\\"event\\\":\\\"alarm.test $$i\\\"}\"],"; done; \
	curl -sf -H 'Content-Type: application/json' http://127.0.0.1:3100/loki/api/v1/push \
	  -d "{\"streams\":[{\"stream\":{\"service\":\"alarm-test\",\"level\":\"error\",\"env\":\"$${HISAR_ENV:-local}\"},\"values\":[$${lines%,}]}]}" \
	  && echo ">> 25 satır gönderildi. ~2 dk içinde ErrorLogBurst (service=alarm-test) Alertmanager'da ve e-postada (yerelde Mailpit)."

up-app: check-env ## Uygulama konteynerleri: traefik, portal, portal-api, agent-service, rag-service, ingest-worker → http://portal.localhost:8088
	$(COMPOSE) --profile app up -d --build

eval-search: ## Arama değerlendirmesi: Recall@8 / MRR (geçici Postgres + gerçek gömme; make up gerekir)
	cd ../backend && uv run python ../evals/search/run_eval.py

eval-long: ## Uzun doküman: parça kalitesi + Recall@8 / MRR (kanıtla; make up gerekir)
	cd ../backend && uv run python ../evals/search/run_long.py

eval-assistant: ## Asistan şablonu değerlendirmesi: make eval-assistant t=ik-politika [n=5] → evals/reports/
	cd ../backend && uv run python ../evals/assistants/run_eval.py $(t) $(if $(n),-n $(n),)

eval-guard: ## Anlamsal koruma ölçümü: make eval-guard c=kelime | c=llm:bp-qwen2.5-14b [n=20] → evals/reports/
	cd ../backend && uv run python ../evals/guardrails/run_eval.py $(c) $(if $(n),-n $(n),)

proxy-test: ## Ters proxy izin listesi regresyon testi (çalışan app profiline karşı; 3. tur Z1)
	@bash traefik/check-routes.sh

down-app: ## Yalnızca uygulama konteynerlerini durdur (çekirdeğe dokunmaz; `--profile app down` çekirdeği de durdurur)
	$(COMPOSE) --profile app stop traefik portal portal-api agent-service rag-service ingest-worker

up-all: check-env ## Çekirdek + app + observability + monitoring + demo
	$(COMPOSE) --profile app --profile observability --profile monitoring --profile demo up -d --build

down: ## Durdur (veri korunur)
	$(COMPOSE) --profile observability --profile demo down

restart: down up ## Yeniden başlat

logs: ## Canlı log (make logs s=litellm)
	$(COMPOSE) logs -f $(s)

ps: ## Durum
	$(COMPOSE) ps

migrate: ## Alembic göçleri
	cd ../backend && uv run alembic upgrade head

db-service-roles: ## Altyapı servislerine süper kullanıcı olmayan DB rolleri (idempotent; var olan kurulum, Z5)
	$(COMPOSE) exec -T postgres bash /docker-entrypoint-initdb.d/02-service-roles.sh

lint: ## Python kod denetimi (ruff: backend + evals; kurallar backend/pyproject.toml)
	cd ../backend && uv run ruff check . && uv run ruff check --config pyproject.toml ../evals

test: ## Backend testleri (geçici Postgres konteyneri, canlı DB'ye dokunmaz)
	cd ../backend && uv run pytest -q
test-live: ## Canlı yığına karşı uçtan uca testler (make up + Ollama gerekir)
	cd ../backend && uv run pytest -q -m live
limits: ## Kiracının etkin kısıtları (make limits t=<tenant_id>)
	cd ../backend && uv run python -m scripts.limits show $(t)

limit-set: ## Kiracı kısıtı değiştir (make limit-set t=<id> k=<anahtar> v=<değer> r="<gerekçe>"); team_* LiteLLM'e de
	cd ../backend && uv run python -m scripts.limits set $(t) $(k) $(v) --reason "$(r)"
	@case "$(k)" in team_*) cd ../backend && uv run python -m portal_api.cli limits-sync --tenant $(t) ;; esac
limit-reset: ## Kiracı kısıtını varsayılana döndür (make limit-reset t=<id> k=<anahtar> r="<gerekçe>")
	cd ../backend && uv run python -m scripts.limits reset $(t) $(k) --reason "$(r)"
	@case "$(k)" in team_*) cd ../backend && uv run python -m portal_api.cli limits-sync --tenant $(t) ;; esac
limits-sync: ## limits.toml team_tpm/team_rpm değişince tüm kurum takımlarına yaz (Y12)
	cd ../backend && uv run python -m portal_api.cli limits-sync

mcp-pending: ## Onay bekleyen MCP bağlantıları (ADR-021)
	cd ../backend && uv run python -m portal_api.cli mcp-pending

mcp-approve: ## MCP bağlantısını onayla: make mcp-approve id=<bağlantı-id>
	cd ../backend && uv run python -m portal_api.cli mcp-approve $(id)

mcp-reject: ## MCP bağlantısını reddet: make mcp-reject id=<bağlantı-id> r="<gerekçe>"
	cd ../backend && uv run python -m portal_api.cli mcp-reject $(id) --reason "$(r)"

tenant-pending: ## Onay bekleyen başvurular
	cd ../backend && uv run python -m portal_api.cli pending

tenant-list: ## Tüm kiracılar (make tenant-list st=active)
	cd ../backend && uv run python -m portal_api.cli list $(if $(st),--status $(st))

tenant-approve: ## Başvuruyu onayla ve kur (make tenant-approve s=<slug>)
	cd ../backend && uv run python -m portal_api.cli approve $(s)

tenant-reject: ## Başvuruyu reddet (make tenant-reject s=<slug> r="<gerekçe>")
	cd ../backend && uv run python -m portal_api.cli reject $(s) --reason "$(r)"

tenant-resume: ## Yarıda kalan kurulumu tamamla (make tenant-resume s=<slug>)
	cd ../backend && uv run python -m portal_api.cli resume $(s)

tenant-suspend: ## Kiracıyı askıya al; anahtarlar anında durur (make tenant-suspend s=<slug> r="<gerekçe>")
	cd ../backend && uv run python -m portal_api.cli suspend $(s) --reason "$(r)"

tenant-reactivate: ## Askıyı kaldır (make tenant-reactivate s=<slug>)
	cd ../backend && uv run python -m portal_api.cli reactivate $(s)

ingest-key: ## Sistem indeksleme anahtarı (yalnızca embedding; bir kez gösterilir → .env SYSTEM_INGEST_KEY, docs/05)
	cd ../backend && uv run python -m portal_api.cli ingest-key

seed: ## Tohum verisi (iki kiracı)
	cd ../backend && uv run python -m scripts.seed


log-forget: ## KVKK silme talebi: Loki'den bir değeri (userId, e-posta, IP) içeren satırları sil — make log-forget v=<değer>
	@test -n "$(v)" || { echo "kullanım: make log-forget v=<userId|e-posta|IP>"; exit 2; }
	@curl -fsS -X POST -G http://127.0.0.1:3100/loki/api/v1/delete \
	  --data-urlencode 'query={service=~".+"} |= "$(v)"' --data-urlencode start=$$(( $$(date +%s) - 400 * 86400 )) --data-urlencode end=$$(date +%s)
	@echo ">> silme isteği alındı; compactor iptal süresinden (24 saat) sonra uygular. Durum: make log-forget-status"

log-forget-status: ## Loki silme isteklerinin durumu (received | processed)
	@curl -fsS http://127.0.0.1:3100/loki/api/v1/delete | python3 -c 'import sys,json; [print(r["status"], r["start_time"], r["end_time"], "(sorgu gizli)") for r in json.load(sys.stdin)]'
backup: ## Yedek: Postgres (roller + her DB) + MinIO + manifest; BACKUP_PASSPHRASE varsa şifreli (docs/08 › Yedekleme)
	bash backup/backup.sh

backup-verify: ## Yedeği geçici Postgres'e geri yükleyip sayıları karşılaştır; canlıya dokunmaz (make backup-verify [b=<zaman>])
	bash backup/verify.sh $(b)

clean: ## Durdur ve volume'ları sil (VERİ GİDER)
	$(COMPOSE) --profile observability --profile demo down -v

nuke: clean ## clean + imajları da sil
	$(COMPOSE) --profile observability --profile demo down -v --rmi local
	@echo ">> Ortam tamamen kaldırıldı."

models: ## models.toml → LiteLLM model listesi + GPU vLLM servisleri (ADR-026); sonra make up / models-sync
	cd ../backend && uv run python -m hisar_core.models render

models-sync: ## models.toml değişince: kurum takımlarının model izni + indeksleme anahtarının modeli (yeniden uygulanabilir)
	cd ../backend && uv run python -m portal_api.cli models-sync

GPU_COMPOSE = docker compose --env-file .env.gpu -f compose.gpu.yml -f compose.gpu.models.yml

gpu-up: ## GPU SUNUCUSUNDA: model servisleri (ağırlıklar /data/models'ta, .env.gpu hazır; docs/08)
	@test -f .env.gpu || { echo "HATA: .env.gpu yok. cp .env.gpu.example .env.gpu ve doldur."; exit 1; }
	@for d in $$(grep -oE '/models/[^ ]+$$' compose.gpu.models.yml | grep -v '^/models:' | sed 's#^/models/##'); do \
	  test -d /data/models/$$d || { echo "HATA: /data/models/$$d yok (docs/08 › GPU sunucusu, adım 1)"; exit 1; }; done
	$(GPU_COMPOSE) up -d

gpu-ps: ## GPU SUNUCUSUNDA: servis durumu + bellek kullanımı (payları ölçmek için)
	$(GPU_COMPOSE) ps
	nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu,temperature.gpu --format=csv
	nvidia-smi --query-compute-apps=pid,used_memory --format=csv

gpu-down:
	$(GPU_COMPOSE) down

gpu-check: ## UYGULAMA SUNUCUSUNDA: LiteLLM üzerinden her modele gerçek istek (sağlık) — models.toml adlarıyla
	@key=$$(sed -n 's/^LITELLM_MASTER_KEY=//p' .env); \
	curl -fsS -m 120 http://localhost:4000/health -H "Authorization: Bearer $$key" | python3 -c "import json,sys; d=json.load(sys.stdin); [print('SAĞLIKLI ', e.get('model')) for e in d.get('healthy_endpoints',[])]; [print('SORUNLU  ', e.get('model'), str(e.get('error',''))[:120]) for e in d.get('unhealthy_endpoints',[])]; sys.exit(1 if d.get('unhealthy_endpoints') else 0)"
