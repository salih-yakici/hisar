SHELL := /bin/bash
# Sunucuda gVisor (ANAYASA §15.27): .env'de SANDBOX_RUNTIME_CLASS=gvisor iken compose.gvisor.yml eklenir (k3s'e runsc)
SANDBOX_RUNTIME_CLASS ?= $(shell sed -n 's/^SANDBOX_RUNTIME_CLASS=\([^ \#]*\).*/\1/p' .env 2>/dev/null)
COMPOSE := docker compose --env-file .env -f compose.yml$(if $(filter gvisor,$(SANDBOX_RUNTIME_CLASS)), -f compose.gvisor.yml,)
# Telefon (TEL, ADR-106): .env'de TELEPHONY_ENABLED=true iken uygulama hedefleri telephony profilini de açar (Asterisk +
# kasa okuyucusu); kapalıyken kurulum değişmez. İzin listesi boşsa check-env durdurur, güvenlik duvarı da (T2)
TELEPHONY_ENABLED ?= $(shell sed -n 's/^TELEPHONY_ENABLED=\([^ \#]*\).*/\1/p' .env 2>/dev/null)
# Koşu ayrıntısı (KAY, ADR-112): .env'de RUN_DETAIL_ENABLED=true iken uygulama hedefleri servisleri kurmadan önce
# guard-service'in kasadaki belirteçlerini denetler (guard-check)
RUN_DETAIL_ENABLED ?= $(shell sed -n 's/^RUN_DETAIL_ENABLED=\([^ \#]*\).*/\1/p' .env 2>/dev/null)
RUN_DETAIL_ON := $(filter true True TRUE,$(RUN_DETAIL_ENABLED))
APP_PROFILES := --profile app$(if $(filter true,$(TELEPHONY_ENABLED)), --profile telephony,)
# Operatör komutları ops-api kapsayıcısında (SG F1, TL 2026-11-17): veritabanına kasanın geçici kullanıcısıyla, LiteLLM
# ve Keycloak sırları kasadan; makinede uygulama sırrı yok. Denetim kaydına makinedeki kullanıcı yazılır.
# node-exporter (DZ1 B3): Docker Desktop host kökünü rslave ile bağlamaz; yerelde yalnızca salt okunur (sunucu: ro,rslave)
ifeq ($(shell uname -s),Darwin)
export NODE_EXPORTER_MOUNT_OPTS := ro
endif
OPS_EXEC = $(COMPOSE) exec -T -e HISAR_OPERATOR="operator:$$(id -un)@$$(hostname -s)" ops-api python -m
OPS_CLI = $(OPS_EXEC) apps.ops_api.cli
OPS_LIMITS = $(OPS_EXEC) apps.ops_api.commands.limits
# Kuyruk boşaltma (ADR-096): çalışan ops-api eski kod olabilir; komut YENİ imajdan tek seferlik konteynerde (ops-api'nin
# ağı, AppRole'ü ve kasa kimliğiyle). update.sh önce `dc build ops-api` ile hisar-backend:local'i kurar.
OPS_RUN = $(COMPOSE) run --rm --no-deps -T -e HISAR_OPERATOR="operator:$$(id -un)@$$(hostname -s)" ops-api python -m
# Değerlendirme betikleri (`cd ../backend` içinden): backend paketleri ve evals/ ortak modülleri içe aktarma yolunda;
# betikler sys.path'e dokunmaz (SON O1 / Q1)
EVAL_PY = PYTHONPATH=.:../evals uv run python
# Sandbox denetimlerinde kümeye giden komutun dış süresi (DKD): $(1) sn sonra TERM, 10 sn sonra KILL. macOS'ta `timeout`
# yok: yerelde yalnızca kubectl'in kendi süresi. Komut `</dev/null` ile: ayrı süreç grubu uçbirimden okursa durdurulur
bounded = $(if $(shell command -v timeout),timeout -k 10 $(1) )

.PHONY: help lint init check-env check-env-core bao-init bao-bootstrap bao-import bao-identities secret-rotate secret-retire bao-env-prune bao-status bao-snapshot bao-seal-export bao-restore-verify bao-root-revoke bao-root gpu-targets sandbox-cluster-up sandbox-cluster-images sandbox-load-check sandbox-cluster-service sandbox-cluster-down sandbox-check drill-restart up up-obs up-mon up-all alarm-test alarm-fire log-alarm-test kc-ops-cleanup kc-smtp kc-password-policy kc-operator kc-operator-test up-app down-app kc-portal eval-search eval-long eval-setup eval-assistant eval-voice-outcome eval-guard eval-projects eval-tools eval-harness eval-patterns eval-retrieval eval-compaction eval-tool-design eval-tool-catalog eval-fabrication eval-skills proxy-test traefik-config traefik-acme-reset host-firewall gpu-firewall firewall-status db-service-roles test test-live limits limit-set limit-reset limits-sync marketplace-keys package-publish tenant-pending tenant-list tenant-approve tenant-reject tenant-resume tenant-suspend tenant-reactivate mcp-pending mcp-approve mcp-reject ingest-key down restart logs ps migrate db-module-roles crypto-rewrap kc-provisioner kc-setup-email kc-sync-realms clean nuke log-forget log-forget-status backup backup-verify models models-sync guardrails-sync litellm-settings gpu-bundle gpu-preflight gpu-pull gpu-report up-app-nobuild guard-check telephony-tls jobs-drain jobs-resume gpu-fetch gpu-models-up gpu-smoke gpu-logs gpu-tunnel gpu-up gpu-ps gpu-check gpu-down

help:
	@grep -E '^[a-z-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-12s %s\n", $$1, $$2}'

init: ## .env oluştur (sırlar rastgele, izin 600), imajları çek (kendi derlediklerimiz hariç: make up derler)
	@python3 env_secrets.py init
	$(COMPOSE) pull --ignore-buildable

check-env: ## .env'de 'degistir' yer tutucusu kaldıysa, yeni sır ya da kasa kimliği dosyası eksikse dur (up-app*, up-all önce bunu koşar); izni 600 yapar
	@python3 env_secrets.py check

check-env-core: ## check-env ile aynı, kasa kimliği dosyaları hariç (up, up-obs, up-mon önce bunu koşar: kimlik dosyası bağlamazlar)
	@python3 env_secrets.py check-core

env-sync: ## Var olan .env'e .env.example'daki yeni sırları rastgele değerle ekler; kasa kuruluysa servis sırlarını kasaya yazar (değer basılmaz)
	@python3 env_secrets.py sync
	@if [ -f secrets/openbao-local.json ]; then COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py import; \
		else echo ">> kasa kurulu değil: sırlar yalnızca .env'de (make bao-init, bao-bootstrap, bao-import)"; fi

up: check-env-core ## Çekirdek servisler (postgres, redis, nesne deposu, litellm)
	$(COMPOSE) up -d

up-obs: check-env-core ## Çekirdek + Langfuse (ClickHouse, worker): yapay zekâ izleri
	$(COMPOSE) --profile observability up -d clickhouse langfuse langfuse-worker

up-mon: check-env-core gpu-targets ## Çekirdek + izleme: Prometheus, Loki, Alloy, Alertmanager, Grafana (ADR-016)
	$(COMPOSE) --profile monitoring up -d

