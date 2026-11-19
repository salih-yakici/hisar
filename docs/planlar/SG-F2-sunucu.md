# Sunucu geçişi — SG F1 + F2 + YT1 (tek bakım penceresi)

Uygulama sunucusunda (`yzapp@172.16.225.10`, `~/hisar`) TL koşar; her adımın çıktısı paylaşılır, sonraki adıma
çıktıya bakılarak geçilir. Sıra `SG-F2.md` §5; burada sunucuya özgü adımlar (Traefik, Keycloak adresleri, güvenlik
duvarı, kontroller — `infra/host/update.sh`) ve geri dönüş eklidir. `update.sh` bu geçişte **baştan sona koşulmaz**:
kasayı ve realm taşımasını bilmez, uygulamayı kasa kurulmadan başlatır. En sonda "yeni commit yok" kipinde yalnızca
üretim senkronları ve kontroller için koşulur (adım 9).

**Kullanıcı etkisi:** pencere boyunca portal kapalı. Sonunda herkes yeniden giriş yapar; kurum realm'ine taşınan
kullanıcılara **parola belirleme e-postası** gider (adım 6).

**Kural:** her `make` çıktısı `| tee -a ~/gecis.log` ile kaydedilir. Sır ekrana basılmaz; `.env` ve `infra/secrets/`
içeriği paylaşılmaz.

## 0. Ön kontrol (hiçbir şeyi değiştirmez)

```bash
cd ~/hisar && git log --oneline -1 && git fetch -q && git log --oneline -1 origin/main
bash infra/host/preflight.sh 2>&1 | tee ~/hisar-preflight.txt
```

Bak: kurulu commit (geri dönüş noktası, **not al**), `origin/main` en az `SG F2 §10.4` + `ANAYASA B6` commit'leri,
`uv` var, disk yeri yedek ve imaj derlemesine yetiyor (`df -h`), sağlıksız konteyner yok, GPU modelleri `SAĞLIKLI`, eksik model yok. Eksik model varsa
önce GPU sunucusunda `make gpu-fetch && make gpu-up` (docs/15).

## 1. Yedek ve kod (sistem çalışırken)

```bash
cd ~/hisar/infra
STAMP=$(date +%Y%m%d-%H%M); PREV=$(git -C .. rev-parse --short HEAD); echo "$PREV $STAMP" | tee ~/gecis-geri.txt
cp .env .env.yedek-$STAMP
make backup 2>&1 | tee -a ~/gecis.log
make backup-verify 2>&1 | tee -a ~/gecis.log
git -C .. status --short --untracked-files=no      # boş olmalı; değilse: git -C .. stash push -m gecis-$STAMP
git -C .. pull --ff-only && git -C .. log --oneline -1
make env-sync 2>&1 | tee -a ~/gecis.log            # yeni sırlar (PORTAL_TOKEN_VOICE_AGENT vb.); "kasa kurulu değil" beklenir
make check-env
```

Bak: `backup-verify` sayıları tutuyor; `check-env` temiz. **Takılırsa:** hiçbir şey değişmedi, durulur.

## 2. Tam durdurma (P1 ağ ayrımı)

```bash
docker compose --profile app --profile monitoring --profile observability --profile dev --profile build --profile ops down
docker ps --format '{{.Names}}' | grep -v -E '^(mediai_|acme-corparation-salih)' || echo "hisar konteyneri kalmadı"
```

`-v` **yok**: birimler (veri) kalır. Başka projelerin konteynerlerine dokunulmaz.

## 3. Çekirdek

```bash
make traefik-config && make up 2>&1 | tee -a ~/gecis.log
docker compose ps --format '{{.Name}} {{.Status}}'
```

Bak: postgres, redis, nesne deposu, litellm, keycloak, openbao `healthy` / `running`. `docker network ls` içinde
`hisar_db`, `hisar_app`, `hisar_iam` … var; eski `hisar_default` yok.

## 4. Kasa ve göçler

```bash
make bao-init 2>&1 | tee -a ~/gecis.log          # kurtarma anahtarları + kök belirteci → infra/secrets/openbao-init.json (600)
make migrate 2>&1 | tee -a ~/gecis.log           # 0097–0101 + DBOS + modül rolleri
make bao-bootstrap 2>&1 | tee -a ~/gecis.log     # motorlar, denetim kaydı, politikalar, AppRole, iş belirteci anahtarları
make bao-import 2>&1 | tee -a ~/gecis.log        # .env'deki mevcut sırlar kasaya (şifreli veri okunur kalsın)
make bao-status
```

Bak: `migrate` sonunda `head`; `bao-status` açık (unsealed), AppRole'ler listeli. **Bu adımdan sonra geri dönüş
veri yedeğiyle** (aşağıda).

