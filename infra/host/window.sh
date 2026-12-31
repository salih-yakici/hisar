# shellcheck shell=bash
# Kuyruk boşaltma ve bakım penceresi (ADR-096; docs/08 › Dağıtım akışı, › Geri alma). update.sh `source` eder;
# $INFRA'da, common.sh'tan sonra. Testler (backend/tests/test_update_plan.py) sahte dc / make / docker ile çağırır.
#
# Sıra (PLAN_MAINTENANCE=1; PLAN_DRAIN=1 pencereyi de açar): eski imaj kimliği kayda → ön derleme (eski kod
# çalışırken) → [kuyruk boşaltma] → durdurma → pencere içinde yedek → göç → kasa (bao-bootstrap; kasa değiştiyse
# bao-import, host/vault.sh) → kurum realm eşitlemesi (yeni imajdan, giriş kapalıyken) → make up-app (Traefik açılır) → [zamanlamalar sürdürülür ve doğrulanır] → kayıt silinir.
# Durdurma: uygulama profilindeki servisler adlarıyla (stop_app_services; adsız `stop` çekirdeği de durdurur).
# Hata dalları: 1.–3. madde arası tag_restore (boşaltmasız) ya da drain_restore; durdurmadan itibaren
# maintenance_restore. Devir tek deyimle (trap'siz an yok).
DRAIN_STATE=${DRAIN_STATE:-$INFRA/.drain-state.json}
WINDOW_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
BACKEND_IMAGE=hisar-backend:local
# Eski imaj ikinci etiketle tutulur: containerd imaj deposunda (Docker 29 varsayılanı) etiketi kalmayan imaj kaydı
# silinir ve `docker tag <kimlik>` onu bulamaz. Sonraki güncelleme etiketi taşır (elle geri dönüşte de kullanılır).
BACKEND_PREVIOUS=hisar-backend:previous

drain_state() { python3 "$WINDOW_DIR/drain_state.py" --file "$DRAIN_STATE" "$@"; }

rerun_hint() {  # [ek bayrak]: yarım kalan güncellemeyi sürdüren komut (RERUN: update.sh)
  [[ -n "${RERUN:-}" ]] || return 0
  echo "  Nedeni giderip bu komutla sürdür (bayraksız yeni koşu uygulamayı eski imajla bırakır):"
  if [[ -n "${1:-}" && " $RERUN " != *" $1 "* ]]; then echo "    $RERUN $1"; else echo "    $RERUN"; fi
}

update_stopped() {  # pencere dışında duran güncelleme; update.sh'in EXIT tuzağı (pencerenin kendi dalları aşağıda)
  local rc=$?
  [[ $rc == 0 ]] || rerun_hint
  exit "$rc"
}