gpu-targets: ## Prometheus'un GPU hedefleri (.env GPU_HOST_IP + models.toml) → observability/prometheus/targets/gpu.local.yml
	@python3 observability/prometheus/gpu_targets.py

kc-ops-cleanup: ## Müşteri realm'inden eski operatör rolü ve Grafana istemcisini kaldır (Y2; operatörler hisar-ops'ta)
	$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-ops.sh cleanup

kc-portal: ## Var olan realm'e konteyner adresleri: hisar-portal yönlendirmeleri + arka kanal portal-api (idempotent)
	$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-portal.sh

kc-smtp: ## Keycloak realm'lerinin SMTP ayarını .env'den yaz (SMTP_STARTTLS/SSL/AUTH/USER/PASSWORD; Ö10)
	@$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-ops.sh smtp

kc-password-policy: ## Var olan realm'lere yaygın parola kara listesi (Ö11; yeni kurulum içe aktarmada alır)
	@$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-ops.sh password-policy

kc-operator: ## Operatör hesabı (hisar-ops realm'i): make kc-operator email=<e-posta> [rol=catalog-editor]; geçici parola bir kez
	@test -n "$(email)" || (echo "email=<kullanıcı> gerekli" && exit 1)
	@$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-ops.sh operator "$(email)" "$(or $(rol),platform-operator)"

kc-operator-test: ## Yerel test operatörü (yalnızca HISAR_ENV=local + yerel Keycloak; docs/18): parola + TOTP tohumu .env'e, basılmaz; giriş: python3 totp_code.py copy password|code
	@COMPOSE="$(COMPOSE)" python3 totp_code.py provision

alarm-test: ## Alarm kurallarının promtool birim testleri (metrik kuralları, ADR-016)
	$(COMPOSE) --profile monitoring run --rm --no-deps --entrypoint promtool prometheus check rules /etc/prometheus/rules/services.yml /etc/prometheus/rules/infrastructure.yml /etc/prometheus/rules/gpu.yml
	$(COMPOSE) --profile monitoring run --rm --no-deps --entrypoint promtool prometheus test rules /etc/prometheus/tests/rules_test.yml

alarm-fire: ## Uçtan uca alarm denemesi: Loki'ye 25 sentetik hata satırı (service=alarm-test) → ErrorLogBurst → e-posta
	@now=$$(date +%s)000000000; lines=""; for i in $$(seq 1 25); do lines="$$lines[\"$$now\",\"{\\\"level\\\":\\\"error\\\",\\\"event\\\":\\\"alarm.test $$i\\\"}\"],"; done; \
	curl -sf -H 'Content-Type: application/json' http://127.0.0.1:3100/loki/api/v1/push \
	  -d "{\"streams\":[{\"stream\":{\"service\":\"alarm-test\",\"level\":\"error\",\"env\":\"$${HISAR_ENV:-local}\"},\"values\":[$${lines%,}]}]}" \
	  && echo ">> 25 satır gönderildi. ~2 dk içinde ErrorLogBurst (service=alarm-test) Alertmanager'da ve e-postada (yerelde Mailpit)."

log-alarm-test: ## Loki (log) alarm kurallarının yerel denemesi: örnek satırlar Loki'ye → ruler'da pending/firing (DZ1 B4; make up-mon)
	@python3 observability/loki/log_alarm_test.py

up-app-nobuild: check-env ## Uygulama konteynerleri, imaj DERLEMEDEN (internet yokken: VPN; docs/15 › Adım 8)
	$(if $(RUN_DETAIL_ON),@$(MAKE) --no-print-directory guard-check)
	$(COMPOSE) $(APP_PROFILES) up -d

guard-check: ## Koşu ayrıntısı açıkken: guard-service'in kasadaki belirteçleri tam mı, yeni imajdan tek seferlik konteynerde (kapalıyken bir şey yapmaz)
	$(if $(RUN_DETAIL_ON),$(COMPOSE) up -d --wait openbao)
	$(if $(RUN_DETAIL_ON),@$(COMPOSE) run --rm --no-deps -T guard-service python - < host/guard_check.py,@echo ">> guard-check: koşu ayrıntısı kapalı, denetim yok")

up-app: check-env sandbox-image ## Uygulama konteynerleri + sandbox kümesi (k3s, sandbox-service, vekil) [+ telefon: TELEPHONY_ENABLED] → http://portal.localhost:8088
	$(if $(RUN_DETAIL_ON),$(COMPOSE) build portal-api)
	$(if $(RUN_DETAIL_ON),@$(MAKE) --no-print-directory guard-check)
	$(COMPOSE) $(APP_PROFILES) up -d --build
	$(MAKE) --no-print-directory sandbox-cluster-up sandbox-cluster-service

sandbox-image: ## Sandbox imajları (ADR-042, ADR-078): python + kilitli paketler, tarayıcı; kümeye sandbox-cluster-images
	$(COMPOSE) --profile build build sandbox-image sandbox-browser-image

sandbox-cluster-up: check-env ## Sandbox kümesi (M1): k3s + agent-sandbox + temel nesneler; imajlar yüklenir
	@if [ "$(SANDBOX_RUNTIME_CLASS)" = gvisor ] && [ ! -x "$${GVISOR_DIR:-/opt/hisar/gvisor}/runsc" ]; then \
		echo "SANDBOX_RUNTIME_CLASS=gvisor ama $${GVISOR_DIR:-/opt/hisar/gvisor}/runsc yok: önce make sandbox-init"; exit 1; fi
	$(COMPOSE) --profile app up -d --wait sandbox-k8s
	$(MAKE) --no-print-directory sandbox-cluster-images
	@# Yayın manifestinde istek yok (BestEffort): öncelik + istek (bellek baskısında sandbox'lardan önce ölmesin);
	@# metrik portu (8080) Prometheus'a duyurulur (API sunucusu üzerinden kazınır)
	$(COMPOSE) exec -T sandbox-k8s kubectl -n agent-sandbox-system patch deploy agent-sandbox-controller -p \
		'{"spec":{"template":{"metadata":{"annotations":{"prometheus.io/scrape":"true","prometheus.io/port":"8080"}},"spec":{"priorityClassName":"hisar-sandbox-system","containers":[{"name":"agent-sandbox-controller","resources":{"requests":{"cpu":"50m","memory":"128Mi"}}}]}}}}' >/dev/null
	$(COMPOSE) exec -T sandbox-k8s kubectl -n agent-sandbox-system rollout status deploy/agent-sandbox-controller --timeout=180s
	@# Prometheus'un salt okunur belirteci + küme CA'sı (değer basılmaz; yalnızca sandboxk8sscrape volume'unda)
	@$(COMPOSE) exec -T sandbox-k8s sh -c 'for i in $$(seq 1 30); do \
		t=$$(kubectl -n hisar-monitoring get secret prometheus-token -o jsonpath="{.data.token}" 2>/dev/null); \
		[ -n "$$t" ] && break; sleep 1; done; [ -n "$$t" ] || exit 1; \
		umask 022; echo "$$t" | base64 -d > /var/lib/hisar-scrape/token && \
		cp /var/lib/rancher/k3s/server/tls/server-ca.crt /var/lib/hisar-scrape/ca.crt' && echo ">> Prometheus belirteci yazıldı"