## 5. Uygulama

```bash
make up-app 2>&1 | tee -a ~/gecis.log            # bütün uygulama servisleri (yeni kısıt anahtarı: hepsi yeniden kurulur) + sandbox kümesi
docker compose --profile app ps --format '{{.Name}} {{.Status}}' | grep -v healthy || echo "hepsi sağlıklı"
```

Bak: uygulama servislerinin hepsi `healthy`; sandbox-service ve vekil `rollout status` başarılı.

## 6. Keycloak: kurum realm'leri

```bash
make kc-provisioner 2>&1 | tee -a ~/gecis.log
make kc-migrate-realms 2>&1 | tee -a ~/gecis.log # yedek dosyasının adını not al: backups/kc-migrate-<zaman>.jsonl
make kc-sync-realms 2>&1 | tee -a ~/gecis.log    # izin rolleri, hedef kitle / izin eşleyicileri; değişim kapalı
make kc-sync-realms 2>&1 | tee -a ~/gecis.log    # ikinci koşu: "değişiklik yok" beklenir
```

Bak: her kurum için `t-<kısa ad>` realm'i; taşınan üye sayısı kurumdaki üye sayısına eşit. Bütün kurumlar taşınır:
taşınmamış kurumda giriş olur ama sohbet olmaz (kurum belirteci yok). Parola e-postası gönderilemezse taşıma durmaz,
rapor `E-POSTA GİTMEDİ` satırında listeler; parola o zaman komutla (`kcadm set-password -r t-<kısa ad>`) ya da SMTP
düzelince `make kc-setup-email t=<kurum> u=<e-posta>`. **Takılırsa:** `make kc-restore-realms f=backups/kc-migrate-<zaman>.jsonl`.

## 7. İzleme, Langfuse, şifreli kayıtlar

```bash
make up-obs 2>&1 | tee -a ~/gecis.log && make up-mon 2>&1 | tee -a ~/gecis.log
make crypto-rewrap 2>&1 | tee -a ~/gecis.log && make crypto-rewrap check=1
```

Bak: `crypto-rewrap check=1` eski biçimde kayıt **0**. Grafana / Prometheus hedefleri ayakta.

## 8. Kabul

```bash
make sandbox-check 2>&1 | tee -a ~/gecis.log     # hepsi "tamam", sağlık "isolation: gvisor"
make drill-restart t=<kurum> a=<asistan> 2>&1 | tee -a ~/gecis.log   # 7/7
make gpu-check
```

Portalda (dışarıdan, `https://hisarportal.bulutpark.cloud`): parola e-postasıyla giriş → sohbet → RAG cevabı
kaynaklı → kod çalıştırma → sesli görüşme (≥ 6 dk; belirteç yenilenir) → bağlantı akışı. Ekran görüntüleri paylaşılır.

## 9. Üretim senkronları ve kontroller

```bash
bash ~/hisar/infra/host/update.sh 2>&1 | tee ~/hisar-guncelle.log   # yeni commit yok kipi: yedek, kc-portal, kc-smtp, guardrails-sync, host-firewall, kontroller
```

Bak: "Yeni commit yok" yazıyor; kontroller (301 → https, portal 200, API 401, giriş 200, yönetim 403, master 403)
geçiyor.

## 10. Kasayı kapatma

```bash
make bao-env-prune && make bao-snapshot && make bao-seal-export   # kilit anahtarı çıktısı çevrimdışına
make bao-restore-verify
make bao-root-revoke
```

`infra/secrets/openbao-init.json` ve kilit anahtarı dışa aktarımı **çevrimdışı ortama** alınır, sonra sunucudan
silinir (silmeden önce kopyanın açıldığı doğrulanır).

## Geri dönüş

- **Adım 4'ten önce:** `git -C ~/hisar checkout $PREV && cp .env.yedek-$STAMP .env` → adım 2'deki `down` →
  `make up && make up-app && make up-mon && make up-obs && make kc-portal`.
- **Adım 4'ten sonra:** yukarıdakine ek olarak veritabanları adım 1'deki yedekten geri yüklenir (docs/08 › Canlıya
  geri yükleme; `hisar keycloak litellm langfuse`) — realm taşıması ve göçler bununla geri gider. Kasa birimi kalır,
  eski kod kullanmaz.
- **Yalnızca realm taşıması bozulduysa:** `make kc-restore-realms f=<adım 6 yedeği>`.

## Sonra (ayrı iş, TL onayıyla)

Eski yolun kaldırılması (ANAYASA §15.29, `YT.md` §6), yerel kasada `make bao-root-revoke`.