stop_app_services() {  # yalnızca app profilli servisler; çekirdek (postgres, redis, openbao, keycloak …) açık kalır
  # Açık denetim: `||` bağlamında ve maintenance_restore'un `set +e`'si altında errexit yok; her hata noktası `|| return 1`
  local out names
  out=$(dc --profile app config --format json | python3 "$WINDOW_DIR/compose_services.py" app) \
    || return 1
  [[ -n $out ]] || return 1                        # boş adla `dc stop` etkin her servisi durdurur
  read -r -a names <<<"${out//$'\n'/ }"            # dizi (bash 3.2 ve 5'te; mapfile 3.2'de yok)
  (( ${#names[@]} > 0 )) || return 1
  dc stop "${names[@]}"
}

window_plan() {  # işaret dosyaları (affected.py) + bayraklar → PLAN_DRAIN / PLAN_MAINTENANCE
  if [[ ${FORCE_DRAIN:-0} == 1 ]]; then PLAN_DRAIN=1; fi
  if [[ ${FORCE_MAINTENANCE:-0} == 1 || ${PLAN_DRAIN:-0} == 1 ]]; then PLAN_MAINTENANCE=1; fi
  if [[ ${CLEAN:-0} == 1 ]]; then PLAN_DRAIN=0; PLAN_MAINTENANCE=0; fi       # temiz kurulum: veri zaten sıfırdan
  return 0
}

drain_state_guard() {  # güncellemenin başında: önceki güncelleme yarım kaldıysa hiçbir şey değişmeden dur
  [[ -f "$DRAIN_STATE" ]] || return 0
  if [[ ${CLEAN:-0} == 1 ]]; then
    echo "  Önceki güncellemenin durum kaydı var; temiz kurulumda silinecek ($DRAIN_STATE)."
    return 0
  fi
  if [[ ${RESUME_DRAIN_STATE:-0} == 1 ]]; then
    echo "  Önceki güncellemenin durum kaydı bilerek kullanılıyor (--resume-drain-state):"
    drain_state show | sed 's/^/    /'
    return 0
  fi
  echo "  Önceki bir güncelleme yarım kalmış: $DRAIN_STATE. Hiçbir şey değişmedi."
  drain_state show | sed 's/^/    /'
  echo "  Ya önce geri yüklemeyi tamamla (docs/08 › Geri alma) ve kaydı sil,"
  echo "  ya da aynı kaydı bilerek kullan: yarım kalan koşunun sonunda yazılan komut (GUNCELLE_… ile başlar)"
  echo "  ve --resume-drain-state (docs/08 › Yarım kalan güncelleme)"
  exit 1
}

record_old_image() {  # tek kayıt: ilk derlemeden önce bir kez; kayıt varsa (--resume-drain-state) dokunulmaz
  if [[ -n "$(drain_state image)" ]]; then
    return 0
  fi
  local id
  id=$(docker image inspect --format '{{.Id}}' "$BACKEND_IMAGE")
  docker tag "$id" "$BACKEND_PREVIOUS"
  drain_state record-image "$id"
  echo "  Eski imaj: $id ($BACKEND_PREVIOUS)"
}

tag_back() {  # paylaşılan etiketi tek kayıttaki eski imaja döndür (dokuz backend servisi aynı etiketi kullanır)
  local old; old=$(drain_state image)
  if [[ -n "$old" ]]; then
    docker tag "$old" "$BACKEND_IMAGE" && echo "  $BACKEND_IMAGE eski imaja döndü: $old"
  else
    echo "  UYARI: durum kaydında eski imaj kimliği yok; etiket geri alınamadı"
  fi
}

resume_schedules() {  # duraklatılanları sürdürür (liste boş olabilir); jobs resume-schedules list_schedules ile doğrular
  drain_state schedules | make -s jobs-resume
}

tag_restore() {  # 1.–3. madde arası, boşaltmasız: yalnızca etiket; hiçbir servis kapanmadığı için kayıt silinir
               # (--resume-drain-state koşusunda servisler önceki koşudan kapalı olabilir: kayıt kalır)
  local rc=$?
  trap - ERR EXIT
  set +e
  echo "  HATA (çıkış $rc): bakım penceresi açılmadan durdu."
  tag_back
  if [[ ${RESUME_DRAIN_STATE:-0} == 1 ]]; then
    echo "  Servisler önceki koşudan kapalı olabilir. Durum kaydı korunuyor: $DRAIN_STATE"
    rerun_hint --resume-drain-state
  else
    echo "  Servisler eski kodla çalışıyor."
    drain_state delete
    rerun_hint
  fi
  exit $((rc == 0 ? 1 : rc))
}

drain_restore() {  # boşaltma yolunda durdurmadan önce: etiket, zamanlamalar, dış giriş geri (kayıt korunur)
  local rc=$?
  trap - ERR EXIT
  set +e
  echo "  HATA (çıkış $rc): kuyruk boşaltma tamamlanmadı; geri alınıyor."
  tag_back
  resume_schedules || echo "  UYARI: zamanlamalar sürdürülemedi; adlar kayıtta (python3 host/drain_state.py --file $DRAIN_STATE schedules | make jobs-resume)"
  dc start traefik
  echo "  Hiçbir uygulama servisi değişmedi; dış giriş açıldı. Durum kaydı korunuyor: $DRAIN_STATE"
  rerun_hint --resume-drain-state
  exit $((rc == 0 ? 1 : rc))
}

maintenance_restore() {  # durdurmadan itibaren: etiket geri, servisler KAPALI kalır; Traefik ve zamanlamalar açılmaz
  local rc=$?
  trap - ERR EXIT
  set +e
  echo "  HATA (çıkış $rc): bakım penceresi yarım kaldı."
  tag_back
  # up-app'in açtığı yeni konteynerler de durur: çalışan konteyner ile etiket ayrışmaz
  if ! stop_app_services; then
    echo "  UYARI: uygulama servisleri durdurulamadı (compose_services.py); elle:"
    echo "    cd ~/hisar/infra && docker compose --env-file .env -f compose.yml ps ile app profilli servisleri görün"
    echo "    (adlar compose.yml'de 'profiles: [app]' olan servisler), aynı komutla 'stop <ad> …' adlarıyla durdurun"
    echo "    (adsız stop çekirdeği de durdurur)"
  fi
  echo "  Uygulama servisleri kapalı tutuluyor; dış giriş ve zamanlamalar açılmadı (yarım göçlü veritabanında iş"
  echo "  yürümesin). Geri alma: docs/08 › Geri alma. Durum kaydı korunuyor: $DRAIN_STATE"
  echo "  Keycloak'ı eski sürüme döndürmek: pencere içindeki yedekle DEĞİL, ${FIRST_BACKUP:-baştaki Yedek adımının yedeği} ile (docs/08 › Keycloak'ı geri alma)"
  rerun_hint --resume-drain-state
  exit $((rc == 0 ? 1 : rc))
}

drain_queue() {  # Traefik kapanır; jobs drain yeni imajdan tek seferlik konteynerde (make jobs-drain)
  adim "Kuyruk boşaltma (eski kod işleri bitiriyor)"
  dc stop traefik
  echo "  Dış giriş kapandı: kullanıcı isteği, gelen tetik ve genel API yeni iş açamaz."
  make -s jobs-drain ${JOBS_DRAIN_TIMEOUT_S:+timeout=$JOBS_DRAIN_TIMEOUT_S} | drain_state add-schedules
  echo "  Kuyruk boş."
}

maintenance_window() {  # PLAN_MAINTENANCE=1: göçten önce bütün uygulama servisleri durur, yeni kod pencerede gelir
  adim "Bakım penceresi: ön derleme (eski kod çalışırken)"
  record_old_image
  if [[ ${PLAN_DRAIN:-0} == 1 ]]; then
    trap 'drain_restore' ERR EXIT
  else
    trap 'tag_restore' ERR EXIT
  fi
  dc --profile app build
  make sandbox-image
  # KAY: eksik guard belirteci servisler durmadan yakalanır. Kasa değiştiyse belirteçleri pencere içindeki bao-import
  # yazar; o zaman make up-app'in kendi denetimi yeter
  if [[ $PLAN_VAULT != 1 ]]; then
    make guard-check
  fi
  if [[ ${PLAN_DRAIN:-0} == 1 ]]; then
    drain_queue
  fi

  adim "Bakım penceresi: uygulama servisleri durduruluyor"
  trap 'maintenance_restore' ERR EXIT
  if [[ ${PLAN_DRAIN:-0} != 1 ]]; then
    dc stop traefik
  fi
  stop_app_services
  echo "  Uygulama servisleri durdu; göç eski kod çalışmadan uygulanacak."

  adim "Bakım penceresi: yedek (yazımsız an)"
  make backup
  adim "Veritabanı göçleri"
  make db-service-roles
  make migrate
  vault_setup
  adim "Kurum realm'leri (yeni kodla, giriş açılmadan)"
  make kc-sync-realms                                 # hata maintenance_restore'a düşer: giriş kapalı kalır
  adim "Uygulama (yeni kod; Traefik açılır)"
  make up-app
  if [[ ${PLAN_DRAIN:-0} == 1 ]]; then
    adim "Zamanlamalar sürdürülüyor"
    resume_schedules
  fi
  trap - ERR EXIT
  drain_state delete
  echo "  Bakım penceresi kapandı."
}