sandbox-cluster-images: sandbox-image ## Sandbox ve sandboxd imajlarını kümenin containerd'sine yükler
	$(COMPOSE) --profile build build sandboxd-image
	@for img in $${SANDBOX_IMAGE:-hisar-sandbox:4} $${SANDBOX_BROWSER_IMAGE:-hisar-sandbox-browser:3} hisar-sandboxd:v1.0.6; do \
		echo ">> $$img → sandbox-k8s"; \
		docker save $$img | $(COMPOSE) exec -T sandbox-k8s ctr -n k8s.io images import - >/dev/null || exit 1; \
	done

sandbox-cluster-service: check-env ## M1: sandbox-service + çıkış vekili kümeye (imaj, belirteç Secret'ları, Deployment)
	docker save hisar-backend:local | $(COMPOSE) exec -T sandbox-k8s ctr -n k8s.io images import - >/dev/null
	@agent=$$(sed -n 's/^SANDBOX_TOKEN_AGENT=\([^ #]*\).*/\1/p' .env); \
		runs=$$(sed -n 's/^SANDBOX_TOKEN_RUNS=\([^ #]*\).*/\1/p' .env); \
		egress=$$(sed -n 's/^SANDBOX_EGRESS_SECRET=\([^ #]*\).*/\1/p' .env); \
		jwks=$$(cd ../backend && COMPOSE="$(COMPOSE)" uv run python ../infra/openbao/bao_admin.py jwks sandbox-agent sandbox-runs); \
		test -n "$$agent" -a -n "$$runs" -a -n "$$egress" -a -n "$$jwks" || \
			{ echo "SANDBOX_TOKEN_AGENT / SANDBOX_TOKEN_RUNS / SANDBOX_EGRESS_SECRET .env'de ya da iş anahtarları kasada yok (make env-sync, make bao-bootstrap)"; exit 1; }; \
		$(COMPOSE) exec -T sandbox-k8s kubectl -n hisar-sandbox create secret generic sandbox-service \
		--from-literal=token-agent="$$agent" --from-literal=token-runs="$$runs" \
		--from-literal=egress="$$egress" \
		--dry-run=client -o yaml | \
		$(COMPOSE) exec -T sandbox-k8s kubectl apply -f - >/dev/null; \
		$(COMPOSE) exec -T sandbox-k8s kubectl -n hisar-sandbox create configmap sandbox-service \
		--from-literal=runtime_class="$(SANDBOX_RUNTIME_CLASS)" --from-literal=job_jwks="$$jwks" \
		--dry-run=client -o yaml | \
		$(COMPOSE) exec -T sandbox-k8s kubectl apply -f - >/dev/null; \
		$(COMPOSE) exec -T sandbox-k8s kubectl -n sandbox-egress create secret generic sandbox-egress \
		--from-literal=secret="$$egress" --dry-run=client -o yaml | $(COMPOSE) exec -T sandbox-k8s kubectl apply -f - >/dev/null
	@# Temel nesneler (RBAC, ilkeler): k3s dosyayı açılışta uygular; güncellenen dosyayı çalışan konteyner görmez
	$(COMPOSE) exec -T sandbox-k8s kubectl apply -f - < sandbox/k8s/hisar-base.yaml
	$(COMPOSE) exec -T sandbox-k8s kubectl apply -f - < sandbox/k8s/sandbox-egress.yaml
	$(COMPOSE) exec -T sandbox-k8s kubectl apply -f - < sandbox/k8s/sandbox-service.yaml
	$(COMPOSE) exec -T sandbox-k8s kubectl -n sandbox-egress rollout restart deploy/sandbox-egress >/dev/null
	$(COMPOSE) exec -T sandbox-k8s kubectl -n hisar-sandbox rollout restart deploy/sandbox-service >/dev/null
	$(COMPOSE) exec -T sandbox-k8s kubectl -n sandbox-egress rollout status deploy/sandbox-egress --timeout=180s
	$(COMPOSE) exec -T sandbox-k8s kubectl -n hisar-sandbox rollout status deploy/sandbox-service --timeout=180s

sandbox-browser-check: ## Tarayıcılı sandbox denemeleri (TA, ADR-078): izinli / izinsiz alan adı, düz HTTP ve loopback (snapshot + vekil günlüğü sayımı), şemalar, sürme; sunucuda gVisor ile
	@# GGI 4c: imaj ortamında Playwright'ın loopback'i vekile zorlamasını kapatan ayar olmamalı (betik agent-service'te koşar)
	@img=$${SANDBOX_BROWSER_IMAGE:-hisar-sandbox-browser:3}; \
	env=$$(docker image inspect --format '{{json .Config.Env}}' $$img) || exit 1; \
	case "$$env" in *PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK*) \
		echo "SAPMA  $$img ortamında PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK var"; exit 1;; esac; \
	echo "tamam  imaj ortamında loopback atlatma ayarı yok        $$img"; \
	chromium=$$(docker image inspect --format '{{index .Config.Labels "hisar-sandbox-browser.chromium"}}' $$img) || exit 1; \
	[ -n "$$chromium" ] || { echo "SAPMA  $$img etiketinde Chromium sürümü yok"; exit 1; }; \
	echo "tamam  Chromium sürümü (imaj etiketi)     $$chromium"
	@# GGI 4f: betiğin çıktısı dosyaya (boru yok, çıkış kodu korunur), sonra stdout'a; vekil günlüğü sayımı (destekleyici
	@# kanıt) ana makinede kubectl ile. Biri bile SAPMA ise çıkış 0 değil.
	@N=$$(python3 -c 'import uuid;print(uuid.uuid4())'); out=$$(mktemp); \
	trap '$(call bounded,90)$(COMPOSE) exec -T sandbox-k8s kubectl delete namespace kurum-$$(echo $$N | tr -d -) --wait=false --ignore-not-found --request-timeout=60s </dev/null >/dev/null; rm -f "$$out"' EXIT; \
	$(COMPOSE) exec -T agent-service python - $$N < sandbox/k8s_browser_check.py > "$$out"; check=$$?; \
	cat "$$out"; \
	COMPOSE="$(COMPOSE)" python3 sandbox/egress_denials.py $$N "$$out"; count=$$?; \
	[ $$check -eq 0 ] && [ $$count -eq 0 ]

security-scan: ## Güvenlik taraması (GT, ADR-079): pip-audit, npm audit, Trivy (depo + imajlar), Semgrep, ruff S → evals/reports/guvenlik/
	bash security/scan.sh

sandbox-cluster-down: ## Sandbox kümesini durdurur (durum korunur); silmek için: docker volume rm <proje>_sandboxk8s
	$(COMPOSE) --profile app stop sandbox-k8s

drill-restart: ## SG F2 P3: yeniden başlatma tatbikatı — koşu sürerken işçi + agent-service, sonra kasa (make drill-restart t=<kurum> a=<asistan>)
	@test -n "$(t)" -a -n "$(a)" || { echo "kullanım: make drill-restart t=<kurum kısa adı> a=<yayımlanmış asistan>"; exit 2; }
	python3 drill/restart_drill.py $(t) $(a)

