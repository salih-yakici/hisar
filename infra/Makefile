SHELL := /bin/bash
COMPOSE := docker compose --env-file .env -f compose.yml

.PHONY: help init up up-obs up-mon up-all db-service-roles test test-live limits limit-set tenant-pending tenant-list tenant-approve tenant-reject tenant-resume tenant-suspend tenant-reactivate down restart logs ps migrate seed clean nuke backup gpu-up gpu-down

help:
	@grep -E '^[a-z-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-12s %s\n", $$1, $$2}'

init: ## .env oluştur ve imajları çek
	@test -f .env || cp .env.example .env
	@echo ">> .env hazır. Sırları DEĞİŞTİR, sonra 'make up'."
	$(COMPOSE) pull

up: ## Çekirdek servisler (postgres, redis, minio, litellm)
	$(COMPOSE) up -d

up-obs: ## Çekirdek + Langfuse (ClickHouse, worker): yapay zekâ izleri
	$(COMPOSE) --profile observability up -d clickhouse langfuse langfuse-worker

up-mon: ## Çekirdek + izleme: Prometheus, Loki, Alloy, Alertmanager, Grafana (ADR-016)
	$(COMPOSE) --profile monitoring up -d

up-all: ## Çekirdek + observability + monitoring + demo
	$(COMPOSE) --profile observability --profile monitoring --profile demo up -d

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

test: ## Backend testleri (geçici Postgres konteyneri, canlı DB'ye dokunmaz)
	cd ../backend && uv run pytest -q
test-live: ## Canlı yığına karşı uçtan uca testler (make up + Ollama gerekir)
	cd ../backend && uv run pytest -q -m live
limits: ## Kiracının etkin kısıtları (make limits t=<tenant_id>)
	cd ../backend && uv run python -m scripts.limits show $(t)

limit-set: ## Kiracı kısıtı değiştir (make limit-set t=<id> k=<anahtar> v=<değer> r="<gerekçe>")
	cd ../backend && uv run python -m scripts.limits set $(t) $(k) $(v) --reason "$(r)"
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

seed: ## Tohum verisi (iki kiracı)
	cd ../backend && uv run python -m scripts.seed

backup: ## Postgres yedeği al
	@mkdir -p backups
	$(COMPOSE) exec -T postgres pg_dumpall -U $$(grep POSTGRES_USER .env | cut -d= -f2) \
	  | gzip > backups/pg-$$(date +%Y%m%d-%H%M%S).sql.gz
	@echo ">> backups/ altına yazıldı"

clean: ## Durdur ve volume'ları sil (VERİ GİDER)
	$(COMPOSE) --profile observability --profile demo down -v

nuke: clean ## clean + imajları da sil
	$(COMPOSE) --profile observability --profile demo down -v --rmi local
	@echo ">> Ortam tamamen kaldırıldı."

gpu-up: ## GPU SUNUCUSUNDA: model servisleri (compose.gpu.yml yorumdan çıkarılmalı)
	@grep -q '^services:' compose.gpu.yml || { \
	  echo "HATA: compose.gpu.yml hâlâ yorumda. Dosyanın başındaki talimatı izle."; exit 1; }
	@test -f .env.gpu || { echo "HATA: .env.gpu yok. compose.gpu.yml başındaki örneği kullan."; exit 1; }
	docker compose --env-file .env.gpu -f compose.gpu.yml up -d

gpu-down:
	docker compose --env-file .env.gpu -f compose.gpu.yml down