sandbox-check: ## Sandbox kaçış, ağ ve sohbet dosyası arşivi denemeleri (ADR-042, CAK); make up-app sonrası, sunucuda gVisor ile de
	COMPOSE="$(COMPOSE)" python3 sandbox/k8s_escape_check.py $${SANDBOX_IMAGE:-hisar-sandbox:4}
	@N=$$(python3 -c 'import uuid;print(uuid.uuid4())'); W=$$(python3 -c 'import uuid;print(uuid.uuid4())'); \
	ns(){ echo kurum-$$(echo $$1 | tr -d -); }; \
	cleanup(){ $(call bounded,90)$(COMPOSE) exec -T sandbox-k8s kubectl delete namespace $$(ns $$N) $$(ns $$W) \
	  --wait=false --ignore-not-found --request-timeout=60s </dev/null >/dev/null; }; trap cleanup EXIT; \
	$(COMPOSE) exec -T agent-service python - $$N < sandbox/k8s_network_check.py && \
	$(COMPOSE) exec -T agent-service python - $$W < sandbox/k8s_workspace_check.py

sandbox-load-check: ## Kod çalıştırma yük ve çökme denemesi (CAK): 30 iş × 3, çökme, yalıtım; kendi deneme kurumuyla [n=<iş>]; sakin saatte
	COMPOSE="$(COMPOSE)" python3 sandbox/load_check.py $(or $(n),30)

sandbox-init: ## SUNUCU: gVisor (runsc, sabit sürüm) /opt/hisar/gvisor'a; k3s'e compose.gvisor.yml bağlar (root; Docker'a dokunmaz)
	@test "$$(uname -s)" = Linux || { echo "sandbox-init yalnızca Linux sunucuda (yerelde runc, yalıtım zayıf)"; exit 1; }
	sudo sh scripts/sandbox-init.sh

eval-search: ## Arama değerlendirmesi: Recall@8 / MRR (geçici Postgres + gerçek gömme; make up gerekir)
	cd ../backend && $(EVAL_PY) ../evals/search/run_eval.py

eval-long: ## Uzun doküman: parça kalitesi + Recall@8 / MRR (kanıtla; make up gerekir)
	cd ../backend && $(EVAL_PY) ../evals/search/run_long.py

eval-setup: ## Şablon değerlendirmesi kurulumu (H19): make eval-setup s=<kurum> t=hr-policy [new=1 | rm=1]; anahtar → .env EVAL_API_KEY
	cd ../evals/search/corpus && COPYFILE_DISABLE=1 tar -cf - *.md | (cd $(CURDIR) && $(COMPOSE) exec -T portal-api \
		python -m apps.ops_api.cli eval-setup $(s) $(t) $(if $(new),--new-key,) $(if $(rm),--remove,))

eval-assistant: ## Asistan şablonu değerlendirmesi (genel API; önce make eval-setup): make eval-assistant t=hr-policy [n=5] → evals/reports/
	cd ../backend && EVAL_COMPOSE="$(COMPOSE)" $(EVAL_PY) ../evals/assistants/run_eval.py $(t) $(if $(n),-n $(n),)

eval-voice-outcome: ## Görüşme sonucu ölçümü (GS, ADR-100; gerçek yol: iç uç → voice-worker → dış okuma; önce make eval-setup) → evals/reports/
	cd ../backend && EVAL_COMPOSE="$(COMPOSE)" $(EVAL_PY) ../evals/voice_outcome/run_outcome.py

eval-tools: ## Araç seçimi ölçümü (ADR-048): Recall@1/3/8, MRR, eşik → evals/reports/ (make up gerekir)
	cd ../backend && $(EVAL_PY) ../evals/tools/run_eval.py

eval-harness: ## Harness güvenilirliği (ADR-050, SB): boş cevap, geçersiz argüman, sahte dosya, yedek model; make eval-harness [r=3] [n=45] [k=file]
	cd ../backend && $(EVAL_PY) ../evals/harness/run_eval.py $(if $(r),-r $(r),) $(if $(n),-n $(n),) $(if $(k),-k $(k),)

eval-patterns: ## İş biçimi ölçümü (AM1): sıra, yasak araç, bilgi; uzun görev ve uzun sohbet; make eval-patterns [r=2] [k=okuma_yazma|uzun] [runs=10] [long=0] [path=engine|orchestrator|single|delegate] [mode=auto|always] (single/delegate)
	cd ../backend && $(EVAL_PY) ../evals/patterns/run_eval.py $(if $(r),-r $(r),) $(if $(k),-k $(k),) $(if $(runs),--runs $(runs),) $(if $(filter 0,$(long)),--no-long,) $(if $(path),--path $(path),) $(if $(mode),--mode $(mode),)

eval-retrieval: ## Arama kipi ölçümü (RM): sohbette arama, bilgi sorusunda arama, tuzakta uydurma; make eval-retrieval [r=3] [mode=auto|always] (virgülle birden çok)
	cd ../backend && $(EVAL_PY) ../evals/patterns/run_retrieval.py $(if $(r),-r $(r),) $(if $(mode),--mode $(mode),)

eval-compaction: ## Bağlam sıkıştırma ölçümü (BG): özet tutma, araç çıktısına geri dönüş, önek oranı; make eval-compaction [r=3] [g=retention|recall]
	cd ../backend && $(EVAL_PY) ../evals/compaction/run_eval.py $(if $(r),-r $(r),) $(if $(g),-g $(g),)

eval-memory: ## Bellek ölçümü (AM5): hatırlama, kişi ayrımı, hassas veri, sayfa talimatı, silme; make eval-memory [r=3]
	cd ../backend && $(EVAL_PY) ../evals/patterns/run_memory.py $(if $(r),-r $(r),)

eval-fabrication: ## Bilgi uydurma ölçümü (UY): uydurma, bilgi korunması, taslak; make eval-fabrication [r=3]
	cd ../backend && $(EVAL_PY) ../evals/patterns/run_fabrication.py $(if $(r),-r $(r),)

eval-skills: ## Skill seçimi ölçümü (KA): 20 ve 6 skill'li asistan, doğru seçim, jeton; make eval-skills [r=3]
	cd ../backend && $(EVAL_PY) ../evals/patterns/run_skills.py $(if $(r),-r $(r),)

eval-tool-design: ## Araç tasarımı ölçümü (AM4): şemaya uymayan argüman, hatadan toparlanma; make eval-tool-design [r=3]
	cd ../backend && $(EVAL_PY) ../evals/patterns/run_tool_design.py $(if $(r),-r $(r),)

eval-tool-catalog: ## Araç kataloğu özeti (AM4): sistem başına araç ve şema jetonu; kurum ve içerik yazmaz, yalnızca okur
	@$(COMPOSE) exec -T postgres psql -U hisar -d hisar -c "SELECT coalesce(c.catalog_slug, 'ozel') AS sistem, count(DISTINCT c.id) AS baglanti, count(*) AS arac, round(avg(t.schema_tokens)) AS ort_jeton, max(t.schema_tokens) AS en_buyuk, sum(t.schema_tokens) / count(DISTINCT c.id) AS baglanti_basi_toplam FROM mcp_tools t JOIN mcp_connections c ON c.tenant_id = t.tenant_id AND c.id = t.connection_id WHERE c.status = 'approved' AND t.name = ANY(c.enabled_tools || c.write_tools) GROUP BY 1 ORDER BY 6 DESC"

eval-guard: ## Anlamsal koruma ölçümü: make eval-guard c=keyword | c=llm:hisar-qwen2.5-14b [n=20] → evals/reports/
	cd ../backend && $(EVAL_PY) ../evals/guardrails/run_eval.py $(c) $(if $(n),-n $(n),)

eval-projects: ## Kişisel projeler ölçümü (KPE): make eval-projects s=<kurum> u=https://<portal>/api [n=] [r=] [force=1] [dry=1]; çerez stdin'den sorulur (ekrana basılmaz; echo | make yasak) → evals/reports/
	@test -n "$(s)" || { echo "kullanım: make eval-projects s=<kurum kısa adı> u=https://<portal>/api [n=] [r=] [force=1] [dry=1]"; exit 2; }
	cd ../backend && $(EVAL_PY) ../evals/projects/run_eval.py $(s) $(if $(u),--base $(u),) $(if $(n),-n $(n),) $(if $(r),-r $(r),) $(if $(force),--force,) $(if $(dry),--dry-run,)

traefik-config: ## Üretim: .env'den traefik/traefik.prod.yml (TLS + Let's Encrypt + öndeki cihaza güven; ADR-035)
	@python3 traefik/render_prod.py

traefik-acme-reset: ## Üretim: Let's Encrypt kayıtlarını sil (staging → production geçişinde); sertifika yeniden alınır
	$(COMPOSE) --profile app stop traefik
	$(COMPOSE) --profile app run --rm --no-deps --entrypoint sh traefik -c 'rm -f /letsencrypt/acme.json'
	$(COMPOSE) --profile app up -d traefik

host-firewall: ## UYGULAMA SUNUCUSUNDA: Docker port güvenlik duvarı (80/443 yalnızca WAF/LB, 3100 yalnızca GPU; sudo)
	sudo bash host/docker-firewall.sh install app

gpu-firewall: ## GPU SUNUCUSUNDA: model + izleme portları yalnızca uygulama sunucusuna (.env.gpu APP_HOST_IP; sudo)
	sudo bash host/docker-firewall.sh install gpu

firewall-status: ## Docker port güvenlik duvarı kuralları ve sayaçları (iki sunucuda da)
	sudo bash host/docker-firewall.sh status

proxy-test: ## Ters proxy izin listesi regresyon testi (çalışan app profiline karşı; 3. tur Z1)
	@bash traefik/check-routes.sh

down-app: ## Uygulama profilindeki bütün servisleri durdur (çekirdeğe dokunmaz; liste compose'dan, host/compose_services.py)
	@set -euo pipefail; out=$$($(COMPOSE) --profile app config --format json | python3 host/compose_services.py app) || exit 1; test -n "$$out" || exit 1; read -r -a names <<<"$${out//$$'\n'/ }"; $(COMPOSE) stop "$${names[@]}"
	@# telefon profili ayar ne olursa olsun durur (kapatılmış ama çalışan Asterisk kalmasın)
	@set -euo pipefail; out=$$($(COMPOSE) --profile telephony config --format json | python3 host/compose_services.py telephony) || exit 1; test -n "$$out" || exit 1; read -r -a names <<<"$${out//$$'\n'/ }"; $(COMPOSE) stop "$${names[@]}"

up-all: check-env ## Çekirdek + app + observability + monitoring [+ telefon: TELEPHONY_ENABLED]
	$(if $(RUN_DETAIL_ON),$(COMPOSE) build portal-api)
	$(if $(RUN_DETAIL_ON),@$(MAKE) --no-print-directory guard-check)
	$(COMPOSE) $(APP_PROFILES) --profile observability --profile monitoring up -d --build

down: ## Durdur (veri korunur)
	$(COMPOSE) --profile observability down

restart: down up ## Yeniden başlat

logs: ## Canlı log (make logs s=litellm)
	$(COMPOSE) logs -f $(s)

ps: ## Durum
	$(COMPOSE) ps

migrate: ## Alembic göçleri + DBOS tabloları (DBOS'un kendi göç aracı, dbos şeması; H17) + modül rolleri (SG F1.5)
	cd ../backend && uv run alembic upgrade head && uv run python -m scripts.dbos_migrate
	@$(MAKE) --no-print-directory db-module-roles

crypto-rewrap: ## SG F1.7: kalıcı şifreli kayıtları kasanın güncel biçimine çevir (yeniden uygulanabilir; make crypto-rewrap check=1 yalnızca sayar)
	$(COMPOSE) exec -T portal-api python -m apps.portal_api.cli crypto-rewrap $(if $(check),--check,)

kc-provisioner: ## YT1: kurum realm'lerini açan master istemcisi (hisar-provisioner, create-realm, kasada imzalı kimlik)
	@(cd ../backend && COMPOSE="$(COMPOSE)" uv run python ../infra/openbao/bao_admin.py jwks ops-provisioner) | \
		$(COMPOSE) exec -T keycloak bash /opt/keycloak/data/import/ensure-provisioner.sh

kc-setup-email: ## YT1: parola belirleme e-postasını yeniden gönder (make kc-setup-email t=<kurum> u=<e-posta>; SMTP düzelince)
	@test -n "$(t)" -a -n "$(u)" || { echo "kullanım: make kc-setup-email t=<kurum> u=<e-posta>"; exit 2; }
	$(OPS_CLI) realms-setup-email --tenant $(t) --user $(u)

kc-sync-realms: ## YT1: bütün kurum realm'lerine şablonu ve izin kataloğunu uygula (yeniden uygulanabilir; değişiklik raporu)
	$(OPS_CLI) realms-sync $(if $(t),--tenant $(t),)

db-module-roles: ## SG F1.5: hisar_m_<modül> rolleri ve yetkileri (ANAYASA §2'den; yeniden uygulanabilir, süper kullanıcıyla)
	@(cd ../backend && uv run python -m scripts.db_roles sql) | \
		$(COMPOSE) exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 -q -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
	@# hisar_app giriş yapmaz (TL 2026-11-17): yalnızca yetki şablonu; var olan kurulumda da kapatılır
	@echo "ALTER ROLE hisar_app NOLOGIN PASSWORD NULL;" | \
		$(COMPOSE) exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 -q -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
	@echo ">> modül rolleri uzlaştırıldı (hisar_m_*); hisar_app girişsiz"

db-service-roles: ## Altyapı servislerine süper kullanıcı olmayan DB rolleri (idempotent; var olan kurulum, Z5)
	$(COMPOSE) exec -T postgres bash /docker-entrypoint-initdb.d/02-service-roles.sh

lint: ## Python kod denetimi (ruff: backend + evals; kurallar backend/pyproject.toml)
	cd ../backend && uv run ruff check . && uv run ruff check --config pyproject.toml ../evals

test: ## Backend testleri (geçici Postgres konteyneri, canlı DB'ye dokunmaz)
	cd ../backend && uv run pytest -q
test-live: ## Canlı yığına karşı uçtan uca testler (yalnızca yerel: make up + up-app, kasada live-tests kimliği)
	@cd ../backend && COMPOSE="$(COMPOSE)" python3 ../infra/openbao/bao_admin.py with-db-creds -- uv run pytest -q -m live
limits: ## Kiracının etkin kısıtları (make limits t=<tenant_id>)
	$(OPS_LIMITS) show $(t)

limit-set: ## Kiracı kısıtı değiştir (make limit-set t=<id> k=<anahtar> v=<değer> r="<gerekçe>"); team_* LiteLLM'e de
	$(OPS_LIMITS) set $(t) $(k) $(v) --reason "$(r)"
	@case "$(k)" in team_*) $(OPS_CLI) limits-sync --tenant $(t) ;; esac
limit-reset: ## Kiracı kısıtını varsayılana döndür (make limit-reset t=<id> k=<anahtar> r="<gerekçe>")
	$(OPS_LIMITS) reset $(t) $(k) --reason "$(r)"
	@case "$(k)" in team_*) $(OPS_CLI) limits-sync --tenant $(t) ;; esac
limits-sync: ## limits.toml team_tpm/team_rpm değişince tüm kurum takımlarına yaz (Y12)
	$(OPS_CLI) limits-sync

mcp-pending: ## Onay bekleyen MCP bağlantıları (ADR-021)
	$(OPS_CLI) mcp-pending

mcp-approve: ## MCP bağlantısını onayla: make mcp-approve id=<bağlantı-id>
	$(OPS_CLI) mcp-approve $(id)

mcp-reject: ## MCP bağlantısını reddet: make mcp-reject id=<bağlantı-id> r="<gerekçe>"
	$(OPS_CLI) mcp-reject $(id) --reason "$(r)"

marketplace-keys: ## Pazaryeri mühür anahtarları (MP): gizli anahtar yoksa üretilip kasaya yazılır, açık anahtar .env'e
	cd ../backend && COMPOSE="$(COMPOSE)" uv run python -m scripts.marketplace_keys

package-publish: ## Ajan paketini yayımla (make package-publish p=<paket>; catalog/marketplace/<paket>)
	$(OPS_CLI) package-publish $(p)

assistant-export: ## Kurum asistanını katalog şablonu olarak al (SD; kurumun izniyle): make assistant-export s=<kurum> [a=<asistan>] r="<gerekçe>" [v=<sürüm>]
	@$(if $(a),mkdir -p ../catalog/gelen && ,)$(OPS_CLI) assistant-export $(s) $(a) --reason "$(r)" $(if $(v),--version $(v),) \
		$(if $(a),--out - > ../catalog/gelen/$(a).yaml,)

jobs-drain: ## Kuyruk boşaltma (ADR-096; update.sh): zamanlamalar duraklar, işler biter [timeout=<sn>]; duraklatılanlar stdout'a JSON
	@$(OPS_RUN) apps.ops_api.cli jobs drain $(if $(timeout),--timeout $(timeout),)

jobs-resume: ## Duraklatılan zamanlamaları sürdür (adlar stdin'den, satır başına bir) ve etkin olduğunu doğrula
	@$(OPS_RUN) apps.ops_api.cli jobs resume-schedules

tenant-pending: ## Onay bekleyen başvurular
	$(OPS_CLI) pending

tenant-list: ## Tüm kiracılar (make tenant-list st=active)
	$(OPS_CLI) list $(if $(st),--status $(st))

tenant-approve: ## Başvuruyu onayla ve kur (make tenant-approve s=<slug>)
	$(OPS_CLI) approve $(s)

tenant-reject: ## Başvuruyu reddet (make tenant-reject s=<slug> r="<gerekçe>")
	$(OPS_CLI) reject $(s) --reason "$(r)"

tenant-resume: ## Yarıda kalan kurulumu tamamla (make tenant-resume s=<slug>)
	$(OPS_CLI) resume $(s)

tenant-suspend: ## Kiracıyı askıya al; anahtarlar anında durur (make tenant-suspend s=<slug> r="<gerekçe>")
	$(OPS_CLI) suspend $(s) --reason "$(r)"

tenant-reactivate: ## Askıyı kaldır (make tenant-reactivate s=<slug>)
	$(OPS_CLI) reactivate $(s)

telephony-tls: ## Telefon (TEL): Asterisk'in SIP TLS anahtarı + öz imzalı sertifikası (EC P-256, 825 gün, SAN = .env TELEPHONY_ADDRESS) kasaya; anahtar ekrana ve diske yazılmaz, softphone için SHA-256 parmak izi basılır
	@set -euo pipefail; addr=$$(sed -n 's/^TELEPHONY_ADDRESS=\([^ #]*\).*/\1/p' .env); \
	[[ $$addr =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$$ ]] || { echo "HATA: .env TELEPHONY_ADDRESS (softphone'un ulaştığı sunucu IP'si) yok ya da geçersiz"; exit 1; }; \
	key=$$(openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256); \
	crt=$$(printf '%s\n' "$$key" | openssl req -new -x509 -key /dev/stdin -days 825 -subj /CN=hisar-telefon -addext "subjectAltName=IP:$$addr"); \
	printf '%s\n' "$$key" | COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py set TELEPHONY_TLS_KEY; \
	printf '%s\n' "$$crt" | COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py set TELEPHONY_TLS_CERT; \
	echo ">> softphone'da sunucu sertifikasının parmak izi (kontrol listesine):"; printf '%s\n' "$$crt" | openssl x509 -noout -fingerprint -sha256; \
	echo ">> Asterisk sertifikayı açılışta okur (yan konteyner 60 sn içinde yazar): $(COMPOSE) --profile telephony restart asterisk"

ingest-key: ## Sistem indeksleme anahtarı (yalnızca embedding; docs/05): üretilir, doğrudan kasaya yazılır (ekrana basılmaz)
	@$(OPS_CLI) ingest-key | COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py set SYSTEM_INGEST_KEY


log-forget: ## KVKK silme talebi: Loki'den bir değeri (userId, e-posta, IP) içeren satırları sil — make log-forget v=<değer>
	@test -n "$(v)" || { echo "kullanım: make log-forget v=<userId|e-posta|IP>"; exit 2; }
	@curl -fsS -X POST -G http://127.0.0.1:3100/loki/api/v1/delete \
	  --data-urlencode 'query={service=~".+"} |= "$(v)"' --data-urlencode start=$$(( $$(date +%s) - 400 * 86400 )) --data-urlencode end=$$(date +%s)
	@echo ">> silme isteği alındı; compactor iptal süresinden (24 saat) sonra uygular. Durum: make log-forget-status"

log-forget-status: ## Loki silme isteklerinin durumu (received | processed)
	@curl -fsS http://127.0.0.1:3100/loki/api/v1/delete | python3 -c 'import sys,json; [print(r["status"], r["start_time"], r["end_time"], "(sorgu gizli)") for r in json.load(sys.stdin)]'
backup: ## Yedek: Postgres (roller + her DB) + nesne deposu + manifest; BACKUP_PASSPHRASE varsa şifreli (docs/08 › Yedekleme)
	bash backup/backup.sh

backup-verify: ## Yedeği geçici Postgres'e geri yükleyip sayıları karşılaştır; canlıya dokunmaz (make backup-verify [b=<zaman>])
	bash backup/verify.sh $(b)

clean: ## Durdur ve volume'ları sil (VERİ GİDER)
	$(COMPOSE) --profile observability down -v

nuke: clean ## clean + imajları da sil
	$(COMPOSE) --profile observability down -v --rmi local
	@echo ">> Ortam tamamen kaldırıldı."

bao-init: ## SG F1: kasayı ilk kez kur — kurtarma anahtarları + kök belirteci infra/secrets/openbao-init.json (600), ekrana basılmaz
	@COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py init

bao-bootstrap: ## SG F1: motorlar, denetim kaydı, servis politikaları ve AppRole'ler (openbao/services.toml; yeniden uygulanabilir)
	@COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py bootstrap

bao-import: ## SG F1: servis sırlarını openbao/services.toml şablonlarıyla .env'den kasaya yaz (yeniden uygulanabilir; sonra make up-app)
	@COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py import

secret-rotate: ## SG F1: uygulama sırrını yenile (make secret-rotate name=<AD>; services.toml [shared]); sonra make up-app
	@test -n "$(name)" || { echo "kullanım: make secret-rotate name=<AD>"; exit 2; }
	@COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py rotate $(name)

secret-retire: ## SG F2 P2: döndürme örtüşmesini bitir — eski servis belirteci geçersiz (make secret-retire name=<AD>)
	@test -n "$(name)" || { echo "kullanım: make secret-retire name=<AD>"; exit 2; }
	@COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py retire $(name)

bao-env-prune: ## SG F1: uygulama sırlarını .env'den sil (önce kasada olduklarını doğrular)
	@COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py env-prune

bao-identities: ## SG F1: servis kimliklerinin gizli değerini yenile (sonra make up-app)
	@COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py identities

bao-status: ## SG F1: kasanın durumu (kurulu mu, kilitli mi)
	@$(COMPOSE) exec -T openbao bao status || true

bao-snapshot: ## SG F1: kasanın anlık görüntüsü → backups/ (kilit anahtarı ayrı saklanır)
	@COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py snapshot

bao-seal-export: ## SG F1: kilit anahtarının parolayla şifreli emaneti → secrets/ (iki ayrı çevrimdışı yere taşı)
	@cd ../backend && COMPOSE="$(COMPOSE)" uv run python ../infra/openbao/bao_admin.py seal-export

bao-restore-verify: ## SG F1: tatbikat — son anlık görüntüyü emanetteki anahtarla geçici kasada aç (ayda bir; canlıya dokunmaz)
	@cd ../backend && COMPOSE="$(COMPOSE)" uv run python ../infra/openbao/bao_admin.py restore-verify

bao-root-revoke: ## SG F1: kök belirtecini iptal et (iş bitince)
	@COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py root-revoke

bao-root: ## SG F1: kurtarma anahtarlarıyla yeni kök belirteci (kurulum dosyasına)
	@COMPOSE="$(COMPOSE)" python3 openbao/bao_admin.py root-generate

models: ## models.toml → GPU vLLM servisleri (compose.gpu.models.yml, ADR-026); sonra make models-sync
	cd ../backend && uv run python -m modules.inference.adapters.gpu_compose render

guardrails-sync: ## Eski kurum koruyucularını (hisar-<kurum>, -sagla) ve politikalarını LiteLLM'den siler (KS; tek seferlik, yeniden uygulanabilir)
	$(OPS_CLI) guardrails-sync

litellm-settings: ## Model geçidi ayarı (AKS): elle anahtar değeri kapalı — LiteLLM'in kendi PATCH /update/ui_settings ucu, yeniden uygulanabilir
	@# Ayar config.yaml'dan okunmaz, LiteLLM veritabanında (LiteLLM_UISettings). İstek geçidin konteynerinden, kendi
	@# LITELLM_MASTER_KEY'iyle: ana anahtar komut satırına ve ana makine kabuğuna düşmez, .env okunmaz. Yanıt basılmaz.
	@# İstekler vekilsiz (ProxyHandler({})): konteynerde HTTP_PROXY=mcp-egress var; ana anahtar vekile gitmez.
	@ok=0; for i in $$(seq 1 60); do $(COMPOSE) exec -T litellm python3 -c 'import urllib.request as u; u.build_opener(u.ProxyHandler({})).open("http://127.0.0.1:4000/health/liveliness", timeout=5)' 2>/dev/null && { ok=1; break; }; sleep 2; done; \
	[ $$ok = 1 ] || { echo "HATA: LiteLLM 120 sn içinde hazır olmadı" >&2; exit 1; }
	@$(COMPOSE) exec -T litellm python3 -c 'import json, os, urllib.request as u; \
	h = {"Authorization": "Bearer " + os.environ["LITELLM_MASTER_KEY"], "Content-Type": "application/json"}; \
	o = u.build_opener(u.ProxyHandler({})); \
	q = lambda m, p, d=None: json.load(o.open(u.Request("http://127.0.0.1:4000" + p, data=d, headers=h, method=m), timeout=30)); \
	q("PATCH", "/update/ui_settings", json.dumps({"disable_custom_api_keys": True}).encode()); \
	ok = q("GET", "/get/ui_settings")["values"].get("disable_custom_api_keys") is True; \
	print("  LiteLLM: elle anahtar değeri kapalı (disable_custom_api_keys): yazıldı ve doğrulandı" if ok else "HATA: disable_custom_api_keys okunan değer true değil"); \
	raise SystemExit(0 if ok else 1)'

models-sync: ## models.toml değişince: LiteLLM modelleri (güncel fiyatla) + kurum takımlarının model izni + indeksleme anahtarı (yeniden uygulanabilir)
	$(OPS_CLI) models-sync

GPU_COMPOSE = docker compose --env-file .env.gpu -f compose.gpu.yml -f compose.gpu.models.yml
GPU_MODELS = docker compose --env-file .env.gpu -f compose.gpu.models.yml
# models.toml anahtarı → servis adı (render_gpu_compose ile aynı kural): qwen3.8-27b → vllm-qwen3-8-27b
gpu_services = $(shell python3 -c "import re,sys; print(' '.join('vllm-'+re.sub(r'[^a-z0-9]+','-',k) for k in sys.argv[1:]))" $(1))
# Tünel portları: yalnızca açık modeller (gpu/model_states.py; beklemedeki ve emekli model GPU'da çalışmaz)
GPU_PORTS = $(shell python3 gpu/model_states.py ports served)

# --- GPU kurulumu (docs/15): yerelde paket → sunucuda ön kontrol, indirme, kademeli açılış, duman testi ---

GPU_BUNDLE_FILES = infra/Makefile infra/models.toml infra/compose.gpu.yml infra/compose.gpu.models.yml \
  infra/.env.gpu.example infra/gpu infra/host/docker-firewall.sh infra/observability/alloy/gpu.alloy infra/observability/docker-api \
  docs/15-gpu-kurulum.md

gpu-bundle: ## YERELDE: GPU sunucusuna kopyalanacak paket (commit'lenmiş GPU dosyaları, sır yok) → ../dist/
	@cd .. && git diff --quiet HEAD -- $(GPU_BUNDLE_FILES) || { echo "HATA: GPU dosyalarında commit'lenmemiş değişiklik var (paket commit'ten üretilir)"; exit 1; }
	@mkdir -p ../dist
	@sha=$$(git rev-parse --short HEAD); out=../dist/hisar-gpu-$$sha.tar.gz; \
	(cd .. && git archive --format=tar.gz -o dist/hisar-gpu-$$sha.tar.gz HEAD $(GPU_BUNDLE_FILES)) && \
	(cd ../dist && shasum -a 256 hisar-gpu-$$sha.tar.gz > hisar-gpu-$$sha.tar.gz.sha256) && \
	echo "Paket: dist/hisar-gpu-$$sha.tar.gz  ($$(du -h $$out | cut -f1))" && cat ../dist/hisar-gpu-$$sha.tar.gz.sha256

gpu-preflight: ## GPU SUNUCUSUNDA: ön kontrol (sürücü, toolkit, disk, ağ, .env.gpu); hiçbir şeyi değiştirmez
	@bash gpu/preflight.sh

gpu-pull: ## GPU SUNUCUSUNDA: vLLM imajını çek (sabit özet) + kendi imajlarımızı kur (VoxCPM2) + GPU / CUDA uyumu
	$(GPU_MODELS) --profile tools pull --ignore-buildable
	$(GPU_MODELS) build
	$(GPU_MODELS) --profile tools run --rm gpu-test
	@echo "→ imajdaki PyTorch/CUDA sürücüyle çalışıyor mu (vLLM açılmadan uyumsuzluğu yakalar):"
	$(GPU_MODELS) --profile tools run --rm --entrypoint python3 gpu-test -c \
	  "import torch, vllm; ok=torch.cuda.is_available(); print('vllm', vllm.__version__, '| torch', torch.__version__, '| CUDA', torch.version.cuda, '| GPU erişimi', ok, '|', torch.cuda.get_device_name(0) if ok else '-'); raise SystemExit(0 if ok else 1)"

gpu-fetch: ## GPU SUNUCUSUNDA: ağırlıkları indir (açık + beklemedeki modeller), revizyona sabitle (make gpu-fetch [m="bge-m3 ..."])
	@bash gpu/fetch-models.sh $(m)

gpu-models-up: ## GPU SUNUCUSUNDA: yalnızca model servisleri, izleme yok (test aşaması; make gpu-models-up [m="bge-m3"])
	@test -f .env.gpu || { echo "HATA: .env.gpu yok. cp .env.gpu.example .env.gpu ve doldur."; exit 1; }
	@for d in $$(grep -oE '/models/[^ ]+$$' compose.gpu.models.yml | grep -v '^/models:' | sed 's#^/models/##'); do \
	  test -d /data/models/$$d || echo "UYARI: /data/models/$$d yok (make gpu-fetch)"; done
	$(GPU_MODELS) up -d $(call gpu_services,$(m))

gpu-smoke: ## Her modele doğrudan istek (GPU'da: make gpu-smoke; yerelden tünelle: make gpu-smoke host=127.0.0.1 [m=...])
	@SMOKE_HOST=$(host) python3 gpu/smoke.py $(m)

gpu-report: ## GPU SUNUCUSUNDA: ön kontrol + durum + MANIFEST + duman testi → ~/hisar-gpu-rapor-<tarih>.txt
	@out=$$HOME/hisar-gpu-rapor-$$(date +%Y%m%d-%H%M).txt; { \
	  echo "# Hisar GPU raporu $$(date -Is) — $$(git rev-parse --short HEAD 2>/dev/null)"; \
	  echo; echo "## Ön kontrol"; bash gpu/preflight.sh; \
	  echo; echo "## Servisler ve bellek"; $(GPU_MODELS) ps; nvidia-smi; \
	  echo; echo "## MANIFEST"; cat /data/models/MANIFEST.tsv; \
	  echo; echo "## Duman testi"; python3 gpu/smoke.py; \
	} 2>&1 | sed 's/\x1b\[[0-9;]*m//g' > $$out; echo "Rapor: $$out"

gpu-logs: ## GPU SUNUCUSUNDA: model servislerinin logu (make gpu-logs [m="qwen3.8-27b"])
	$(GPU_MODELS) logs --tail=200 -f $(call gpu_services,$(m))

gpu-tunnel: ## YERELDE: GPU portlarını SSH tüneliyle 127.0.0.1'e aç (make gpu-tunnel host=kullanici@sunucu [target=127.0.0.1])
	@test -n "$(host)" || { echo "kullanım: make gpu-tunnel host=kullanici@sunucu"; exit 1; }
	@echo "Tünel: $(GPU_PORTS) → $(host) ($(or $(target),127.0.0.1)). Kapatmak için Ctrl-C."
	ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
	  $(foreach p,$(GPU_PORTS),-L 127.0.0.1:$(p):$(or $(target),127.0.0.1):$(p)) $(host)

gpu-up: ## GPU SUNUCUSUNDA (üretim): model servisleri + izleme (alloy, dcgm, node-exporter); dosyadan çıkan (kapatılan) modelin servisi kaldırılır; .env.gpu tam dolu
	@test -f .env.gpu || { echo "HATA: .env.gpu yok. cp .env.gpu.example .env.gpu ve doldur."; exit 1; }
	@grep -qE '^DCGM_EXPORTER_TAG=[0-9][A-Za-z0-9._-]*@sha256:[0-9a-f]{64}$$' .env.gpu || { \
	  echo "HATA: .env.gpu DCGM_EXPORTER_TAG etiket@sha256:özet olmalı (§7.14; .env.gpu.example)"; exit 1; }
	@for d in $$(grep -oE '/models/[^ ]+$$' compose.gpu.models.yml | grep -v '^/models:' | sed 's#^/models/##'); do \
	  test -d /data/models/$$d || { echo "HATA: /data/models/$$d yok (docs/15 › Aşama 2)"; exit 1; }; done
	$(GPU_COMPOSE) up -d --remove-orphans

gpu-ps: ## GPU SUNUCUSUNDA: servis durumu + bellek kullanımı (payları ölçmek için)
	$(GPU_MODELS) ps
	nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu,temperature.gpu --format=csv
	nvidia-smi --query-compute-apps=pid,used_memory --format=csv

gpu-down: ## GPU SUNUCUSUNDA: tüm GPU servislerini durdur (ağırlıklar diskte kalır)
	$(GPU_MODELS) down

gpu-check: ## UYGULAMA SUNUCUSUNDA: LiteLLM üzerinden her modele gerçek istek (sağlık) — models.toml adlarıyla
	@key=$$(sed -n 's/^LITELLM_MASTER_KEY=//p' .env); \
	curl -fsS -m 120 http://localhost:4000/health -H "Authorization: Bearer $$key" | python3 -c "import json,sys; d=json.load(sys.stdin); [print('SAĞLIKLI ', e.get('model')) for e in d.get('healthy_endpoints',[])]; [print('SORUNLU  ', e.get('model'), str(e.get('error',''))[:120]) for e in d.get('unhealthy_endpoints',[])]; sys.exit(1 if d.get('unhealthy_endpoints') else 0)"
