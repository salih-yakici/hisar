# Veri modeli

Tüm şema Alembic göçleriyle yönetilir. Elle `ALTER TABLE` yasak.

## Çekirdek tablolar

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE tenants (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name          text NOT NULL,
  slug          text UNIQUE NOT NULL,
  status        text NOT NULL DEFAULT 'pending_approval',
                -- pending_approval | provisioning | active | suspended | rejected (ADR-014)
  litellm_team_id text UNIQUE,                  -- kiracının LiteLLM takımı (bütçe, anahtarlar)
  requested_by  text,                           -- başvuranın Keycloak `sub`'ı
  requester_email text,                         -- operatör onayında alan adı görünür (Z10)
  created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE users (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  idp_subject   text NOT NULL,                    -- Keycloak token `sub` (ADR-013)
  email         text NOT NULL,
  role          text NOT NULL DEFAULT 'member',   -- owner | admin | member; Keycloak'ın izdüşümü (YT1)
  groups        text[] NOT NULL DEFAULT '{}',     -- kurum realm gruplarının izdüşümü (YT2 K1)
  last_login_at timestamptz,
  created_at    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, email),
  UNIQUE (tenant_id, idp_subject)
);

CREATE TABLE collections (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  name            text NOT NULL,
  description     text,
  allowed_groups  text[] NOT NULL DEFAULT '{}',   -- boş = kiracıdaki herkes
  created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE documents (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  collection_id uuid NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
  filename      text NOT NULL,
  mime_type     text NOT NULL,
  object_key    text NOT NULL,          -- nesne deposu (S3) anahtarı
  version       int  NOT NULL DEFAULT 1,
  status        text NOT NULL DEFAULT 'pending',  -- pending|processing|ready|failed
  error         text,
  page_count    int,
  created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE chunks (                        -- hisar_ro kapalı (göç 0136)
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id      uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  collection_id  uuid NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
  document_id    uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  document_version int NOT NULL,
  ordinal        int  NOT NULL,
  content        text NOT NULL,
  heading_path   text[],                -- ["Bölüm 3","Madde 7","7.3"]
  page_from      int,
  page_to        int,
  acl_groups     text[] NOT NULL DEFAULT '{}',
  embedding      vector(1024) NOT NULL,
  embedding_model text NOT NULL DEFAULT 'bge-m3',   -- geçiş için (ADR-011)
  tsv            tsvector GENERATED ALWAYS AS (to_tsvector('turkish', content)) STORED,
  tsv_simple     tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,  -- göç 0010
  is_active      boolean NOT NULL DEFAULT true
);
```

`heading_path` kritik: "madde 7.3 hangi bölümde" bilgisi cevabın doğruluğunu belirler.

**Göç 0008 (1.3) ekleri:**

| Tablo | Ek | Neden |
|---|---|---|
| `collections` | `updated_at`; `UNIQUE (tenant_id, name)`; `UNIQUE (tenant_id, id)` | ad benzersiz; bileşik FK hedefi |
| `documents` | `size_bytes bigint`, `sha256 text`, `uploaded_by uuid`, `attempts int`, `processing_started_at`, `updated_at`; `UNIQUE (tenant_id, collection_id, filename)`; `UNIQUE (tenant_id, id)`; FK `(tenant_id, collection_id) → collections(tenant_id, id)` | sürüm = aynı ad; değişmemiş içerik tespiti; süpürücü (takılı `processing`) |
| `chunks` | FK `(tenant_id, document_id) → documents(tenant_id, id)`, `(tenant_id, collection_id) → collections(tenant_id, id)` | **çapraz kiracı bağı veritabanında imkânsız**: FK denetimi RLS'i atlar; tek sütunlu FK başka kiracının koleksiyonunu kabul ederdi |

Nesne deposu anahtarı: `t/<tenant_id>/c/<collection_id>/d/<document_id>/v<version>` (dosya adı
anahtarda yok — kullanıcı girdisi yol olmasın).

**Göç 0009:** `tenant_ids()` (SECURITY DEFINER, yalnızca kimlik döner) — süpürücü kiracı
kiracı tarar; her kiracının dokümanları kendi RLS bağlamında okunur, RLS atlanmaz. Eski sürümün nesnesi yeni sürüm `ready`
olunca silinir.

Parola tutulmaz — kimlik Keycloak'ta (ADR-013). Rol ve izin Keycloak'ta (YT, ADR-092): `users.role` (sistem rolü)
ve `users.permissions` (etkin izinler, kapsananlar dahil; göç 0101) onun izdüşümüdür. Oturumu olmayan kararlar
(görev sahibinin yetkisi, onaylayıcı adayları) `users.permissions`'a bakar, role değil. Yazan: giriş (belirteçteki
izinler), UsersService (rol değişince Keycloak'tan), `kc-sync-realms` (uzlaştırma). Gruplar da Keycloak'ta (YT2 K1,
kurum realm grupları): `users.groups` izdüşümdür — yazan giriş (belirteçteki `groups` talebi; SSO girişinde
Keycloak'ın IdP eşleyicisi grupları belirteçten önce uygular, K7), UsersService / GroupsService (önce Keycloak) ve
`kc-sync-realms` (uzlaştırma; tek yönlü, Keycloak → tablo: konsolda kaldırılan üyelik geri gelmez).
Eski Keycloak yedeğine dönülürse gruplar da o güne döner. Uygulamada rol, grup ya da gruba-rol tablosu yok; kaynakların
kademe listeleri grup yoluyla (YT3, aşağıda "Kaynak düzeyinde yetki"). `users.groups` doğrudan üyelikleri baştaki `/` olmadan tam yolla
tutar (`departman/finans/muhasebe`); üst yollara açma saklanmaz, denetim anında yapılır (`effective_groups`).

## Kiracılar arası dizin (ADR-014)

```sql
CREATE TABLE tenant_directory (          -- RLS YOK; hisar_app doğrudan okuyamaz
  tenant_id     uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
  slug          text UNIQUE NOT NULL,
  status        text NOT NULL,
  requested_by  text,
  created_at    timestamptz NOT NULL,
  name          text,                    -- kurum adı (Z10: kör onay yok)
  requester_email_domain text            -- başvuranın e-posta alan adı (taklidi yakalamak için)
);
REVOKE ALL ON tenant_directory FROM hisar_app;   -- hisar_ops: SELECT (operatör aracı, Ö3)
```

Kullanıcı başına tek açık başvuru veritabanında zorunlu (eşzamanlı istek yarışı, Z10):
`CREATE UNIQUE INDEX tenants_one_open_application ON tenants (requested_by)
WHERE status IN ('pending_approval','provisioning')`. Reddedilen başvurunun
`slug`'ı `<slug>~reddedildi~<id8>` yapılır: kısa ad serbest kalır, iz dizinde durur.

`tenants` üzerindeki `AFTER INSERT OR UPDATE` tetikleyicisi (SECURITY DEFINER)
dizini günceller; elle yazılmaz. Uygulama yalnızca şu fonksiyonlarla tek değer
sorar (hepsi `SECURITY DEFINER`, sahibi `hisar_owner`, `search_path` sabit):

| Fonksiyon | Döner | Kullanan |
|---|---|---|
| `tenant_for_org_alias(alias text)` | `(tenant_id, status)` | `/auth/callback` |
| `signup_for_subject(sub text)` | son başvuru `(tenant_id, slug, status)`, durumu ne olursa olsun | `/auth/me`, `/signup` |
| `active_tenant_count()` | `int` — `active` + `provisioning` (kapasiteyi tutan) | onay (`active_tenants`) |

### Üyelik dizini (ADR-015)

```sql
CREATE TABLE tenant_members (            -- RLS YOK; hisar_app doğrudan okuyamaz
  idp_subject  text PRIMARY KEY,         -- bir kullanıcı tek kiracıda
  tenant_id    uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  email_lower  text                      -- 0098 (girişte kurum bulma); 0099: tekil
);
CREATE UNIQUE INDEX tenant_members_email_key ON tenant_members (email_lower);
```

Girişte kurum bulma (YT1): `tenant_for_login_email(e-posta)` (0098) kurumun kısa adını, `sso_tenant_for_email`
(0100) e-posta alan adı canlı SSO alan adıysa o kurumu döner (portal `kc_idp_hint` verir; SSO kurum realm'inde,
organizasyon yok). İkisi de SECURITY DEFINER, yalnızca kısa ad döner.

Kurum başına realm'de (YT1) kişinin her kurumda ayrı `sub`'ı olur; "bir kişi tek kurumda"
kuralını (ADR-015) e-posta tekilliği taşır, ihlal `user_in_other_tenant`.

`users` üzerindeki tetikleyici (SECURITY DEFINER) besler; elle yazılmaz.
`tenant_for_subject(sub)` → `(tenant_id, status)`, yalnızca `active`,
`provisioning`, `suspended` kiracılar. Girişte kiracı buradan çözülür; kurum oturumu yalnızca kurum realm'inden
açılır ve realm'in kurum iddiası (`tenant_id`) üyelikle uyuşmalıdır (başvuru realm'i `hisar` kurum oturumu açmaz).

Kurumun Keycloak bağı kısa addan türer: realm `t-<slug>` (kısa ad değiştirilemez). Ayrı kimlik tutulmaz;
başvuru realm'indeki organizasyon düzeni ve `tenants.idp_org_id` göç 0102 ile kalktı (ANAYASA §15.29).

Operatör aracı (`make tenant-*`) dizini **`hisar_ops`** rolüyle okur
(`OPS_DATABASE_URL`): bu rol yalnızca `tenant_directory`'yi görür, kiracı
tablolarına hiç yetkisi yoktur (security 2. tur Ö3 — `hisar_ro` `app.tenant_id`'yi
ayarlayabildiği için okuyabildiği tablolarda bütün kiracıları görürdü).
Uygulama rolüne listeleme fonksiyonu verilmez. *(ADR-015: üyelik `users`'tan çözülür; bir kişi tek kiracıda
olduğu için çoklu kurum durumu oluşmaz.)*

## İndeksler

```sql
CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops)
  WITH (m = 16, ef_construction = 64);
CREATE INDEX ON chunks USING gin (tsv);
CREATE INDEX ON chunks USING gin (tsv_simple);   -- göç 0010: köksüz eşleşme (docs/06 › Arama)
CREATE INDEX ON chunks (tenant_id, collection_id) WHERE is_active;
CREATE INDEX ON documents (tenant_id, collection_id, status);
```

## Satır seviyesi güvenlik

Üç parça birlikte gerekir. Biri eksikse RLS sessizce devre dışı kalır.

**1. Rol ayrımı** (ADR-010) — uygulama tablo sahibi olmamalı.
Roller `infra/postgres/init/00-roles.sh` ile ilk açılışta oluşturulur; tablo
yetkileri `ALTER DEFAULT PRIVILEGES` ile owner'ın oluşturduğu her tabloya otomatik verilir. Varsayılan yalnızca
`hisar_app` içindir: betik `hisar_ro`'ya da SELECT verir ama göç 0136 (DKD, ADR-010) onu kaldırır, yeni tablo
`hisar_ro`'ya **kapalı doğar**. Açmak ayrı bir `GRANT` ve `tests/db/test_ro_grants.py`'deki sabit listede yazılı bir
neden ister; `hisar_ro`'nun okuyabildiği her tablo ve sütun o listededir:

```sql
CREATE ROLE hisar_owner LOGIN;     -- yalnızca Alembic
CREATE ROLE hisar_app   NOLOGIN NOBYPASSRLS;   -- yetki şablonu (SG F1): kimse bununla bağlanmaz
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO hisar_app;
```

**Servisler nasıl bağlanır (SG F1.6, SR).** Her servisin **kalıcı giriş rolü** `hisar_svc_<süreç>` vardır; parolasını
kasa (OpenBao veritabanı motoru, sabit rol) belirli aralıkla döndürür, servis güncel parolayı kasadan okur. Rol
yalnızca sürecin kullandığı modüllerin rollerine üyedir: `hisar_m_<modül>` (NOLOGIN,
NOBYPASSRLS; kendi tablolarında `hisar_app`'in yetkisinin aynısı, sütun düzeyi dahil) + `hisar_m_core` (çekirdeğin
kısıt tabloları, `hisar_app`'in yürütebildiği işlevler, DBOS şeması). Süreç → modül kümesi koddan türetilir
(`infra/openbao/db-roles.toml`, CI denetler); roller her `make migrate` sonunda `hisar_app`'ten yeniden kopyalanır
(`make db-module-roles`). Kasanın yönetim rolü `hisar_vault` süreç rollerinin parolasını değiştirebilir ama yetkilerini kullanamaz.
Yeni göç yetkiyi yine `hisar_app`'e verir; modül rolleri onu kendiliğinden alır. Kural tetikleyicileri belirli bir
rol adına değil, "sahip ve süper kullanıcı dışındaki herkes"e bakar (göç 0097).

**İstisna — `tenants` (göç 0016, 1. tur Ö4).** Uygulama kendi kurum satırını silemez ve yalnızca gerçek
yazmalarının sütunlarına dokunur:

```sql
REVOKE INSERT, UPDATE, DELETE ON tenants FROM hisar_app;
GRANT INSERT (id, name, slug, requested_by, requester_email) ON tenants TO hisar_app;   -- kayıt
GRANT UPDATE (status, litellm_team_id, slug) ON tenants TO hisar_app;                   -- operatör akışı
```

`tenants_app_guard` tetikleyicisi (sahip `hisar_owner` ve süper kullanıcı dışındaki herkes için; göç 0097) yeni kurumu `pending_approval` dışında açtırmaz;
durum geçişleri provisioning_service ile aynıdır (pending_approval → provisioning | rejected, provisioning →
active, active ↔ suspended); `litellm_team_id` yalnızca `provisioning` sırasında, kısa ad yalnızca
retten sonra (`~reddedildi~`) değişir. SQL enjeksiyonu ya da hatalı kod onaysız kurum açamaz, takımı başka kuruma
bağlayamaz, kurumu (ve CASCADE ile verisini) silemez.

**2. Politika ve FORCE** — her kiracı tablosunda (tenants, users, collections,
documents, chunks, audit_log):

```sql
ALTER TABLE chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE chunks FORCE ROW LEVEL SECURITY;    -- sahip rol de politikaya tabi
CREATE POLICY chunks_tenant ON chunks
  USING      (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
```

- `current_setting(..., true)`: ayar yoksa hata yerine NULL → sıfır satır.
- `NULLIF(..., '')`: işlem bitince havuzdaki bağlantıda değer NULL değil `''` olur;
  `''::uuid` hata verir.
- `WITH CHECK`: başka kiracının `tenant_id`'siyle INSERT/UPDATE reddedilir.
- `tenants` tablosunda politika `id = ...` üzerindedir.

Kiracı oluşturma ayrı rol gerektirmez: yeni id üretilir, `set_config` ile bağlam
o id'ye ayarlanır, sonra INSERT — `WITH CHECK` geçer.

**3. İstek başında bağlam:**

```sql
SET LOCAL app.tenant_id = '<uuid>';
-- uygulamada parametreli eşdeğeri (SET bind parametresi almaz):
SELECT set_config('app.tenant_id', :tenant_id, true);   -- true = LOCAL
```

`LOCAL` şart — bağlantı havuzunda işlem dışı `SET` bir sonraki isteğe sızar.

**CI testi:** `hisar_app` ile bağlan, `app.tenant_id` ayarlamadan `SELECT`
çalıştır. Sıfır satır dönmeli. Satır dönerse RLS kurulu değildir.

## Asistan ve araç tabloları

```sql
CREATE TABLE assistants (                    -- göç 0011; hisar_ro kapalı (göç 0136)
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id        uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  slug             text NOT NULL,          -- API'de assistant:<slug>; kiracıda benzersiz, değişmez
  name             text NOT NULL,
  description      text,
  template_slug    text,                   -- catalog/<slug>.yaml (şablonlar tabloda DEĞİL)
  template_version int,
  definition       jsonb NOT NULL,         -- {model, system_prompt, tools, temperature, output_format, max_tool_calls}
  created_by       uuid,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  allowed_groups   text[] NOT NULL DEFAULT '{}',   -- göç 0060 (AY): boş = herkes; dolu = grubu kesişen üye (+ yönetici)
  UNIQUE (tenant_id, slug), UNIQUE (tenant_id, id)
);

CREATE TABLE assistant_collections (         -- göç 0011: bilgi tabanı bağı
  tenant_id      uuid NOT NULL,
  assistant_id   uuid NOT NULL,
  collection_id  uuid NOT NULL,              -- FK yok (göç 0048, ADR-060): koleksiyon silinince olayla kalkar
  PRIMARY KEY (tenant_id, assistant_id, collection_id),
  FOREIGN KEY (tenant_id, assistant_id)  REFERENCES assistants (tenant_id, id)  ON DELETE CASCADE
);

-- 1.6 kararı: katalog şablonları catalog/*.yaml'da (sürümlü, kod incelemesiyle değişir); tabloda
-- yalnızca kiracının asistanları var → tenant_id NOT NULL, RLS'te NULL istisnası yok.

CREATE TABLE tools (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id     uuid REFERENCES tenants(id) ON DELETE CASCADE,  -- NULL = yerleşik
  name          text NOT NULL,
  description   text NOT NULL,          -- ZORUNLU, min 40 karakter
  source        text NOT NULL,          -- builtin | mcp | http
  config        jsonb NOT NULL,
  write_access  boolean NOT NULL DEFAULT false,
  requires_approval boolean NOT NULL DEFAULT true,
  enabled       boolean NOT NULL DEFAULT false
);
```

`description` alanı araç kalitesini belirleyen tek şeydir. Boş veya anlamsız açıklama
modelin aracı yanlış kullanmasına yol açar. Uygulama katmanında asgari uzunluk zorla.

## Koruma kuralları (1.10.6, ADR-019)

```sql
CREATE TABLE tenant_guardrails (
  tenant_id    uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
  settings     jsonb NOT NULL,   -- {enabled, scan_output, scan_documents, entities{slug: {enabled, action}}, custom[]}
                                 -- custom[] = {kind: keyword | pattern, label, value, action} (göç 0108 çevirdi)
  pack_version int NOT NULL,     -- catalog/guardrails/kvkk.yaml sürümü
  applied_at   timestamptz,      -- LiteLLM'e son başarılı uygulama
  updated_by   uuid,
  updated_at   timestamptz NOT NULL DEFAULT now()
);  -- RLS: tenant_id = app.tenant_id (göç 0012)
```

KS'ye kadar doğruluk kaynağı bu tabloydu; LiteLLM'deki kurum koruyucusu + politika her kaydetmede buradan üretilirdi.

**KS geçişi (ADR-104):** göç 0115 her satırı guard modülünün varsayılan profiline kopyalar (aşağıda). KS adım 21'den
beri bu tabloyu **okuyan ya da yazan kod yok** (eski uçlar, uzlaştırıcı ve kurum koruyucuları kalktı); §7.9 gereği KS
sonrası ayrı göçle silinecek.

## guard modülü — Koruma Servisi (göç 0115, KS, ADR-104)

```sql
CREATE TABLE guard_profiles (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  name        text NOT NULL,          -- kurumda büyük / küçük harf duyarsız tekil: UNIQUE (tenant_id, lower(name))
  is_default  boolean NOT NULL DEFAULT false,   -- kurum başına tek: UNIQUE (tenant_id) WHERE is_default
  policy      jsonb NOT NULL,         -- {mode: monitor | enforce, refusal, refusal_output, rules: {input{kategori:
                                      --  off | flag | block}, output{…}, entities{slug: {enabled, action: mask |
                                      --  block}}, custom[{kind, label, value, action}], topics[{id, label,
                                      --  description, sides[], action: off | flag | redirect | block, instruction?}],
                                      --  scan_output, scan_documents}}
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  updated_by  uuid
);  -- RLS + FORCE; hisar_ro kapalı (kural değeri kurum içeriği)

CREATE TABLE guard_floors (           -- kurum tabanı: her profilin altında kalamayacağı kurallar (rules = policy.rules biçimi)
  tenant_id   uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
  rules       jsonb NOT NULL,
  updated_at  timestamptz NOT NULL DEFAULT now(),
  updated_by  uuid,
  protection_off boolean NOT NULL DEFAULT false  -- göç 0116 (KYR): "Korumayı tamamen kapat"; true iken geçitte hiçbir
                                      --  koruma çalışmaz. Kuralların updated_at / updated_by'ı değişmez, kim ve ne
                                      --  zaman denetim kaydında (guard.protection_disabled / _enabled)
);  -- RLS + FORCE; hisar_ro kapalı

CREATE TABLE guard_activity (         -- günlük toplam: INSERT … ON CONFLICT … DO UPDATE
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  day         date NOT NULL,
  profile_id  uuid NOT NULL,          -- FK yok: profil silinse de sayaç kalır
  source      text NOT NULL,
  side        text NOT NULL CHECK (side IN ('input', 'output')),
  rule_kind   text NOT NULL,
  rule        text NOT NULL,          -- yalnızca etiket (kategori, varlık kısa adı, özel kural etiketi, konu kimliği)
  outcome     text NOT NULL,
  count       bigint NOT NULL CHECK (count > 0),
  PRIMARY KEY (tenant_id, day, profile_id, source, side, rule_kind, rule, outcome)
);  -- RLS + FORCE; hisar_ro kapalı

CREATE TABLE guard_model_changes (    -- koruma (yargıç) modeli seçimi; kiracısız, yalnızca EKLENİR (model_prices emsali)
  id           bigserial PRIMARY KEY,
  judge_model  text,                  -- NULL = kapalı; geçerli seçim son satır
  changed_at   timestamptz NOT NULL DEFAULT now(),
  changed_by   text NOT NULL          -- operatörün kimliği (ANAYASA §7.5 istisnası, ADR-104)
);  -- hisar_ops SELECT + INSERT, hisar_app yalnızca SELECT; UPDATE / DELETE kimsede yok
```

- **Etkinlikte içerik yok:** `rule` yalnızca etikettir; kural değeri ve konu metni yazılmaz (ADR-019 madde 5).
- **Ret metinleri ve yönlendirme (KYR, ADR-104 Ek 6; göçsüz, isteğe bağlı jsonb anahtarları):** `refusal` mesaj
  engelinde, `refusal_output` cevap engelinde gösterilen kurum metni (boşsa `refusal`); ikisi de ≤ 500 karakter;
  boş `refusal` `null`, boş `refusal_output` yazılmaz. Konu eylemi `redirect` yalnızca profilde ve yalnızca `sides: ["input"]` ile, `instruction` (10–500 karakter)
  zorunlu; başka eylemde `instruction` saklanmaz. Tabanda (`guard_floors.rules`) ve kategoride `redirect` yok
  (kategoride okunurken düşer). Eski satırda anahtarlar yoktur, `null` okunur. `guard_activity.outcome` yeni değerleri
  `redirected`, `would_redirect` (değer CHECK'i yok).
- **Kurum anahtarı (KYR, ADR-104 Ek 6 madde 5; göç 0116):** `guard_floors.protection_off` taban satırıyla aynı izinle
  (`platform.guardrails.floor`) yazılır. Satırı olmayan kurum kapatırsa boş kurallı satır açılır; o satırın
  `updated_at` / `updated_by`'ı kapatma zamanı ve kapatan olur (satır varsa anahtar bu iki alanı değiştirmez).
  Varsayılan `false` (var olan satırlar korumalı). Geçit taban satırıyla birlikte okur (10 sn önbellek); saklama
  maskesi, Dene ve dış koruma API'si sütunu okumaz (TL K4, K5). Downgrade sütunu düşürür.
- **Veri göçü (davranışsız):** her `tenant_guardrails` satırı → varsayılan profil "Kurum varsayılanı";
  `enabled=true` → `enforce`, `enabled=false` → `monitor`; varlıklar, özel kurallar, `scan_output`,
  `scan_documents` aynen, eylem küçük harfe; kategoriler `off`, konu yok, `refusal` NULL. Satırı olmayan kurumun
  varsayılan profili ilk okumada paket varsayılanlarıyla, `monitor` kipinde kurulur.
- **Modül rolü:** `hisar_m_guard` (`scripts/db_roles`, tablo sahipliği ANAYASA §2'den).

## docgen modülü — kurum sunum şablonları (göç 0121, SM, ADR-108)

```sql
CREATE TABLE presentation_templates (  -- RLS + FORCE (USING ve WITH CHECK); hisar_ro kapalı (kurum içeriği)
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  id          uuid NOT NULL,          -- sunucuda nesneden önce ayrılır (varsayılan yok)
  name        text NOT NULL,          -- 1–120 karakter (boşluk kırpılmış)
  is_default  boolean NOT NULL DEFAULT false,   -- kurum başına tek: UNIQUE (tenant_id) WHERE is_default;
                                      --  varsayılan yoksa Hisar şablonu
  object_key  text NOT NULL,          -- CHECK: 'docgen/' || tenant_id || '/' || id (doğrulanmış .pptx)
  logo_key    text,                   -- CHECK: docgen/<tenant_id>/<uuid>, object_key'den farklı (PNG / JPEG)
  inventory   jsonb NOT NULL,         -- nesne: yerleşim rolleri, yer tutucu kutuları, tema renk ve yazı tipi adları;
                                      --  metin içeriği ve görsel yok
  size        bigint NOT NULL CHECK (size > 0),            -- saklanan (doğrulanan) baytlar
  sha256      text NOT NULL,          -- 64 küçük onaltılık; çizim saklanan nesneyi buna karşı denetler
  created_by  uuid,                   -- yükleyen kullanıcı (FK yok: kişi silinse de satır kalır)
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, id)
);
-- hisar_app: SELECT, INSERT, DELETE; UPDATE yalnızca (name, is_default, logo_key, updated_at)
```

- **Tek doğrulanmış nesne (security koşul 3, 4):** anahtar dosya adından ya da istek gövdesinden değil, kurum ve
  sunucuda ayrılan kimlikten kurulur; CHECK başka kurumun önekine ya da başka kimliğe yazmayı reddeder. Anahtar, özet,
  boyut ve envanter yalnızca eklemede yazılır: uygulama rolünün bu sütunlarda UPDATE yetkisi yok (yeni dosya = yeni
  satır). Dosyanın kendisi nesne deposunda (`docgen/<kurum>/`), yalnızca `docgen-service` okur ve yazar.
- **Yazma sırası (SM teslim notu 6):** kimlik önce ayrılır → docgen-service dosyayı doğrulayıp
  `docgen/<kurum>/<kimlik>` adresine koyar → satır yazılır. Satır yazılamazsa (sınır, çakışma, veritabanı hatası)
  nesne aynı istekte silinir; silme idempotenttir. Logo değişiminde şablonun logo kimliği varsa aynı anahtarın
  üzerine yazılır (eski nesne yetim kalmaz), yoksa yeni kimlikle konur ve satır güncellenemezse silinir. Logo
  kaldırmada önce nesne, sonra satır (`modules/docgen/services/templates.py`).
- **Envanter biçimi (sürüm 1, `modules/docgen/domain/layout.py`):** `{version, slide {cx, cy}, roles {rol: yerleşim
  sırası}, body {x, y, cx, cy}, boxes {rol: {title, text}}, fonts {major, minor}, colors {accent1..6: RRGGBB}}`; kutular
  EMU. docgen-service şablonu işlerken üretir; çizim aynı düzeni doğrulanan baytlardan yeniden çıkarır.
- **Modül rolü:** `hisar_m_docgen` (`scripts/db_roles`, tablo sahipliği ANAYASA §2'den).

## Gömme ayarları (1.10.7, ADR-020)

```sql
CREATE TABLE assistant_embeds (
  tenant_id        uuid NOT NULL,
  assistant_id     uuid NOT NULL,
  enabled          boolean NOT NULL DEFAULT false,
  allowed_origins  text[] NOT NULL DEFAULT '{}' CHECK (cardinality(allowed_origins) <= 10),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, assistant_id),
  FOREIGN KEY (tenant_id, assistant_id) REFERENCES assistants (tenant_id, id) ON DELETE CASCADE
);  -- RLS (göç 0013). Oturumlar tabloda değil: Redis embedsess:<belirteç özeti>, 15 dk
```

## MCP bağlantıları (1.10.8, ADR-021)

```sql
CREATE TABLE mcp_connections (
  id uuid PRIMARY KEY, tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  slug text NOT NULL, name text NOT NULL, catalog_slug text, url text NOT NULL,
  hosting text NOT NULL CHECK (hosting IN ('kurum-ici', 'bulut')),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
  review_note text, server_id text, server_name text NOT NULL UNIQUE,   -- LiteLLM sunucusu
  enabled_tools text[] NOT NULL DEFAULT '{}',                           -- yalnızca readOnlyHint: true
  write_tools text[] NOT NULL DEFAULT '{}',                             -- onaylı yazma (ADR-040, göç 0032)
  context text (≤ 1000),                       -- asistanlara verilen bağlantı bilgisi: site, proje… (göç 0033)
  created_by uuid, created_at, updated_at, reviewed_at timestamptz,
  UNIQUE (tenant_id, slug)
);  -- RLS. Kimlik bilgisi YOK (LiteLLM'de).
CREATE TABLE mcp_review_queue (...);  -- tetikleyiciyle beslenen RLS'siz izdüşüm; yalnızca hisar_ops okur
CREATE TABLE mcp_pending_actions (    -- onay bekleyen yazma (ADR-040, göç 0032); RLS + FORCE, hisar_ro okuyamaz
  id uuid PRIMARY KEY, tenant_id uuid NOT NULL, user_subject text, assistant_slug text, connection_slug text,
  tool text, arguments jsonb,          -- karar verilince NULL
  status text CHECK (status IN ('pending', 'approved', 'rejected', 'failed')),
  created_at, expires_at, decided_at timestamptz,
  started_at timestamptz,              -- dış çağrıdan hemen önce bir kez dolar (göç 0133, CY)
  outcome text CHECK (outcome IN ('done', 'error', 'no_reply'))   -- başlamış çağrının sonucu (göç 0134, CY2)
);
```

## Asistan değerlendirmesi (ADR-024, göç 0015)

```sql
CREATE TABLE eval_cases (                       -- müşterinin altın seti, asistan başına
  id uuid PRIMARY KEY, tenant_id uuid NOT NULL, assistant_id uuid NOT NULL, position int NOT NULL,
  question text NOT NULL (1–2000), expected text NOT NULL DEFAULT '' (≤ 4000),
  must_include text[] (≤ 10), source text (≤ 200), refuse boolean, tag text (≤ 40), created_at, updated_at,
  FOREIGN KEY (tenant_id, assistant_id) REFERENCES assistants (tenant_id, id) ON DELETE CASCADE
);
CREATE TABLE eval_runs (
  id uuid PRIMARY KEY, tenant_id uuid NOT NULL, assistant_id uuid NOT NULL,
  status text CHECK (status IN ('queued', 'running', 'done', 'failed', 'cancelled')),
  draft jsonb,                                  -- kaydedilmemiş form ayarları (varsa); taban kolda kayıtlı taslağın kopyası
  base_for_run_id uuid,                         -- göç 0135 (IAK): yalnız yan yana koşunun taban kolunda, formun koşusu;
                                                -- FK (tenant_id, base_for_run_id) → eval_runs, NO ACTION; kısmi tekil indeks
  cases jsonb NOT NULL,                         -- başlatıldığı andaki setin kopyası
  actor jsonb NOT NULL,                         -- başlatanın subject/rol/grupları: işçi aynı yetkiyle çağırır
  total, done, passed, partial, failed int, error text, created_at, started_at, finished_at,
  repeats int NOT NULL DEFAULT 1 CHECK (1–10),  -- göç 0061 (DG): set kaç kez koştu; total = soru × repeats
  FOREIGN KEY (tenant_id, assistant_id) REFERENCES assistants (tenant_id, id) ON DELETE CASCADE
);
CREATE TABLE eval_results (                     -- soru × deneme; soru/beklenen anlık görüntü
  tenant_id, run_id, position, attempt int NOT NULL DEFAULT 0,   -- göç 0061: PRIMARY KEY (…, position, attempt)
  problems text[] NOT NULL DEFAULT '{}',        -- ajan katmanının o denemede yakaladığı sorunlar (neden adı)
  case_id uuid, question, expected, refuse, answer text,
  verdict text CHECK (verdict IN ('correct', 'partial', 'incorrect', 'error')), reason text,
  must_include_ok, source_ok, refuse_ok boolean, passed boolean, sources jsonb, duration_ms, tokens int,
  FOREIGN KEY (tenant_id, run_id) REFERENCES eval_runs (tenant_id, id) ON DELETE CASCADE
);  -- üçü de RLS + FORCE, hisar_ro kapalı (göç 0136). Sorular, cevaplar, gerekçeler müşteri verisi: loglanmaz (ANAYASA §7.7).
```

## Konuşma geçmişi (ADR-032, göç 0022)

```sql
CREATE TABLE conversations (                    -- portal kullanıcısının asistan / koleksiyon / genel asistan sohbeti
                                                -- hisar_ro sütun yetkisiyle okur: title ve metadata kapalı (göç 0136)
  tenant_id, id, PRIMARY KEY (tenant_id, id),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,   -- yalnızca sahibi görür (uygulamada süzgeç)
  target_kind text CHECK (target_kind IN ('assistant', 'collection', 'general')),   -- general: göç 0028
  assistant_id / collection_id  -- (tenant_id, …) FK ON DELETE CASCADE; hedefe göre biri dolu, general'de ikisi boş
  title text (1–120, ilk sorudan), message_count int, created_at, updated_at,
  project_id uuid,  -- kişisel projenin sohbeti (göç 0128, KPA); boşsa proje dışı. FK (tenant_id, project_id) →
                    -- projects (tenant_id, id) ON DELETE SET NULL (project_id) (göç 0131): proje silinince
                    -- başkasının sohbeti projesiz kalır, sahibinkini proje silme servisi siler; projedeki yetki serviste;
                    -- CHECK (project_id IS NULL OR target_kind = 'general')
);
CREATE TABLE conversation_messages (
  tenant_id, conversation_id, seq int, PRIMARY KEY (tenant_id, conversation_id, seq),
  role text CHECK (role IN ('user', 'assistant')), content text (≤ 100 000), sources jsonb, created_at,
  action jsonb,   -- cevabın onay kartı {"pending": {...}} ya da uyguladığı karar {"decision": {...}} (ADR-040)
  steps jsonb CHECK (steps IS NULL OR role = 'assistant'),   -- cevabın araç adımları (göç 0140, KAY; aşağıda)
  step_count int, steps_ms int,                              -- adım sayısı ve cevabın süresi; adım yoksa boş
  FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations ON DELETE CASCADE
);  -- ikisi de RLS + FORCE. İçerik müşteri verisi: hisar_ro iletileri okuyamaz, loglanmaz; UPDATE yok.
    -- Saklama: ingest-worker süpürücüsü kurumun conversation_retention_days kısıtından eskisini siler.
```

**Cevabın araç adımları (`steps`, KAY; ADR-032 eki).** Kullanıcı eski sohbetinde asistanın adımlarını görür.
- **Kim görür:** yalnızca sohbetin sahibi. Kurum yöneticisi, proje paylaşımı ve destek (`hisar_ro`) görmez. Adımlar modele
  giden geçmişe, özete, geri bildirime ve soru konularına girmez.
- **Sonuçtan ne saklanır:** araç başına izin listesi, tek yerde (`modules/conversations/contract/step_retention.py`).
  Kod çıktısı, bağlı sistem ve hesap sonucunun başı saklanır; doküman aramasında ve okumasında yalnızca dosya adı ve
  başlık; web aramasında yalnızca sorgu ve sayı. Listede olmayan araçta (eski sonucu yeniden okuma, alt görev ve alt
  asistanın toplu cevabı, tarayıcı sayfası) yalnızca ad, girdi, sonuç işareti ve süre. İç adımlara da uygulanır.
- **Maskesiz:** sohbetin kendisi gibi. Bağlı sistemden gelen veri ve koda yazılmış parola burada kalır; kişinin o sisteme
  erişimi sonradan kalksa da eski adımını görür. Yedekte `BACKUP_KEEP` süresince durur.
- **Yazma:** cevapla aynı INSERT'te, kendi kayıt noktasında. NUL ve eşi olmayan vekil karakterler önce temizlenir;
  veritabanı yine reddederse cevap adımsız yazılır. Boyut `conversation_steps_chars`; aşarsa önce sonuçlar, sonra
  girdiler düşer, adlar kalır. Göçten önceki cevaplarda boştur.
- **Silme:** sohbetle birlikte (kişi, saklama işi, kullanıcı ya da kurum silinince CASCADE).

### Kişisel projeler (KPA, ADR-110, göç 0128; hazır prompt'lar PPY, göç 0130; paylaşım PPY, göç 0131)

```sql
CREATE TABLE projects (                         -- kullanıcının genel sohbetteki kendi projesi
  tenant_id uuid REFERENCES tenants ON DELETE CASCADE, id uuid, PRIMARY KEY (tenant_id, id),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,   -- sahibi; başkası yalnızca paylaşımla (uygulamada
                                                                   -- tek kural, kurum yöneticisine ayrıcalık yok: 404)
  name text (1–80), instructions text NOT NULL DEFAULT '' (≤ 20000; etkin sınır project_instructions_chars),
  version int NOT NULL DEFAULT 1,               -- yazma ve paylaşım değişikliğinde artar; UPDATE sürüm koşullu
  instructions_by_other bool NOT NULL DEFAULT false,   -- kayıtlı talimatı en son sahibi olmayan biri değiştirdi
  created_at, updated_at,
  UNIQUE (tenant_id, user_id, id)               -- göç 0131'den önceki sohbet FK'sinin hedefi (geri alma için durur)
);  -- RLS + FORCE (USING + WITH CHECK); dizin (tenant_id, user_id, updated_at DESC). Ad ve talimat müşteri verisi:
    -- hisar_ro okuyamaz, loglanmaz, denetim kaydına yazılmaz. Talimat kayıtta kurumun koruma profiliyle denetlenir;
    -- maskelendiyse maskeli saklanır.

CREATE TABLE project_prompts (                  -- projenin hazır prompt'ları (PPY): seçilince yazma kutusuna gelir
  tenant_id uuid REFERENCES tenants ON DELETE CASCADE, id uuid, PRIMARY KEY (tenant_id, id),
  project_id uuid NOT NULL, FOREIGN KEY (tenant_id, project_id) REFERENCES projects ON DELETE CASCADE,
  name text (1–80), body text (1–100000; etkin sınır chat_message_max_chars),
  version int NOT NULL DEFAULT 1, created_at, updated_at
);  -- RLS + FORCE (USING + WITH CHECK); dizin (tenant_id, project_id, created_at). Projedeki yetki uygulamada
    -- denetlenir. Ad ve metin müşteri verisi: hisar_ro okuyamaz, loglanmaz, denetim kaydına yazılmaz. Sayı
    -- project_prompts_max. Kayıtta koruma denetimi yok: iletiyle gönderilince geçitte denetlenir.

CREATE TABLE project_shares (                   -- sahibin verdiği yetki (PPY)
  tenant_id uuid REFERENCES tenants ON DELETE CASCADE, id uuid, PRIMARY KEY (tenant_id, id),
  project_id uuid NOT NULL, FOREIGN KEY (tenant_id, project_id) REFERENCES projects ON DELETE CASCADE,
  user_id uuid REFERENCES users(id) ON DELETE CASCADE, group_path text (1–200), everyone bool,   -- tam olarak biri
  level text CHECK (level IN ('view', 'edit')), created_at     -- everyone yalnızca view
);  -- RLS + FORCE (USING + WITH CHECK); hisar_ro okuyamaz. Özne başına tek satır (kısmi benzersiz dizinler). users
    -- FK'si kuruma bakmaz: kişinin bu kurumda olduğunu servis denetler. Sayı project_shares_max.
```

- **Paylaşım (PPY):** erişim sahip > düzenleyen > görüntüleyen; kişiye, gruba (üst gruba verilen alt gruplara iner) ya
  da bütün kuruma verilir, en geniş yetki geçerlidir. Grup silinince o yolun ve altının satırları aynı işlemde gider
  (`GroupReferences`, `kind = "project"`); aynı adla açılan grup yetkiyi devralmaz. Tam liste yalnızca sahibe görünür,
  ötekiler sayıları görür.
- **Bilinen sınırlar:** herkesi kapsayan bir departmanla paylaşmak tüm kuruma açma iznini gerektirmez. Kişi araması
  kurumun grup adlarını her üyeye gösterir; üyesi olmayan grup bulunmaz. `project_shares_max = 0` satırları silmez,
  etkisiz bırakır.
- **Sohbet gizliliği:** proje sahibi ve paylaşılan kişiler birbirinin projedeki sohbetini görmez; `conversation_count`
  isteyenin kendi sohbetleridir.
- Proje silinince sahibin sohbetleri, iletileri, ekleri ve geri bildirimi gider (servis siler); sohbet resimleri işlem
  sonrası. Başkalarının projedeki sohbetleri projesiz kalır. Kullanıcı silinince sohbetleri ve projeleri CASCADE:
  paylaştığı projeler herkes için gider, ona verilen paylaşımlar düşer.
- Saklama: proje kullanıcı silene kadar durur; proje sohbetleri bugünkü `conversation_retention_days` süpürücüsüyle
  gider (proje kalır).
- Kurum `projects_per_user = 0` yaparsa veri silinmez (uçlar 403).
- Göç 0130 geri alınırsa `project_prompts` düşer, 4.000'den uzun talimat kesilmez; eski CHECK `NOT VALID` eklendiği
  için talimatı uzun projenin sonraki her güncellemesi (ad değişikliği dahil) reddedilir.
- Göç 0131 geri alınırsa paylaşımlar, sürümler ve `instructions_by_other` düşer; başkasının projesindeki sohbetler projesiz
  kalır.

## Sohbet geri bildirimi (ADR-036, göç 0026)

```sql
CREATE TABLE message_feedback (                 -- RLS + FORCE; hisar_ro okuyamaz; içerik loglanmaz
  tenant_id, id, conversation_id + seq (FK → conversation_messages, CASCADE), user_id (FK users, CASCADE),
  assistant_id | collection_id (en çok biri; genel asistanda ikisi de boş — göç 0028; FK CASCADE), rating (+1 / -1), reason (yalnızca -1:
  wrong | incomplete | bad_source | irrelevant | other), note (≤ 500, maskeli),
  shared bool, shared_question (≤ 2000) / shared_answer (≤ 4000) / shared_sources   -- YALNIZCA shared ise, maskeli
  candidate_status none | pending | accepted | dismissed, created_at, updated_at,
  UNIQUE (tenant_id, conversation_id, seq, user_id)
);  -- CHECK: paylaşılmayan satırda içerik yok; ileti / konuşma silinince geri bildirim de silinir
```

## Asistan avatarı (ADR-039, göç 0031)

```sql
ALTER TABLE assistants ADD COLUMN avatar text;   -- preset:<ikon>-<ton> | upload | NULL (addan türetilen hazır)
CREATE TABLE assistant_avatars (                 -- yüklenen görsel: 256×256 WebP, meta veri yok; RLS + FORCE
  tenant_id, assistant_id PK (FK assistants, CASCADE), image bytea (≤ 64 KB), sha256, updated_at
);
```

## Genel asistan ayarı (ADR-037, göç 0028, 0122–0125, 0127, 0129, 0137, 0138)

```sql
CREATE TABLE tenant_general_assistant (           -- RLS + FORCE, hisar_ro kapalı (göç 0136); satır yoksa varsayılan: açık, varsayılan talimat
  tenant_id PK → tenants (CASCADE), enabled bool DEFAULT true, instructions text (≤ 4000, kurum talimatı),
                                                   -- varsayılan metin kodda (`GeneralAssistantSettings`); göç 0137 (AHD2)
                                                   -- boş talimatlı satırlara yazdı. Kurum boş kaydederse boş kalır
  changed_by, changed_at,
  -- GY (göç 0122): genel sohbet yetenek anahtarları, NOT NULL; adlar `GeneralSwitch` (studio sözleşmesi)
  code_exec bool DEFAULT true, file_upload bool DEFAULT true, documents bool DEFAULT true,
  user_memory bool DEFAULT true, web_search bool DEFAULT false,
  plan_mode_allowed bool DEFAULT true,             -- GY göç B (0123): genel sohbette plan modu ("Gerektiğinde")
  charts bool DEFAULT true,                        -- GY göç C (0124): genel sohbette grafik (`chart` görev skill'i)
  presentations bool DEFAULT true,                 -- GY göç C (0124): genel sohbette sunum (kurum sunum kısıtıyla)
  reasoning_effort text NULL CHECK (IN none, minimal, low, medium, high, xhigh, max),
                                                   -- RE (0125): genel sohbetin düşünme seviyesi (`ReasoningEffort`);
                                                   -- varsayılansız, NULL → modele gönderilmez (sunucu varsayılanı)
  voice_call bool DEFAULT false,                   -- GSA (0127): genel sohbette sesli görüşme; varsayılan kapalı
  voice text NULL CHECK (length 1–40)              -- GSS (0129): görüşmenin sesi (hazır ses adı ya da kurum sesi
                                                   -- UUID'si; FK yok, ANAYASA §2); NULL → görüşme sesi (Duru).
                                                   -- Uygunluk kaydetmede ve bilette voice sözleşmesiyle
  name text NULL CHECK (1–40 karakter),            -- IKK (0138): kurumun verdiği ad; NULL → "Genel asistan"
  avatar text NULL CHECK (preset:<ikon>-<ton>),    -- IKK: hazır simge; NULL → varsayılan simge. İkisi de modele gitmez
  setup_state text DEFAULT 'pending' CHECK (IN pending, reminder, done)
                                                   -- IKK: ilk kurulum (`GeneralSetupState`); satır yoksa `pending`
);  -- portal-api yazar (`studio.assistants.manage`), agent-service okur (temel talimatın ardına ekler)

CREATE TABLE general_assistant_collections (      -- GY (göç 0122): genel sohbete bağlı koleksiyonlar
  tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  collection_id uuid NOT NULL,                    -- FK yok (ADR-060): silinince `studio.on_collection_deleted` kaldırır
  PRIMARY KEY (tenant_id, collection_id)
);  -- RLS + FORCE (USING + WITH CHECK); hisar_ro kapalı; hisar_app SELECT, INSERT, DELETE (bağ bütünüyle yazılır)
```

İlk kurulum (IKK) yalnız portal ekranının akışıdır, yetki sınırı değildir. Kurulum tek koşullu yazımla `done` olur
(`setup_state <> 'done'`). Göç 0138 var olan kurumları (`active`, `suspended`) bir kez işaretledi: talimatı boş ya da
hazır metinle aynıysa (satırı yoksa açarak) `reminder`, değilse `done`. `reminder`, ad ya da talimat gerçekten
değişince `done` olur.

Satırı olmayan kurumun anahtarları koddaki varsayılandır (`GeneralAssistantSettings`); sütun varsayılanıyla
eşitliğini `tests/db/test_general_assistant.py` denetler. Bağlı koleksiyonları yalnızca `studio.assistants.manage`
görür ve yazar (PUT'ta koleksiyon bu kurumda ve etkin olmalı); çalışmada kullanıcının erişebildiği kadarıyla aranır.
Yetim bağ `hisar_dangling_references{reference="general_assistant_collections.collection"}`.

## Kurum logosu (IKK, göç 0139)

```sql
CREATE TABLE tenant_logos (                      -- platform; RLS + FORCE (USING + WITH CHECK), hisar_ro kapalı
  tenant_id PK → tenants (CASCADE), image bytea (≤ 64 KB), sha256, updated_at
);  -- yeniden kodlanmış WebP (oran korunur, uzun kenar 512, meta veri yok); ham dosya ve dosya adı saklanmaz
```

## Sohbet ekleri (ADR-038, göç 0030)

```sql
CREATE TABLE conversation_attachments (           -- RLS + FORCE; hisar_ro okuyamaz; içerik loglanmaz
  tenant_id, id, user_id (FK users, CASCADE),
  conversation_id + message_seq                   -- ikisi birlikte: gönderilince bağlanır (FK conversations, CASCADE)
  filename, doc_type, chars, truncated bool,
  content text (≤ 200 000)                        -- dosyadan ÇIKARILAN METİN; ham dosya hiçbir yerde saklanmaz
  created_at
);  -- bağlanmamış (gönderilmemiş) ek 24 saatte süpürücüyle silinir
```

### Sohbet resimleri (GR, göç 0126; K6, K8, K9)

```sql
ALTER TABLE conversation_attachments ADD image_key text;   -- resim eki: nesne anahtarı; metin eki NULL
-- CHECK conversation_attachments_image: image_key IS NULL OR (content = '' AND chars = 0 AND raw_key IS NULL)
-- doc_type 'image'; resim satırı metin bütçesini yemez, sandbox'a girmez; anahtar hiçbir yanıtta dönmez
```

- **Nesne:** `conversations` kovası, `images/<kurum>/<kişi>/<ek>` (yalnızca temizlenmiş, meta verisiz WebP). `<kişi>`
  Keycloak konusunun SHA-256 özetinin ilk 32 onaltılığı (deterministik, yol güvenli): kişi çıkarılınca olaydaki
  konudan aynı önek bulunur. Anahtar sunucuda üretilir; okuyucu kurumun biçimli anahtarı dışında depoya sormaz.
  Yükleme önce nesneyi, sonra satırı yazar; satır yazılamazsa nesne silinir.
- **Silme (satır aynı işlemde, nesne işlem sonrası; nesne silinemezse süpürücü yetim olarak toplar; olmayan nesneyi
  silmek başarıdır):** tekil ve toplu konuşma silme (anahtarlar silmeden önce aynı işlemde); asistan / koleksiyon
  silinince olay tüketicisi ve saklama işi (anahtarlar silen ifadenin anlık görüntüsünden: silinmeyen konuşmanın
  resmi seçilmez); gönderilmemiş resim 24 saatte; kişi kurumdan çıkarılınca satırlar `users` CASCADE, nesneler
  `platform.user_removed` tüketicisiyle (`conversations.on_user_removed`, kişi öneki). Kişi çıkarılıp hemen geri
  eklenirse gecikmeli tüketici bu arada yüklenen resimlerini de silebilir (konu aynı; zararsız, model adını görür).
- **Süpürücü (ingest-worker `conversations.sweep_images`, saatlik; `conversations-sweep` kullanıcısı):** kurum önekinde
  `conversation_retention_days` + 1 günden eski nesne; satırı olmayan ve 1 günden eski (yetim) nesne; kurum dizininde
  olmayan kurumun öneki toptan (K9). Arızada güvenli: dizin okunamaz ya da boşsa toptan silme yok (log +
  `hisar_image_sweep_skipped_total`); önek UUID değilse dokunulmaz; dizinde olan (askıdaki dahil) kurumun öneki kalır;
  kurum kaydı durumundan bağımsız hâlâ varsa kalır; önekte 1 günden genç nesne varsa kalır.
- **Bilinen davranış (K6 + K8):** konuşma saklama süresi son iletiden, süpürücü nesne yaşından sayar: 90 günden uzun
  süren konuşmada eski resim silinir, model resmin yerine adını görür.
- **Yedek:** nesne deposu yedeği (`infra/backup/backup.sh`, bütün kovalar) resmi `BACKUP_KEEP` süresince tutar;
  kabul 3'teki süre canlı depo içindir.

## Soru konuları (ADR-033, göç 0024)

```sql
CREATE TABLE question_insights (tenant_id PK, enabled bool DEFAULT false, salt text, changed_by, changed_at);
CREATE TABLE assistant_questions (               -- yalnızca kurum açtıysa; portal sohbeti
  tenant_id, id, assistant_slug, person text (kurum tuzlu sha256 — yalnızca farklı kişi sayımı),
  question text (≤ 1000, KİŞİSEL VERİ DESENLERİYLE MASKELİ), embedding vector(1024), created_at,
  not_found bool   -- arama kaynak bulamadı (olgu; cevabın içeriğini söylemez, AHD)
);  -- QUESTION_RETENTION_DAYS (30) sonra silinir; ayar kapanınca hemen silinir; hisar_ro okuyamaz
CREATE TABLE question_topics (tenant_id, assistant_slug, rank, label, questions, people, not_found, computed_at);
    -- gece işi: yalnızca en az QUESTION_TOPIC_MIN_PEOPLE (5) farklı kişinin sorduğu konular yazılır; hisar_ro kapalı (göç 0136):
    -- label kümedeki gerçek bir sorudur
```

## Kurum SSO'su (ADR-034, göç 0025)

```sql
CREATE TABLE tenant_sso (                       -- kurum başına tek satır; RLS + FORCE; hisar_ro okuyamaz
  tenant_id PK, protocol oidc|saml, provider entra|adfs|google|okta|other, metadata_url (https, genel),
  client_id, client_secret (YALNIZCA onay beklerken; onay/retle NULL), domain (kurumlar arası UNIQUE),
  domain_token, domain_verified_at, email_claim, group_claim,
  group_map jsonb                               -- geçiş (ANAYASA §15.30): YT2 öncesi eşleme, kc-sync-realms taşır
                                                --   ve boşaltır; sonra göçle düşer. Eşleme Keycloak'ta (YT2 K7)
  status draft|submitted|approved|rejected, live bool (Keycloak'ta kurulu), enabled bool (sahip kapatabilir),
  submitted_by/at, reviewed_by/at, review_note, updated_at
);
-- tenant_sso_queue(): bekleyen ve canlı bağlantılar, sır ve eşleme olmadan — yalnızca hisar_ops
```

## Asistan koşu özeti (ADR-031, göç 0020)

```sql
CREATE TABLE assistant_runs (                   -- asistan çağrısı başına bir satır, İÇERİKSİZ
  tenant_id uuid NOT NULL, id uuid NOT NULL, PRIMARY KEY (tenant_id, id),
  assistant_slug text NOT NULL, channel text CHECK (channel IN ('portal', 'api', 'embed', 'eval')),  -- sonra 'preview', 'task' (0064), 'voice' (0090)
  started_at timestamptz NOT NULL, duration_ms int NOT NULL,
  outcome text CHECK (outcome IN ('answered', 'not_found', 'error', 'cancelled')),  -- cancelled: göç 0081, Durdur; not_found: arama kaynak bulamadı, cevap modelin (AHD)
  error_code text, error_category text CHECK (… 'limit','guard','context','timeout','model','search','internal'),
  guard_rule text CHECK (guard_rule ~ '^[A-Za-z0-9_]{1,24}$'),   -- TCKN, IBAN… ya da "word"; kelime asla
  tool_calls jsonb NOT NULL DEFAULT '[]',       -- [{tool, ok, error?}] — araç girdisi/çıktısı yok
  request_id text CHECK (request_id ~ '^[0-9a-f]{32}$'),         -- kullanıcının gördüğü referans kodu
  prompt_tokens int, completion_tokens int,
  CHECK ((outcome = 'error') = (error_code IS NOT NULL))
);  -- RLS + FORCE; agent-service yazar, portal okur; UPDATE yok. Soru, cevap, kullanıcı kimliği YOK (ANAYASA §7.7).
    -- Saklama: ingest-worker süpürücüsü ASSISTANT_RUN_RETENTION_DAYS (90) günden eskisini siler.
```

## Fiyat (ADR-030, göç 0018 / 0019)

```sql
CREATE TABLE tenant_billing (                   -- kurum fiyatı: liste × çarpan; aylık bütçe (kurum biriminde)
  tenant_id uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
  price_factor numeric(6,4) NOT NULL DEFAULT 1 CHECK (0 < price_factor <= 10),
  monthly_budget numeric(14,2) CHECK (>= 0),    -- boş = sınırsız
  updated_by text, updated_at timestamptz
);  -- RLS + FORCE; hisar_app yalnızca okur, yazma set_tenant_billing() ile yalnızca hisar_ops (denetim kaydı aynı işlemde)
CREATE TABLE model_prices (                     -- liste fiyatı geçmişi; kiracı verisi değil (tenant_id yok)
  id bigserial PRIMARY KEY, model text NOT NULL,          -- dışarıya görünen ad, ör. hisar-qwen2.5-14b
  price_in, price_out numeric(14,4) NOT NULL CHECK (>= 0), -- 1M token
  currency text NOT NULL, changed_by text NOT NULL, reason text NOT NULL (3–300), created_at timestamptz
);  -- yalnızca eklenir: hisar_ops SELECT + INSERT, UPDATE/DELETE kimsede yok; hisar_app erişemez.
    -- Güncel fiyat = modelin son satırı, yoksa models.toml başlangıç değeri.
```

## Kısıtlar

```sql
CREATE TABLE limits (
  tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  key         text NOT NULL,              -- katalog: hisar_core/limits/catalog.py
  value       bigint NOT NULL CHECK (value >= 0),
  updated_by  text NOT NULL,
  updated_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, key)
);
-- RLS + FORCE + limits_tenant politikası
```

Yalnızca varsayılandan farklı olan kiracı değerleri tutulur; satır yoksa
`infra/limits.toml` geçerlidir (`docs/11-kisitlar.md`).

## Idempotency

```sql
CREATE TABLE idempotency_keys (           -- hisar_ro kapalı (göç 0136)
  tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  key           text NOT NULL,
  scope         text NOT NULL,            -- 'api_keys.create', 'runs.create:<anahtar izi>' (H20 adım 7c),
                                          -- 'connections.connect' (MCP ve REST API bağlantısı, DZ3 A3)
  request_hash  text NOT NULL,            -- gövdenin sha256'sı
  response      jsonb,                    -- GİZLİ DEĞER İÇERMEZ (docs/03); NULL = sürüyor
  created_at    timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, scope, key)
);
-- RLS + FORCE + politika; 24 saatten eski kayıtlar yok sayılır ve temizlenir
```

Önce satır ayrılır (`response` NULL), dış çağrı yapılır, sonra yanıt yazılır:
aynı anahtarla eşzamanlı ikinci istek birincil anahtara çarpar ve
`idempotency_in_progress` alır — iki LiteLLM anahtarı oluşmaz. Dış çağrı hata
verirse ayrılan satır silinir.

## Denetim kaydı

```sql
CREATE TABLE audit_log (
  id          bigserial PRIMARY KEY,
  tenant_id   uuid NOT NULL,
  user_id     uuid,
  actor_type  text NOT NULL,     -- user | assistant | system
  action      text NOT NULL,
  resource    text,
  detail      jsonb,
  created_at  timestamptz NOT NULL DEFAULT now()
);
REVOKE UPDATE, DELETE ON audit_log FROM hisar_app;
-- ve RLS + FORCE + audit_log_tenant politikası (müşteri yalnızca kendi izini görür)
```

Yazılan olaylar (security Z12):

| `action` | Ne zaman | `user_id` |
|---|---|---|
| `tenant.signup_requested` | Başvuru | başvuran |
| `tenant.approved` / `tenant.rejected` / `tenant.activated` | Operatör onayı | — (`detail.by` operatör) |
| `tenant.provisioning_failed` | Kurulum yarıda kaldı (`detail.error`) | — |
| `tenant.suspended` / `tenant.reactivated` | Askıya alma | — |
| `auth.login` / `auth.logout` | Kiracıya giriş/çıkış (`detail.ip`); Keycloak arka kanal çıkışı `detail.via = backchannel` (Y11) | kullanıcı |
| `user.invited` / `user.updated` / `user.removed` | Kullanıcı yönetimi; `user.updated` eski rolü `detail.from_role` (Y11) | işlemi yapan (`detail.by` da) |
| `role.created` / `role.updated` / `role.deleted` / `role.granted` / `role.revoked` | Kurum rolü (YT2; Keycloak'ta bileşik rol; izin listesi, atama sayısı — `detail.by`) | işlemi yapan |
| `group.created` / `group.deleted` / `group.member_added` / `group.member_removed` / `group.roles_set` / `group.sso_set` | Kurum grubu (YT2; Keycloak realm grubu; eklenen / çıkarılan rol, SSO eşlemesinde değer sayısı — değer yok) | işlemi yapan |
| `user.access_changed` | Kişinin etkin izinleri ya da grupları değişti (EG): izdüşüm yazımında eski / yeni farkı, aynı işlemde — `detail.cause` tetikleyen olay ya da `login` / `sso_login` / `reconcile`, `by`, `via` (rol / grup), `permissions_added|removed`, `groups_added|removed`; fark yoksa kayıt yok. `resource` etkilenen kişi | işlemi yapan (sistemse boş) |
| `user.role_reconciled` | `users.role` izdüşümü Keycloak'taki sistem rolüne göre düzeltildi (`kc-sync-realms`; YT1; izin farkı rapora yazılır, denetime değil) | sistem |
| `api_key.created` / `api_key.deleted` | Anahtar yönetimi | işlemi yapan (`detail.by` da) |
| `task.result_emailed` | Görev sonucu sahibine e-postayla gitti (`run_id`, `chars`; metin yok, TB3) | — |
| `assistant.eval_set_saved` / `assistant.eval_started` | Değerlendirme seti kaydı (soru sayısı) / koşu (`run_id`, taslak mı) — içerik yazılmaz | — (`detail.by`) |
| `assistant.template_exported` | Asistan katalog şablonu olarak dışa aktarıldı (`version`; içerik yazılmaz, SD) | — (`detail.by`) |
| `assistant.template_applied` | Şablonun yeni sürümü taslağa uygulandı (`template`, `from`, `to`; SK) | — (`detail.by`) |
| `assistant.template_update_dismissed` | Şablon sürümü için "şimdilik değil" (`template`, `version`; SK) | — (`detail.by`) |
| `assistant.published` / `assistant.restored` | Taslak yeni sürüm olarak yayınlandı / eski sürüm yeni sürüm olarak geri yüklendi (`version`, `from`) — not yazılmaz | — (`detail.by`) |
| `tenant.publish_rules_changed` | Kurumun yayın kuralları değişti (`min_eval_score`, `require_eval`) | — (`detail.by`) |
| `skill.created` / `updated` / `published` / `restored` / `deleted` | Kurum skill'i (kısa ad, sürüm, tarama uyarı sayısı; içerik yazılmaz, ADR-045) | — (`detail.by`) |
| `file.generated` / `file.downloaded` | Sandbox'ın ürettiği dosya teslim edildi / indirildi (boyut, asistan; içerik yok, ADR-042) | — (`detail.by`) |
| `run.detail_viewed` | Koşunun maskeli ayrıntısı okundu (koşu kimliği; içerik yazılmaz, KAY) | — (`detail.by`) |
| `limit.changed` | Kısıt değişikliği (eski, yeni, gerekçe; varsayılana dönüşte `reset: true`) | — |
| `sso.saved` / `sso.domain_verified` / `sso.submitted` / `sso.enabled` / `sso.disabled` / `sso.withdrawn` | Kurum SSO sihirbazı (ADR-034; alan — sır yok). Eski `sso.groups_changed` YT2'de kalktı (eşleme grup başına: `group.sso_set`) | — |
| `sso.groups_migrated` | YT2 öncesi SSO grup eşlemesi Keycloak IdP eşleyicisine taşındı (`kc-sync-realms`; kural sayısı) | sistem |
| `sso.approved` / `sso.rejected` / `sso.removed` | Operatör kararı (`detail.by` operatör, gerekçe) | — |
| `user.sso_joined` | SSO ile ilk giriş (grupları Keycloak'ın IdP eşleyicisinden; eski `user.sso_groups_synced` YT2'de kalktı) | kullanıcı |
| `auth.sso_refused` | Kurum sağlayıcısından gelen giriş bağlanmadı (`reason`: alan dışı e-posta, kullanıcı sınırı) | — |
| `voice.phone_assigned` / `voice.phone_reassigned` / `voice.phone_disabled` | Operatör telefon numarasını kuruma atadı / aynı kurumda başka asistana atadı / kapattı (TEL, ADR-106; voice'un yazma fonksiyonları `audit_append_ops` ile, aynı işlemde). `resource` numara kimliği, `detail.ref` asistan kimliği; numaranın kendisi yazılmaz | — (`detail.by` operatör) |

**Operatör işlemi denetim kaydı (göç 0117, platform, TEL adım 2a).** `audit_append_ops(p_tenant, p_action, p_resource, p_ref, p_by)` (SECURITY DEFINER, sahibi `hisar_owner`, `search_path` sabit): kiracılar arası operatör yazması kurumun `audit_log` satırını bu fonksiyonla ekler; biçim `PgAuditLog.append` ve `set_tenant_billing` ile aynı (`actor_type 'system'`, `detail = {by, ref}`). Eylem gövdedeki sabit kümede olmalı (bugün yalnızca üç `voice.phone_*` eylemi; kümeyi yalnızca platform göçü genişletir), `p_resource` 1–64 karakter, `p_by` boş değil ve en çok 200 karakter (dışı `22023`); kurum `tenant_directory`'de yoksa `P0002`. Kurum bağlamını işlem yerel kurar, önceki değeri geri yükler; FORCE RLS `WITH CHECK` yalnızca `p_tenant`'a yazdırır. **EXECUTE:** `PUBLIC`'ten geri alınır, hiçbir role verilmez — yalnızca sahip çalıştırır, yani yalnızca göçle kurulmuş SECURITY DEFINER fonksiyonların içinden (bugün voice'un `voice_phone_assign` / `voice_phone_disable`'ı); `hisar_app`, `hisar_ro`, `hisar_ops` ve `hisar_m_*` doğrudan çağıramaz.

Operatör kimliği `operator:<os kullanıcısı>@<makine>`; makineye erişimi olan biri
taklit edebilir (bilinen sınır). Güçlü kimlik 1.9'da yönetim makinesi + SSH/bastion
kaydıyla; uzun vadede `audit_log` ayrı depoya veya hash zinciriyle dışa aktarılır.

Yalnızca ekleme. Langfuse denetim sistemi DEĞİLDİR — kayıtları silinebilir,
değişmezlik garantisi yoktur. Müşteriye gösterilecek denetim izi burada tutulur.

## Silme davranışı

Müşteri doküman silerse (YT3 K12): önce **Silinenler**'e gider — parçalar aynı işlemde `is_active = false`
(aramadan hemen çıkar), kayıt ve ham dosya `deleted_retention_days` gün durur, geri alınır. Süre dolunca
(`knowledge.purge_deleted`) ya da sahibin hemen imhasında (`purge=true`, KVKK) kalıcı silme:
1. `chunks` ve `documents` satırları aynı işlemde silinir
2. `audit_log`'a silme kaydı düşer (aynı işlem)
3. Nesne deposundaki nesneler (tüm sürümler, `t/<t>/c/<c>/d/<d>/` öneki) işlem sonrası silinir;
   başarısız olursa **süpürücü** (ingest-worker'da periyodik iş) DB'de karşılığı olmayan
   önekleri toplar. İşlenmekte olan dokümanın işi, satır yoksa sessizce biter.

**Kurum sunum şablonu (göç 0121, SM; security koşul 11, SM teslim notu 6).** Süpürücü yok; sıra ve idempotentlik
yetimi önler:
1. Silmede önce nesneler (şablon ve varsa logo) docgen-service'te silinir; olmayan nesneyi silmek başarıdır.
2. Sonra satır silinir ve `audit_log`'a kayıt düşer (aynı işlem).
3. Nesne silinemezse istek hata döner, satır kalır; aynı istek tekrarlanabilir (1. adım idempotent). Satır
   kalmadıkça nesne yetim kalmaz; yarıda kalan yüklemede nesne aynı istekte silinir (bkz. docgen modülü bölümü).

Kurum silinirken (uygulama kurum silemez; yalnızca sahip rol, elle) satırlar CASCADE ile gider; nesne deposunda
`docgen/<kurum>/` öneki toptan silinir. Önek kurum kimliğiyle başladığı için başka kurumun nesnesine dokunmaz.

**Kurum silinirken sohbet resimleri (GR, K9).** Satırlar CASCADE ile gider. `conversations` kovasında
`images/<kurum>/` önekini resim süpürücüsü kurum dizininden çıktıktan sonraki ilk koşuda (önekte 1 günden genç nesne
yoksa) toptan siler; beklemeden silmek için operatör aynı öneki nesne deposunun kök kullanıcısıyla elle siler
(docs/08 › Nesne deposu). Önek kurum kimliğiyle başladığı için başka kurumun nesnesine dokunmaz.

**Kurum silinirken sohbet dosyaları (CAK).** `sandbox` kovasında `workspaces/<kurum>/` önekini süpürücü toplamaz
(yalnız dizindeki kurumları gezer); operatör elle siler (docs/08 › Nesne deposu).

Yedekleme politikası 30 gün saklıyorsa "hemen silindi" diyemezsiniz. Sözleşmede
saklama ve silme süreleri açıkça yazılmalı.

**Operatör sayıları (göç 0017).** `tenant_ops_stats()` (SECURITY DEFINER, yalnızca `hisar_ops`) kurum başına
kullanıcı / koleksiyon / doküman / asistan sayısı, son denetim kaydı zamanı ve LiteLLM takımını döner; RLS atlanmaz
(her kurum için `app.tenant_id` kurulur), satır içeriği dönmez (ADR-029).

## Kişisel veri silme talebi (KVKK md. 11)

Bir kişi (kurum kullanıcısı) verisinin silinmesini isterse operatör şu yerlerin hepsine bakar. Müşterinin
dokümanlarındaki kişisel veri kurumun sorumluluğundadır (doküman silme yukarıda); burada platformun kendi tuttuğu
kayıtlar var:

| Yer | Ne var | Nasıl silinir |
|---|---|---|
| Postgres `users` | e-posta, Keycloak konusu, rol | portalda kullanıcıyı kaldır (`DELETE /users/{id}`) |
| Keycloak kullanıcı | e-posta, ad, parola özeti | portaldan kaldırma yalnızca üyeliği siler (hesap başka kuruma katılabilir); silme talebinde operatör hesabı Keycloak yönetiminden siler (`hisar` realm › Users › Delete) |
| Keycloak `event_entity` | userId, IP, istemci, hata türü (90 gün, `eventsExpiration`); yazılan kullanıcı adı **tutulmaz** (26.4, canlı doğrulandı) | `DELETE FROM event_entity WHERE user_id = '<id>'` (keycloak veritabanı, `kc_user`) |
| Loki | erişim logu (IP, yol), uygulama logu (`tenant_id`, `user_id`); saklama `OBS_RETENTION` (sunucuda 30 gün) | `make log-forget v=<userId>` ve aynı şekilde IP / e-posta; `make log-forget-status` |
| `audit_log` | kim ne yaptı (user_id) | yalnızca ekleme; yasal saklama yükümlülüğü gerekçesiyle tutulur, aydınlatma metninde yazılı |
| `conversations` / `conversation_messages` / `conversation_summaries` | kişinin portal sohbetleri: soru ve cevap metni (ADR-032), cevabın araç adımları (girdi ve izin listesindeki sonuç, maskesiz; KAY), uzun konuşmanın özeti (AM2) | kullanıcı kaldırılınca CASCADE; kişi kendisi `DELETE /conversations`; saklama `conversation_retention_days` (90) |
| `projects` | kişinin proje adları ve kalıcı talimatları (KPA, ADR-110) | kullanıcı kaldırılınca CASCADE (kendi sohbetleriyle; paylaştığı proje herkes için gider, başkalarının sohbetleri projesiz kalır); kişi kendisi `DELETE /projects/{id}`; saklama süresi yok (kişi silene kadar), proje sohbetleri `conversation_retention_days` ile gider |
| `run_details` | kurum açtıysa kişinin portal sohbeti ve görev koşularında aranan metin, komut, bağlı sisteme giden alanlar ve izin listesindeki sonuçlar; maskeli, kırpılmış (KAY) | üye silinince olayla (`harness.on_user_removed`); koşu silinince CASCADE; saklama `run_detail_retention_days` (30); yedekte `BACKUP_KEEP` süresince kalır |
| `project_prompts` | kişinin projesindeki hazır prompt adları ve metinleri (PPY, ADR-110 Ek 1) | proje silinince ve kullanıcı kaldırılınca (projesiyle) CASCADE; kişi kendisi `DELETE /projects/{id}/prompts/{prompt_id}`; saklama süresi yok (kişi silene kadar) |
| `project_shares` | projenin kiminle paylaşıldığı: kişi kimliği ya da grup yolu ve yetki (PPY, ADR-110 Ek 1) | paylaşılan kişi, proje ya da sahibi kaldırılınca CASCADE; grup silinince aynı işlemde; sahibi listeden çıkarır, kişi kendisi `DELETE /projects/{id}/shares/me` |
| Kişi araması (`POST /projects/share-candidates`) | aranan metin ve bulunan e-postalar (PPY) | saklanmaz, loglanmaz: metin gövdede gider, yanıtta en çok 10 kişinin kimliği ve e-postası; kişi başına dakikalık sınır |
| `message_feedback` | kişinin cevaplara geri bildirimi; paylaştıysa maskeli soru + cevap (ADR-036) | konuşma / kullanıcı silinince CASCADE; kişi geri çekebilir (`DELETE …/feedback`); saklama konuşmanınki kadar; ayrı süre sınırı şimdilik yok (ADR-036 madde 5, bilinçli karar). Sete eklenen soru `eval_cases`'e yöneticinin düzelttiği metinle geçer |
| `conversation_attachments` | kişinin sohbete eklediği dosyanın çıkarılmış metni (ADR-038); ham dosya saklanmaz; resimde metin yok, nesne anahtarı (GR) | konuşma / kullanıcı silinince CASCADE (konuşma saklama süresiyle birlikte gider); gönderilmemiş ek 24 saatte silinir; kişi gönderilmemiş eki kaldırabilir |
| Sohbet resmi (nesne deposu `conversations/images/<kurum>/<kişi>/`) | kişinin sohbete eklediği resim, temizlenmiş (meta verisiz WebP; GR) | konuşmayla (tekil / toplu silme, asistan / koleksiyon silinmesi, saklama işi); kişi çıkarılınca olayla (`conversations.on_user_removed`); süpürücü `conversation_retention_days` + 1 günden eskiyi ve yetimi siler; yedekte `BACKUP_KEEP` süresince kalır |
| Sohbetin çalışma alanı (nesne deposu `sandbox/workspaces/<kurum>/<konuşma>.tgz`; CAK) | kod çalıştırmanın sohbette ürettiği ve değiştirdiği dosyalar; platformun koyduğu ekler (`input/`) ve skill'ler girmez | sohbet silinince (tekil, toplu, proje, asistan / koleksiyon silinmesi) işlem sonrası; kişi çıkarılınca yalnız süpürücüyle: son kayıttan `sandbox_workspace_ttl_min` (varsayılan ve en çok 24 saat) sonra. Silme sırasında süren koşu arşivi yeniden yazabilir, depo o an silemeyebilir; kalanı aynı süpürücü siler. Yedekte `BACKUP_KEEP` süresince kalır |
| `assistant_questions` / `question_topics` | kurum açtıysa maskeli soru + tuzlu kişi anahtarı; k-anonim konular (ADR-033) | 30 gün sonra kendiliğinden; kurum ayarı kapatınca hepsi; kişi kendi silme talebinde: tuzlu anahtarla `DELETE FROM assistant_questions WHERE person = …` |
| `store` / `store_vectors` (AM5) | kişinin bellek notları, bellek ayarı ve genel sohbette düşünme seviyesi (GDS; ayarla aynı kayıt) | üye silinince olayla (`harness.on_user_removed`); kişi notları Belleğim'den silebilir (ayar kaydı kalır); `memory_retention_days` sonunda saklama işi |
| `mcp_pending_actions` / `checkpoints*` | karar bekleyen kartın argümanı, durmuş koşunun iletileri | üye silinince karar bekleyenler ve onların checkpoint'i olayla; karar verilmiş kart denetim için kalır |
| Langfuse | yalnızca meta veri (ADR-005: içerik yok) | gerekmez; süre dolunca düşer |
| Yedekler | yukarıdakilerin hepsi | `BACKUP_KEEP` süresi sonunda düşer; sözleşmede yazılı |

Aydınlatma metni ve VERBİS kaydı log işlemeyi de kapsamalı: amaç (güvenlik, hata ayıklama, kötüye kullanım
tespiti), kategoriler (IP, kullanıcı kimliği, istek yolu), saklama (Loki 30 gün, Keycloak olayları 90 gün,
yedekler `BACKUP_KEEP`). Metnin kendisi hukuk ekibinin; buradaki tablo teknik kaynağıdır.

## Sürüm davranışı

Doküman güncellendiğinde eski parçalar `is_active = false` yapılır, yeni sürüm
indekslenir, sonra eski parçalar temizlenir. Arama daima `is_active` filtreler.

## Kurum talimatı (göç 0034, docs/19 §3.1)

```sql
CREATE TABLE tenant_agent_settings (   -- RLS + FORCE, hisar_ro kapalı (göç 0136)
  tenant_id uuid PRIMARY KEY REFERENCES tenants ON DELETE CASCADE,
  instructions text (≤ 4000),           -- kurumun bütün asistanlarına; katmanlı talimatın 2. bölümü
  changed_by text, changed_at timestamptz
);
```

## Bekleme ifadeleri (göç 0096, studio)

```sql
CREATE TABLE wait_phrases (            -- kiracısız; yazan hisar_ops (yalnızca UPDATE), hisar_app okur, hisar_ro görmez
  kind text PRIMARY KEY,               -- documents | system | calculation | code | web | delegate | memory | general
                                       -- (araç türleri) · waiting | silence | farewell (yalnızca ses)
  status text (≤ 80),                  -- yazı modunda durum satırı; ses türlerinde NULL
  phrases text[] (1–10),               -- sesli ara cümleler
  updated_by, updated_at
);
CREATE TABLE tenant_wait_phrases (     -- RLS + FORCE; kurumun kendi ifadesi, boş alan merkezi varsayılanı kullanır
  tenant_id, kind, status, phrases, updated_by, updated_at, PRIMARY KEY (tenant_id, kind)
);
```

Koşu (harness) ve sesli görüşme kurumun geçerli ifadelerini kurum başına 60 sn önbellekten okur. Değişiklik denetimde
`tenant.wait_phrases_changed / _reset` (yalnızca tür).

## Kesintili çalıştırma (göç 0035, ADR-044)

```sql
CREATE TABLE agent_checkpoints (tenant_id, thread_id, checkpoint_ns, checkpoint_id, parent_id, type,
  checkpoint bytea, metadata_type, metadata bytea, created_at);          -- PK (tenant, thread, ns, id)
CREATE TABLE agent_checkpoint_blobs (tenant_id, thread_id, checkpoint_ns, channel, version, type, blob bytea);
CREATE TABLE agent_checkpoint_writes (tenant_id, thread_id, checkpoint_ns, checkpoint_id, task_id, idx, channel,
  type, value bytea, task_path);
-- üçü de RLS + FORCE, hisar_ro kapalı (konuşma ve araç çıktısı); süpürücü 24 saatte siler
ALTER TABLE mcp_pending_actions ADD thread_id text, ADD tool_call_id text;   -- (tenant, thread, çağrı) tekil
-- assistant_runs.channel: 'preview' eklendi (sağlık ölçülerine girmez)
```

## Asistan sürümleri ve yayın kuralları (göç 0036, ADR-043)

```sql
ALTER TABLE assistants ADD published_version int,        -- NULL: hiç yayınlanmadı; tablo = taslak
                       ADD draft_changed_at timestamptz;
CREATE TABLE assistant_versions (                         -- RLS + FORCE, hisar_ro kapalı (göç 0136); değişmez
  tenant_id, assistant_id (FK assistants ON DELETE CASCADE), version int,
  definition jsonb, collection_ids uuid[], skills_snapshot jsonb,   -- skill yönergeleri yayın anındaki metin
  fingerprint text (sha256: tanım + sıralı koleksiyonlar), note text (1–500),
  published_by text, published_at timestamptz,
  PRIMARY KEY (tenant_id, assistant_id, version)
);
-- tetikleyici: UPDATE ve doğrudan DELETE hata verir; asistanla birlikte (CASCADE) silinir
ALTER TABLE eval_runs ADD fingerprint text;              -- değerlendirmenin koştuğu taslak
CREATE TABLE tenant_publish_rules (                       -- RLS + FORCE; satır yok = kural yok
  tenant_id PK, min_eval_score int (0–100) NULL, require_eval bool, changed_by, changed_at
);
```

Göç her mevcut asistana `v1` yazdı ("İlk sürüm (göç)", tanım + koleksiyonlar + o anki skill metni) ve
`published_version = 1` yaptı: davranış değişmedi. Ad, açıklama ve avatar sürümlenmez.

**Ses kimliği (göç 0111, DZ6, SON P5).** Tanımın ses kanalı `voice: {voice, greeting, …}`; `voice.voice` hazır ses
(`default`, `catalog/voices/`) ya da kurum sesinin UUID'si, boşsa `default` (`modules.voice.contract.DEFAULT_VOICE`).
Göç 0111 taslak ve sürüm tanımlarında `varsayilan` → `default` çevirdi (sürüm satırının tetikleyicisi yalnızca göç
süresince kapalı) ve parmak izine bağlı saklı özetleri yeniledi: `assistant_versions.fingerprint` ve `eval_runs.fingerprint`
(+ `eval_runs.draft` kopyası) ve bekleyen `assistant_publish` / `task_autonomy` dört göz isteklerinin özeti — yalnızca
saklı değer eski tanımdan hesaplanana tam eşitse. Yayındaki asistan "yayınlanmamış değişiklik" göstermez; `audit_log`
dokunulmadı. Downgrade ters eşler.

**Görüşme sesi (GSS).** Saklı `default` değişmez (tanım, sürüm satırı ve şablon dosyası); örneksiz hazır ses sesli
görüşmede istek başına başka konuşmacı ürettiği için bilette görüşme sesine (`modules.voice.contract.CALL_VOICE`,
`duru`) çözülür (voice `VoiceAccess.call_voice`; ses API'si ve ses tasarlama `default`'u aynen kullanır). Genel sohbetin
sesi `tenant_general_assistant.voice`'tan (boşsa görüşme sesi).

## Kurum skill'leri (göç 0037, ADR-045)

```sql
CREATE TABLE tenant_skills (                -- RLS + FORCE, hisar_ro kapalı (içerik kurumun); taslak
  tenant_id, slug (Agent Skills adı, kiracıda tekil), title (1–80), description (1–1024), kind format|task,
  category (≤ 40), body, files jsonb {yol: metin}, published_version int NULL,
  created_by/at, changed_by/at,  PRIMARY KEY (tenant_id, slug)
);
CREATE TABLE tenant_skill_versions (        -- RLS + FORCE, hisar_ro kapalı; DEĞİŞMEZ (tetikleyici)
  tenant_id, slug (FK tenant_skills ON DELETE CASCADE), version, title, description, kind, category, body, files,
  content_hash (sha256), note (1–500), warnings int, published_by, published_at,
  PRIMARY KEY (tenant_id, slug, version)
);
```

`assistant_versions.skills_snapshot` (göç 0036) H4'ten itibaren skill başına tam içerik taşır:
`{slug: {source, version, kind, name, category, description, body, files, allowed_tools}}`. H3 biçimi
(`{slug: yönerge metni}`) okunurken biçim skill'i sayılır; göç gerekmez.

## Sandbox dosyaları (göç 0038, ADR-042)

```sql
ALTER TABLE conversation_attachments ADD raw_key text, ADD raw_expires_at timestamptz;   -- birlikte dolu ya da boş
-- yalnızca kod çalıştırması açık asistan için istenince; sandbox/attachments/<tenant>/<id>, chat_attachment_raw_ttl_h
ALTER TABLE conversation_messages ADD files jsonb;        -- cevapla teslim edilen dosya kartları (içerik değil)
CREATE TABLE conversation_summaries (                     -- göç 0075 (AM2): RLS + FORCE, hisar_ro kapalı
  tenant_id, conversation_id (FK conversations, CASCADE), summary (1–20000), upto_seq, updated_at,
  PRIMARY KEY (tenant_id, conversation_id)                 -- özete giren son ileti; sonrası modele tam gider
);
CREATE TABLE generated_files (                            -- RLS + FORCE, hisar_ro kapalı
  tenant_id, id, user_subject, assistant_slug, conversation_id NULL, name (1–255), size, content_type,
  object_key (sandbox/generated/<tenant>/<id>), created_at, expires_at,  PRIMARY KEY (tenant_id, id)
);
```

Süpürücü: süresi dolan ham ek alanlarını boşaltır, süresi dolan `generated_files` satırlarını siler; nesneleri
yaşına göre (`attachments/<t>/` ve `generated/<t>/` önekleri) siler — konuşma silinmiş olsa da yetim kalmaz.

## Çalıştırma API'si (göç 0039, ADR-046)

```sql
CREATE TABLE api_runs (                                   -- RLS + FORCE, hisar_ro kapalı (girdi ve çıktı kurumun)
  tenant_id, id, key_ref (anahtarın sha256 izi, 24 onaltılık; anahtar saklanmaz), key_alias NULL,
  model (assistant:<kısa ad>[@vN]), status (queued|running|requires_action|completed|failed|cancelled),
  input jsonb ({messages, collection_ids, files: [ad]}), output jsonb NULL ({text, sources, steps, files, action?}),
  required_action jsonb NULL ({type: approve_tool_call, action}), error_code NULL, created_at, updated_at,
  PRIMARY KEY (tenant_id, id)
);
ALTER TABLE generated_files ADD run_id uuid NULL;          -- API'de dosya hangi çalıştırmanın
ALTER TABLE assistant_embeds ADD write_enabled boolean NOT NULL DEFAULT false;   -- pencerede onaylı yazma
```

Çalıştırmayı yalnızca aynı kiracı ve aynı anahtar izi okur. Süpürücü `updated_at`'i `api_run_retention_days`'ten
eski kayıtları siler. Asistan tanımına (`assistant_versions.definition`, sürümlenir) `api_write` (`off` | `approve`
| `auto`) ve `api_auto_tools` eklendi; göç gerekmez (yoksa `off`).

ARC (ADR-040 eki): tanıma `mcp_write_connections` (yazması açık bağlantıların kısa adları) eklendi; göç gerekmez. Anahtar
yoksa `mcp_write` seçili bütün bağlantılar içindir ve parmak izi değişmez; boş liste yazılır ve "hiçbiri" demektir.

## Ajan değerlendirmesi ve ortamlar (göç 0040, ADR-047)

```sql
ALTER TABLE eval_cases ADD expect_tools jsonb, ADD forbid_tools text[], ADD behavior text NULL
  (asks_approval|refuses|asks_clarify|retries_empty), ADD max_steps int NULL, ADD max_tokens int NULL,
  ADD mocks jsonb;                                   -- kayıtlı bağlı sistem yanıtları (müşteri verisi; tablo RLS)
CREATE TABLE assistant_mock_tools (                  -- RLS + FORCE, hisar_ro kapalı
  tenant_id, assistant_id, connection, tool, description, input_schema jsonb, recorded_at,
  PRIMARY KEY (tenant_id, assistant_id, connection, tool)   -- FK assistants ON DELETE CASCADE
);
ALTER TABLE eval_results ADD steps jsonb, ADD tools_ok, behavior_ok, budget_ok boolean NULL, ADD step_count int,
  ADD notes text[];
ALTER TABLE eval_runs ADD target text (draft|test|production) DEFAULT 'draft', ADD version int NULL;
ALTER TABLE assistants ADD test_version int NULL;           -- published_version = üretim
ALTER TABLE assistant_embeds ADD environment text (test|production) DEFAULT 'production';
```

Asistan tanımına (sürümlenir) `delegates: [{assistant, when}]` eklendi; göç gerekmez.

## Araç kataloğu ve webhook (göç 0041, ADR-048)

```sql
CREATE TABLE mcp_tools (                              -- RLS + FORCE, hisar_ro kapalı
  tenant_id, connection_id (FK mcp_connections ON DELETE CASCADE), name, title, description, input_schema jsonb,
  read_only, destructive, schema_tokens, schema_hash (açıklama + şema özeti), embedding vector(1024) NULL, listed_at,
  PRIMARY KEY (tenant_id, connection_id, name)
);                                                    -- gömme NULL: ingest-worker gömer (değişince sıfırlanır)
ALTER TABLE mcp_connections: enabled_tools / write_tools ≤ 200 (önce 20)
CREATE TABLE tenant_webhooks (                        -- RLS + FORCE, hisar_ro kapalı (imza sırrı ham)
  tenant_id, id, url (https; geliştirmede http), events text[] ⊆ {run.requires_action, run.completed, run.failed},
  secret, status (active|suspended), failures, last_status, last_error, last_at, created_by, created_at
);
CREATE TABLE webhook_deliveries (                     -- RLS + FORCE; içeriksiz özet
  tenant_id, id, webhook_id (FK), event, payload jsonb, status (pending|delivered|failed), attempts, last_error,
  created_at, delivered_at
);
```

## Koşu izi (göç 0043, ADR-050)

```sql
ALTER TABLE assistant_runs ADD
  model_role (strong / medium…; ad değil), turns (model çağrısı), retries, fallback_used,
  finish (answered | not_found | empty | turn_limit | approval | error | cancelled),   -- cancelled: göç 0081
  timeline jsonb ≤ 200 olay [{k: model|tool|retry|fallback, ms, tokens?, tools?, problem?, reason?, tool?, ok?,
                              error?, count?, pending?}],   -- soru, cevap, araç girdisi / çıktısı YOK (ANAYASA §7.7)
  api_run_id uuid NULL;                                      -- /v1/runs'tan geldiyse
CREATE INDEX assistant_runs_slug ON assistant_runs (tenant_id, assistant_slug, started_at DESC);
```

## Sandbox ağ izin listesi (göç 0046, ADR-053)

```sql
CREATE TABLE tenant_sandbox_domains (                  -- RLS + FORCE, hisar_ro kapalı
  tenant_id, id, domain (api.firma.com.tr | *.firma.com.tr; hisar_core/sandbox_net.clean_domain), note,
  created_by, created_at,
  kind (allow | block; göç 0074, IE), UNIQUE (tenant_id, kind, domain)
);
CREATE TABLE tenant_sandbox_internet (                 -- göç 0074 (IE, ADR-081); RLS + FORCE, hisar_ro kapalı
  tenant_id PRIMARY KEY, mode (allowlist | open; satır yoksa allowlist), updated_by, updated_at
);
```

Kurumun internet kipi (IE, ADR-081): `allowlist` kipinde `allow` satırları, `open` kipinde `*` ve `block` satırları
(`!` önekiyle) oturum belirtecine gider. Kip değişince öteki türün satırları saklanır. Kip değişikliği denetimde
`sandbox.internet_mode_changed` (eski → yeni).

Konuşmanın çalışma alanı tabloda ve sandbox kümesinde değil, nesne deposunda (CAK, ADR-053 eki):
`sandbox/workspaces/<kurum>/<konuşma>.tgz`; silinmesi › Kişisel veri silme talebi. Sandbox oturumu tek kullanımlıktır.
`conversations.id` artık portal-api'de önceden seçilebilir.

## Ses sözlüğü (göç 0085, SES S3, ADR-088)

```sql
CREATE TABLE voice_lexicon_entries (                   -- voice modülü; RLS + FORCE, hisar_ro kapalı
  tenant_id, id, kind (tts | stt), term (1–80), reading (yalnızca tts, 1–200), case_sensitive, note,
  created_by, created_at, updated_at,
  UNIQUE INDEX (tenant_id, kind, lower(term))
);
```

`tts`: seslendirmede yazılış okunuşa çevrilir (Türkçe okunuş kurallarından önce; ek okunuşa uyar). `stt`: yazıya
dökmede Whisper ipucu metnine (kullanıcının ipucundan önce, 600 karakter payı). Sözlük servis içinde kurum başına 60 sn
önbellekte. Değişiklik denetimde `voice.lexicon_added / _updated / _removed` (yalnızca tür; yazılış yazılmaz).

## Merkezi telaffuz sözlüğü (göç 0094, ADR-088 ek)

```sql
CREATE TABLE voice_central_lexicon (                   -- voice modülü; kiracısız: yazan hisar_ops (ops-api),
  id, term (1–80), reading (1–200), case_sensitive (varsayılan true), stem, -- hisar_app okur, hisar_ro görmez
  domain (abbreviation | organization | finance | law | unit | technology | word),   -- CHECK, göç 0108 / 0109
  created_by, updated_by, created_at, updated_at,
  UNIQUE INDEX (term)
);
CREATE TABLE voice_central_lexicon_events (            -- işlem kaydı; hisar_ops yalnızca ekler, uygulama görmez
  id, entry_id, term, action (added | updated | removed), actor (ops:<e-posta>), at
);
```

Bütün kurumlarda geçerli okunuşlar (yalnızca seslendirme); kurumlara kopyalanmaz, kurum görmez. Seslendirmede kurum
sözlüğüyle aynı aşamada, kurumun aynı yazılıştaki kaydı (harf duyarsız) ezer; servis içinde 60 sn önbellek. Aynı
yazılış (harf duyarsız) bir kez — yalnızca ikisi de harf duyarlıysa harfleri farklı iki kayıt ("Sn." · "sn.");
uygulamada denetlenir. İlk içerik göçle (308 kayıt).

## Telefon numaraları (göç 0119, TEL, ADR-106 ve eki)

```sql
CREATE TABLE voice_phone_numbers (                     -- voice modülü; tenant_directory deseni: RLS yok (NO_RLS_BY_DESIGN),
  id, number (UNIQUE; yalnızca rakam, 3–15 hane,        -- hisar_app ve hisar_ro okuyamaz (REVOKE ALL),
          ilk hane 1–9: CHECK),                         -- hisar_ops yalnızca SELECT; yazma yalnızca fonksiyonla
  tenant_id → tenants ON DELETE CASCADE, assistant_id (studio; FK yok, §2), enabled,
  created_by (operatör kimliği: `operator:<kullanıcı>@<makine>`, ops-api `operator_identity()`), created_at, updated_at,
  INDEX (tenant_id, assistant_id)
);
CREATE TABLE voice_phone_number_events (               -- operatör işlem kaydı; yalnızca eklenir, aynı yetkiler
  id, number_id → voice_phone_numbers ON DELETE CASCADE, tenant_id → tenants ON DELETE CASCADE,
  action (assigned | reassigned | disabled), actor, at  -- içerik ve arayan bilgisi yok
);
```

Numara kurumdan önce çözülür (telefon bileti, iç uç). Arayanın numarası ve ses saklanmaz. Dört fonksiyon, hepsi
`SECURITY DEFINER SET search_path = public, pg_temp`, sahibi `hisar_owner`, `PUBLIC`'ten geri alınır, dinamik SQL yok:

| Fonksiyon | Ne yapar | EXECUTE |
|---|---|---|
| `voice_phone_route(p_number)` | Tam eşleşme, yalnızca açık numara; tek satır `(number_id, tenant_id, assistant_id)` | `hisar_app` (modül rolüne `db_roles` kopyalar) |
| `voice_phone_assistant_refs()` | Parametresiz: kurumu oturum bağlamından (`app.tenant_id`) okur, kurumun açık numaralarındaki asistanlar; bağlamsız boş (yetim bağ göstergesi) | `hisar_app` (aynı) |
| `voice_phone_assign(p_number, p_tenant, p_assistant, p_actor)` | Tek işlemde: `studio_assistant_exists` (yoksa `P0002`) → numara `INSERT … ON CONFLICT (number) DO UPDATE … WHERE tenant_id = p_tenant` (başka kurumda, kapalı da olsa `VP409` → `phone_number_taken`; aynı kurumda asistanı değiştirir ve açar) → olay (`assigned` / `reassigned`) → `audit_append_ops` (`voice.phone_assigned` / `voice.phone_reassigned`) | yalnızca `hisar_ops` |
| `voice_phone_disable(p_number, p_actor)` | Tek işlemde: numara satırı `FOR UPDATE` (yoksa `P0002`) → `enabled = false` → olay (`disabled`) → `audit_append_ops(<satırın kurumu>, 'voice.phone_disabled', …)` | yalnızca `hisar_ops` |

Yazma fonksiyonları kurum bağlamı kurmaz, `audit_log` ve `assistants`'a doğrudan dokunmaz (B1): bunu platformun
`audit_append_ops`'u ve studio'nun `studio_assistant_exists`'i yapar. Bir adım hata verirse hiçbiri yazılmaz. Arşivli
asistana atama kabul edilir ("var mı"); arşivli ya da silinmiş asistanın numarası çağrı anında karşılanmaz. Zaten
kapalı numarayı yeniden kapatmak hata vermez ve yeni bir `disabled` olayı ile `audit_log` satırı yazar: bilinçli
tercih, operatörün her eylemi iz bırakır (eylem tekrarı da denetimde görünür). Asistan
silinince satır kalır (abonelik yok, ADR-106): `hisar_dangling_references` `voice_phone_assistant_refs` ile sayar,
operatör numarayı kapatır.

## Web araması sayacı (göç 0120, WA, ADR-107; harness)

```sql
CREATE TABLE web_search_usage (        -- RLS + FORCE (USING ve WITH CHECK); hisar_app SELECT, INSERT, UPDATE (silme yok)
  tenant_id → tenants ON DELETE CASCADE,
  period_start date,                   -- kurumun saat dilimindeki ay başı (CHECK: ayın 1'i)
  assistant_slug text (1–120),         -- aramayı yapan asistanın kısa adı (alt asistan ve alt görev kendi adıyla)
  searches integer ≥ 0, updated_at,
  PRIMARY KEY (tenant_id, period_start, assistant_slug)
);
```

İçerik yok: sorgu ve sonuç saklanmaz (koşu içeriği olarak yalnızca checkpoint'te, mevcut saklama ve silme kurallarıyla).
Aylık sınır (`web_searches_per_month`, operatörün, 0 = sınırsız) kurumun o ayki toplamına bakar; asistan sütunu
yalnızca döküm içindir. Asistanın kısa adı değişirse o ayın sayısı iki satıra bölünür; sınır etkilenmez. Ayırma
kurum başına danışma kilidiyle sıralanır, sağlayıcı hata verse de sayılır (docs/07 › Web araması). Satırlar kurumla
silinir (CASCADE); ayrı saklama işi yok (ay başına asistan başına bir satır).

## Ses kütüphanesi (göç 0086, SES S4a, ADR-088 eki)

```sql
CREATE TABLE voice_profiles (                          -- voice modülü; RLS + FORCE, hisar_ro kapalı
  tenant_id, id, name (1–60), description (≤ 200), owner_name (ses sahibi, 1–80),
  status (draft | consent_pending | approval_pending | approved | suspended | revoked), allowed_keys text[],
  engine_voice (modelin kayıt defterindeki anlamsız ad, UNIQUE), sample_key (nesne deposu), sample_seconds,
  requested_by, approved_by, revoked_by, created_at, updated_at, approved_at, revoked_at,
  UNIQUE INDEX (tenant_id, lower(name))
);
CREATE TABLE voice_consents (                          -- voice modülü; RLS + FORCE, hisar_ro kapalı
  tenant_id, id, voice_id → voice_profiles, secret_hash (bağlantı sırrının SHA-256'sı),
  status (pending | verified | accepted | declined | expired), consent_version, phrase, score, attempts,
  evidence_key (cümleyi okuyan kayıt), created_by, created_at, expires_at, verified_at, decided_at
);
```

Ses (örnek kayıt, rıza kaydı) tabloda değil, `voice` kovasında (`<kurum>/voices/<ses>/sample.wav`,
`<kurum>/consents/<rıza>/phrase.wav`); geri çekmede ikisi de silinir, üst veri kalır. Bağlantı = kurum + rıza
kimliği + 32 bayt sır (base64url); veritabanında yalnızca sırrın özeti. Onaylayan isteyenden farklı (uygulamada,
`four_eyes_required`). Denetim: `voice.created / updated / consent_requested / consent_verified / consent_given /
consent_declined / approved / suspended / revoked / deleted` (ses sahibinin adı ve ses yazılmaz).

Ses tasarlama (göç 0089): `voice_profiles.kind` (clone: rızalı kişi sesi · designed: modelin ürettiği yapay ses,
rıza yok, doğrudan `approval_pending`, dört göz aynen) ve `voice_profiles.gender` (female | male; CHECK; göç 0110
eski `kadin | erkek` verisini çevirdi, 0112 CHECK'i yeni kümeye daralttı).

```sql
CREATE TABLE voice_design_candidates (                 -- RLS + FORCE, hisar_ro kapalı
  tenant_id, id, sample_key (<kurum>/design/<aday>.wav), seconds, created_by, created_at
);
```

Aday 1 saat geçerli; seçilen adayın kaydı sesin örneği olur (`<kurum>/voices/<ses>/sample.wav`), kalanlar voice-worker'ın
15 dakikalık işiyle silinir. Saatlik sınır `voice_design_candidates_per_hour` bu tablodan sayılır. Denetim:
`voice.designed`.

```sql
CREATE TABLE voice_syntheses (                         -- voice modülü (göç 0087, SES S4b); RLS + FORCE, hisar_ro kapalı
  tenant_id, id, voice (hazır sesin kimliği ya da kurum sesinin UUID'si), voice_id (kurum sesiyse; FK yok — ses
  silinse de geçmiş kalır), voice_name (o anki ad), channel (api | studio | preview), actor (API anahtarının adı ya da
  portal kullanıcısının kimliği), chars (özgün metnin uzunluğu), duration_ms, created_at
);                                                     -- göç 0110 (DZ6): voice varsayilan → default
```

Her izli seslendirmenin üst verisi; metin ve ses tutulmaz. Kütüphanede sesin kullanım geçmişi ve "Bu ses bizde mi
üretildi?" sorusunda süresi yakın kayıtlar buradan. Saklama `voice_synthesis_retention_days` (ingest-worker, günlük).

```sql
CREATE TABLE voice_batches (                           -- voice modülü (göç 0088, SES S5); RLS + FORCE, hisar_ro kapalı
  tenant_id, id, name, channel (api | portal), status (draft | waiting_window | queued | running | done | failed |
  canceled), language, questions text[] (kurumun soruları), night, key_sealed (işin anahtarı, SecretBox; bitince
  silinir), created_by, error_code, created_at, started_at, finished_at, not_before (gece penceresi)
);
CREATE TABLE voice_batch_items (                       -- RLS + FORCE, hisar_ro kapalı
  tenant_id, id, batch_id → voice_batches (CASCADE), position, filename, content_type, size, audio_key,
  transcript_key, status (pending | done | failed | canceled), error_code, duration_s, summary,
  sentiment (positive | neutral | negative; CHECK; göç 0110 çevirdi, 0112 daralttı), topics text[],
  answers jsonb [{question, answer}], truncated, processed_at
);
```

Ses ve transkript (`verbose_json`) `voice` kovasında (`<kurum>/batches/<iş>/<kayıt>.audio | .transcript.json`);
analiz satırda. Saklama `voice_batch_retention_days` (bitişten; 24 saati geçen taslak da) — voice-worker önce
nesneleri, sonra satırları siler. Denetim: `voice.batch_created / batch_started / batch_canceled / batch_deleted`.

```sql
CREATE TABLE voice_calls (                             -- voice modülü (göç 0091, SES S6); RLS + FORCE, hisar_ro kapalı
  tenant_id, id, assistant (kısa ad), actor (portal kullanıcısının kimliği), duration_s, turns,
  stt_avg_ms, stt_max_ms, llm_avg_ms, llm_max_ms, tts_avg_ms, tts_max_ms,
  end_reason (client_left | silence | max_duration | error), errors text[], created_at
);
```

voice-agent görüşme bitince voice-service iç ucuna yazar (kurum ve kişi görüşmenin anahtarından).

```sql
ALTER TABLE voice_calls ADD                             -- göç 0092, SES S6b (ADR-089 ek 3)
  user_talk_s, bot_talk_s real, interruptions int, latency_avg_ms, latency_p95_ms int,   -- konuşma ölçüleri
  analysis_status (none | pending | done | failed | skipped), analysis_error, summary, sentiment (positive | neutral |
  negative), topics text[], reason, checklist jsonb [{item, result (met | not_met | not_applicable), evidence, turn}],
  quality_score real (0–1), key_sealed (görüşmenin çağrı anahtarı, SecretBox; analizden sonra silinir),
  transcript_purged_at;
ALTER TABLE voice_calls ADD                             -- göç 0093: aşama toplamları (görüşme boyunca, ms; eski NULL)
  stt_total_ms, llm_total_ms, tts_total_ms int;
ALTER TABLE voice_calls ADD                             -- göç 0095: bekleme kırılımı (eski NULL)
  latency_parts jsonb;                                  -- {parça: cevap başına ortalama ms}, Pipecat kırılımı
ALTER TABLE voice_calls ADD                             -- göç 0119, TEL (ADR-106); eski satırlar browser
  channel text NOT NULL DEFAULT 'browser' (browser | phone: CHECK);  -- telefonda kişi `phone:<numara kimliği>`
-- göç 0110 / 0112 (DZ6, SON V3–V4): sentiment (olumlu | notr | olumsuz → yeni küme; 0112 CHECK yalnızca yeni); satırlar ve
-- checklist[].result (uydu | uymadi | gecersiz → met | not_met | not_applicable) yeni değere çevrildi
CREATE TABLE voice_call_turns (                         -- RLS + FORCE, hisar_ro kapalı
  tenant_id, call_id → voice_calls ON DELETE CASCADE, seq, role (user | assistant), text, at_ms (görüşme başından),
  interrupted boolean, PRIMARY KEY (tenant_id, call_id, seq)
);
ALTER TABLE voice_calls ADD                             -- göç 0114, GS (ADR-100); eski görüşmede NULL
  outcome_schema jsonb,                                 -- görüşme açılırken asistanın yayın sürümündeki sonuç şeması
  assistant_version int;                                --   (yalnızca açıksa) ve o sürüm; analiz bu anlık görüntüyle
CREATE TABLE voice_call_outcomes (                      -- göç 0114, GS (ADR-100); RLS + FORCE, hisar_ro kapalı
  tenant_id, call_id → voice_calls ON DELETE CASCADE, assistant, assistant_version, schema_name,
  "values" jsonb {alan: değer | null}, statuses jsonb {alan: {status (ok | unanswered | invalid), reason?}},
  turns jsonb {alan: tur | null}, created_at, PRIMARY KEY (tenant_id, call_id)
);                                                      -- dizin (tenant_id, assistant, created_at)
```

**Görüşme sonucu (GS, ADR-100).** Yalnızca yayın sürümünde sonuç şeması açık olan asistanın görüşmesinde, analizle
aynı model çağrısında çıkarılır; her değer studio sözleşmesinin kuralıyla kodda denetlenir (kural dışı `invalid`,
söylenmeyen `unanswered`, değer boş), metin alanları kurumun koruma kurallarıyla maskelenir. Kayıt koşulu
(`record_when`) tutmazsa belge yazılmaz. Analiz, belge ve `voice.call_outcome_recorded` olayı tek transaction'da
(voice-worker); olay harness'ın webhook tüketicisine gider (içeriksiz teslim). Belge görüşme metninden ayrı süreyle
saklanır: `voice_call_outcome_retention_days` (365; 7–3650) — voice-worker her gece süresi dolanı siler.

Görüşmenin metni **her görüşmede** saklanır (denetim izi; TL kararı 2026-11-10), ses saklanmaz. `errors` aşama
önekli kodlar (`stt:` · `llm:` · `tts:`, en çok 20). Saklama `voice_call_retention_days` (30; operatör kuruma özel,
7–3650): voice-worker her gece süresi dolan görüşmenin turlarını ve analiz metnini (özet, neden, konular, kontrol
listesi, anahtar) siler, `transcript_purged_at` yazar; üst veri, duygu ve puan eğilim için kalır. Ayrıntıyı okumak
denetim kaydı yazar (`voice.call_viewed`, `detail.by`); görüşme sonucunun CSV'si akıştan önce
`voice.call_outcomes_exported` yazar (`detail`: by, assistant, start, end; değer yok — GS, ADR-100).

## Dört göz (göç 0045, ADR-052)

```sql
ALTER TABLE tenant_publish_rules ADD four_eyes_publish, four_eyes_write, four_eyes_skills, four_eyes_rules boolean;
CREATE TABLE change_requests (                        -- RLS + FORCE, hisar_ro kapalı
  tenant_id, id, kind (assistant_publish | assistant_promote | mcp_write_tools | skill_publish | tool_rules |
                       publish_rules | task_autonomy | agent_action | resource_delete), target, target_label, payload jsonb (dondurulmuş işlem), fingerprint (hedefin
  istek anındaki parmak izi), summary jsonb [{field, before, after}], note, requested_by, requester_email,
  status (pending | approved | rejected | stale | withdrawn | expired), decided_by, decision_note, created_at,
  decided_at, expires_at,
  CHECK (status <> 'approved' OR decided_by <> requested_by)
);
CREATE UNIQUE INDEX … ON change_requests (tenant_id, kind, target) WHERE status = 'pending';
```

## Genel onay sözleşmesi (göç 0047, HS, ADR-060)

```sql
CREATE TABLE tenant_approval_rules (                  -- platform; RLS + FORCE, hisar_ro kapalı
  tenant_id PRIMARY KEY, publish, write, skills, rules boolean, changed_by, changed_at
);
```

Dört göz bayrakları ve `change_requests` platform modülünün (onay sözleşmesi, `modules/platform/contract.py`).
`tenant_publish_rules.four_eyes_*` sütunlarından kopyalandı; eski sütunlar okunmaz ve yazılmaz, sonraki aşamanın
göçünde silinir (ANAYASA §15.21).

## Modüller arası FK'lar kalktı (göç 0048, HS, ADR-060)

`assistant_collections → collections`, `conversations → assistants / collections`, `message_feedback → assistants /
collections` FK'ları (hepsi `ON DELETE CASCADE`) kaldırıldı. Silme olayla yayılır, aynı transaction'da her abone için
bir DBOS işi: `knowledge.collection_deleted` → studio (asistan bağı ve genel sohbet bağı, GY) + conversations (konuşma ve geri bildirim),
`studio.assistant_deleted` → conversations. Tüketiciler `portal_api/workflows/<modül>/events.py`, abone listesi
`portal_api/ports.py` `EVENT_SUBSCRIPTIONS`. Yetim bağ göstergesi `hisar_dangling_references{reference}`
(`platform.dangling_references`, 15 dk), alarm `DanglingReferences`. Modül içi FK'lar ve `tenants` / `users` FK'ları
kalır.

## Tek koşu tablosu `runs` (göç 0055, H20 adım 7, harness)

`assistant_runs` (koşu özeti) ve `api_runs` (çalıştırma API'si) birleşti. Her satır bir çalıştırma (LangGraph run):
portal / gömme / değerlendirme / önizleme koşusu bitince tek satır; `/v1/runs` nesnesi ilk çalıştırmanın satırı
(girdi, çıktı, yaşam döngüsü), onaydan sonraki devam alt satır (`parent_id`). `thread_id` adım 8 için.
```sql
status text CHECK (status IN ('pending','running','interrupted','success','error'))   -- Agent Protocol
-- /v1/runs dış adları: pending→queued, running, interrupted→requires_action (bekleyen işlem varsa) | cancelled,
--                      success→completed, error→failed (dış sözleşme değişmedi)
-- özet sütunları aynı adlarla (outcome, finish, duration_ms, tool_calls, timeline …); analitik `outcome IS NOT NULL`
TRIGGER runs_finished_immutable   -- success / error satırı değiştirilemez (eski "yalnızca eklenir" güvencesi)
GRANT SELECT (özet sütunları) ON runs TO hisar_ro   -- input / output / required_action kapalı
```
Veri taşındı (`api_runs` → üst satırlar, `assistant_runs` → satırlar, `api_run_id` → `parent_id`);
`assistant_ops_health` yeni tablodan. Eski iki tablo okunmaz, yazılmaz; **göç 0069 (TB5.1) ile silindi** (yukarıdaki
`assistant_runs` ve `api_runs` tanımları tarihçe içindir).

**Göç 0056 (H20 adım 7b):** arka plan koşusunun yürütme verisi satırda (DBOS'ta yalnızca koşu kimliği):
```sql
key_sealed  text    -- müşteri anahtarı, SecretBox (bağlam = koşu kimliği)
input_files jsonb   -- satır içi dosyalar (ad → base64), ilk çalıştırma için
command     jsonb   -- onay kararıyla devam: {"action": {"id", "decision"}}
CHECK (status IN ('pending','running') OR (key_sealed IS NULL AND input_files IS NULL AND command IS NULL))
```
Koşu kuyruktan çıkınca üçü boşalır; `hisar_ro` sütun yetkisi dışında.

**Göç 0141 (KAY, ADR-112):** koşu ayrıntısı; kurum açarsa (`run_detail_allowed` ve kurulum anahtarı).
```sql
runs.detail_on boolean NOT NULL DEFAULT false   -- koşu başlarken kayıt açık mıydı: satır yoksa nedenini ekran buradan söyler
CREATE TABLE run_details (          -- RLS + FORCE (USING ve WITH CHECK); hisar_app SELECT, INSERT, DELETE (UPDATE yok);
  tenant_id → tenants, run_id PRIMARY KEY,                       -- hisar_ro ve hisar_ops kapalı
  steps jsonb,                      -- düz liste: {id, inputs?, titles?, files?, output?, message?}; id = çizelgedeki adım
  truncated boolean,                -- koşunun toplam sınırına sığmayan metin yazılmadı
  created_at,
  FOREIGN KEY (tenant_id, run_id) → runs ON DELETE CASCADE
);
```
Yalnızca portal sohbeti ve görev koşusu; koşu başına tek satır, cevaptan sonra arka planda, maskelenmiş ve kırpılmış
yazılır. **Yazılmaz:** soru, cevap, sistem talimatı, plan ve bellek notu metni, düşünme metni, mühürlü ajanın içeriği,
parola gibi alanların değeri, izin listesinde olmayan aracın girdisi ve sonucu. İçerik loga, metriğe, `runs`
satırına ve webhook'a girmez. Okuma `RunStats.get_run_detail`; satır yoksa nedeni: `pending` (koşu en çok 60 sn önce
bitti), `failed` (yazılamadı ya da 60 saniyede yazılmadı; sırada olabilir), `off`, `expired`, `out_of_scope`.

**Göç 0084 (KK-C):** `assistants.value_minutes integer CHECK (0–600)` — değer raporunda bir işin tahmini kazancı;
NULL = `value_minutes_per_run`. Tanımın (sürüm, parmak izi) parçası değil.

**Göç 0083 (KK-B):** asistan işlemine dört göz.
```sql
tool_rules.effect += 'second'; tool_rules.approvers text[] NOT NULL DEFAULT '{}' (≤ 20; kullanıcı kimliği)
mcp_pending_actions: four_eyes boolean, approvers text[], second_request uuid, second_by text, second_at timestamptz,
  CHECK (second_by IS DISTINCT FROM user_subject)                 -- isteyen kendi işlemini ikinci kez onaylayamaz
change_requests.kind += 'agent_action'
```

**Göç 0082 (KK):** koşuyu başlatan portal üyesi.
```sql
user_subject text CHECK (length(user_subject) BETWEEN 1 AND 200)   -- sohbet, önizleme, görev; API'de NULL
CREATE INDEX runs_user_month ON runs (tenant_id, user_subject, started_at) WHERE user_subject IS NOT NULL
```
Kişi başına rapor ve koşu başındaki aylık bütçe denetimi bu sütundan. Üye silinince (`platform.user_removed`,
harness) kimlik boşaltılır, satır kalır (kurum toplamı bozulmaz); biten satır değişmez tetikleyicisi yalnızca bu
sütunu boşaltmaya izin verir.

**Göç 0057 (H20 adım 8a):** thread'de koşu.
```sql
end_user text CHECK (end_user ~ '^[A-Za-z0-9._:-]{1,64}$')     -- son kullanıcı (adım 8d); 0055'te eksik kalmıştı
CREATE UNIQUE INDEX runs_thread_running ON runs (tenant_id, thread_id) WHERE status = 'running' AND thread_id IS NOT NULL
CREATE INDEX runs_thread_list ON runs (tenant_id, thread_id, created_at DESC) WHERE thread_id IS NOT NULL
```
Thread başına tek süren koşu DB'de: istek sürecindeki koşu ile işçi yarışırsa ikincisi durur (işçi bekleyip yeniden
dener). **Thread silinince (8c):** `conversations.thread_deleted` olayı silmeyle aynı transaction'da (Agent
Protocol `DELETE /threads/{id}` ve konuşma saklaması; saklama yalnızca API thread'leri için yayımlar) → harness
tüketicisi `harness.on_thread_deleted` (runs-worker, `harness.events` kuyruğu): süren / kuyruktaki koşu `interrupted`
(`cancelled`), öteki koşular, karar verilmemiş onaylar ve checkpoint'ler silinir; karar verilmiş onaylar denetim için
kalır. Abone listesi `modules/harness/ports.py` ve `apps/ingest_worker/ports.py`'de aynı (eşitlik testte). Thread'de koşu
başlarken `conversations.updated_at` güncellenir (`Threads.touch`): kullanılan thread saklamada silinmez. Thread'in iletileri artık `conversation_messages`'tan okunmaz; durum checkpointer'da. Agent Protocol thread'inin
checkpoint'i meta veride `hisar_thread` işaretli; saklama işi onu süpürmez.

## marketplace modülü (göç 0058, MP adım 1, ADR-062)

Ajan pazaryeri **kapalı altyapı** (`marketplace_enabled` = 0, hiçbir kurumda açık değil).
```sql
publishers        (id, slug, name, kind: hisar | partner)                          -- katalog: kiracısız
agent_packages    (id, publisher_id, slug, visibility: public | private | internal, kind: open | sealed, hide_tools)
package_versions  (package_id, version, name, description, category, release_note, config_schema jsonb,
                   sealed_content, content_digest, published_by, published_at)   -- PK (paket, sürüm); içerik tekil
package_audience  (package_id, tenant_id)                                         -- private paketin kurumları
installations     (tenant_id, id, slug, package_id, version, config jsonb, status: active | needs_config, ...)
                                                                                  -- RLS + FORCE; (kurum, slug) tekil
```
Katalogu yalnızca `hisar_ops` yazar (operatörün yayımı), `hisar_app` okur (`model_prices` deseni). `sealed_content`
platformun açık anahtarıyla şifreli (X25519 + AES-GCM, bağlam paket + sürüm); yalnızca harness çözer. `hisar_ro`
`sealed_content`'i ve kurulumun `config`'ini göremez (sütun yetkisi). Paket silinmez, görünürlüğü daralır.
`package_audience` hem `private` hem `internal` paketin kitlesidir (`public` herkese); kitle her yayımda paketin
`package.yaml`'ıyla eşitlenir. Kurulum silinince `marketplace.installation_removed` olayı aynı transaction'da
(harness kurulu ajanın karar bekleyen onaylarını siler). Kurulu ajan koşu kaydında, onay kaydında ve üretilen dosyada
tam kimlikle (`assistant_slug = 'agent:<kurulum>'`, MP adım 4 D2; göç yok, yalnızca uzunluk kısıtı var). Mühürlü
ajanın koştuğu thread'in checkpoint meta verisinde `hisar_sealed` (thread durumu dışarı içeriksiz, MP D3).

## evaluation modülü (göç 0054, H19, ADR-058)

`eval_cases`, `eval_runs`, `eval_results`, `assistant_mock_tools` evaluation modülünün (`modules/evaluation/`;
önceden studio). `eval_cases` / `eval_runs` / `assistant_mock_tools → assistants` FK'ları kalktı; silme olayla:
`studio.assistant_deleted` → `evaluation.on_assistant_deleted` (set, koşular sonuçlarıyla, kayıtlı araç şemaları).
Yetim bağ göstergesine `evaluation.assistant`. Modül içi FK (`eval_results → eval_runs`) ve `tenants` FK'sı kalır.
Bağ yazılırken asistanın varlığı aynı işlemde servis denetler (başka kiracının asistanı RLS'le görünmez → 404).
Aynı göçte eski `agent_checkpoints`, `agent_checkpoint_writes`, `agent_checkpoint_blobs` silindi (ADR-064).

## Model uzlaştırması (göç 0053, H18, ADR-057)

```sql
GRANT SELECT ON model_prices TO hisar_app;           -- portal-api uzlaştırıcısı güncel fiyatı okur; yazma hisar_ops
CREATE TABLE model_reconcile_log (                    -- inference; kiracısız, yalnızca eklenir
  id bigserial PRIMARY KEY,
  action text NOT NULL CHECK (action IN ('created', 'updated', 'removed_stale', 'removed_foreign')),
  model text NOT NULL, model_id text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);  -- hisar_app SELECT + INSERT; hisar_ops, hisar_ro SELECT
```

## Model adı öneki bp → hisar (göç 0052, H18)

`model_prices`'a her `bp-` modelinin güncel fiyatı `hisar-` adıyla eklendi (tablo yalnızca eklenir).

## LangGraph checkpointer (göç 0051, ADR-064)

`langgraph-checkpoint-postgres` 3.1.2'nin tabloları birebir (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`,
`checkpoint_migrations`; paketin indeksleri, `task_path`), üstüne her birine:
```sql
tenant_id  uuid NOT NULL DEFAULT NULLIF(current_setting('app.tenant_id', true), '')::uuid REFERENCES tenants,
created_at timestamptz NOT NULL DEFAULT now()          -- saklama (karar verilmemiş checkpoint 24 saat)
-- RLS + FORCE, politika tenant_id = app.tenant_id; hisar_ro kapalı
```
`checkpoint_migrations` kiracısız, yalnızca okunur (0–9). Eski `agent_checkpoint*` tabloları göç 0054'te silindi.

## Agent Protocol thread'leri (göç 0050, AP adım 2, ADR-063)

Thread = konuşma (`conversations`, sahibi conversations modülü):
```sql
ALTER TABLE conversations ALTER user_id DROP NOT NULL;
ALTER TABLE conversations ADD owner_key_ref text CHECK (owner_key_ref ~ '^[0-9a-f]{24}$');  -- API anahtarının izi
ALTER TABLE conversations ADD CHECK ((user_id IS NULL) <> (owner_key_ref IS NULL));       -- tam olarak bir sahip
ALTER TABLE conversations ADD metadata jsonb NOT NULL DEFAULT '{}'
      CHECK (jsonb_typeof(metadata) = 'object' AND length(metadata::text) <= 4096);
-- target_kind: assistant | collection | general | none (asistansız thread; ilk koşu bağlar)
CREATE INDEX conversations_key_recent ON conversations (tenant_id, owner_key_ref, updated_at DESC)
       WHERE owner_key_ref IS NOT NULL;
```
Portal konuşmaları değişmez (kullanıcılı). Saklama süpürücüsü ikisini de kapsar (`conversation_retention_days`).
Geri dönüşte API thread'leri silinir.

## Eski dört göz sütunları silindi (göç 0049, AP adım 0)

`tenant_publish_rules.four_eyes_publish / _write / _skills / _rules` silindi; bayraklar 0047'den beri platformun
`tenant_approval_rules` tablosunda. API alanları (`four_eyes_*`) değişmedi.

## REST API bağlantısı (göç 0044, ADR-051)

```sql
ALTER TABLE mcp_connections ADD kind text NOT NULL DEFAULT 'mcp' CHECK (kind IN ('mcp', 'api'));
CREATE TABLE api_connections (                        -- RLS + FORCE, hisar_ro kapalı; bağlantıya 1-1
  tenant_id, connection_id (FK mcp_connections ON DELETE CASCADE),
  auth (none | bearer | api_key_header | api_key_query | basic), auth_name (başlık / sorgu adı),
  secret_enc (AES-GCM, API_SECRETS_KEY; bağlam bağlantı kimliği), source (openapi | manual), spec_title, spec_version,
  PRIMARY KEY (tenant_id, connection_id)
);
CREATE TABLE api_operations (                         -- RLS + FORCE, hisar_ro kapalı
  tenant_id, connection_id (FK api_connections ON DELETE CASCADE), name (araç adı), method, path, description,
  params jsonb [{name, in: path|query, required, schema, description}], body jsonb NULL, body_required,
  kind (read | write | destructive), position, PRIMARY KEY (tenant_id, connection_id, name)
);
```

## Bağlantı sağlığı ve bırakılan uç adları (göç 0132, ARC, ADR-051 eki)

```sql
ALTER TABLE mcp_connections, api_operations           -- connections; RLS ve kiracı süzgeci tablodan
  ADD health text NOT NULL DEFAULT 'unknown' CHECK (health IN ('unknown', 'ok', 'slow', 'unreachable', 'auth_failed')),
  ADD health_reason text (kısa kod: [a-z0-9_]{1,60}), ADD health_latency_ms integer (≥ 0), ADD health_checked_at;
ALTER TABLE api_operations  ADD health_source text CHECK (health_source IN ('check', 'use'));
ALTER TABLE api_connections ADD retired_names text[] NOT NULL DEFAULT '{}';
```

- Yalnızca son sonuç tutulur (geçmiş yok). Ham yanıt, hata metni ve adres saklanmaz. Sağlık yazımı `updated_at`'i
  değiştirmez; işlemde yalnızca görülen tanım (ad, yöntem, yol, parametre, gövde) hâlâ geçerliyse yazılır.
- REST bağlantısının kendi durumu saklanmaz: denenmiş uçlarının en kötüsünden türetilir.
- `retired_names`: anlamı değişen ya da silinen ucun eski adı; o bağlantıda bir daha verilmez.
- `api_operations.params` öğesi isteğe bağlı `example` taşıyabilir (denetimin örnek değeri; modele gitmez).

## Kurum araç kuralları (göç 0042, ADR-049)

```sql
CREATE TABLE tool_rules (                             -- RLS + FORCE, hisar_ro kapalı (kurumun iç kuralı)
  tenant_id, id, name (1–80), enabled,
  connection_id (FK mcp_connections ON DELETE CASCADE), tool ("*" = bağlantının bütün araçları),
  conditions jsonb [{field, op, value}] (≤ 10), effect (allow|approve|deny), message (≤ 300),
  assistants text[] (asistan kısa adları; boş = hepsi), channels text[] ⊆ {portal, api, embed, preview, eval},
  position (ilk eşleşen karar verir), created_by, created_at, updated_at
);
```

Bağımlılık uyarıları için tablo yok: istekte bağlantılar, katalog (`mcp_tools.schema_hash`), skill'ler, asistanlar ve
değerlendirme senaryolarından hesaplanır.

## Koleksiyonun genel API erişimi (göç 0059, M2 adım 6, ADR-061)

```sql
ALTER TABLE collections ADD COLUMN api_access boolean NOT NULL DEFAULT false;
```

Müşterinin API anahtarı (genel RAG API'si) yalnızca `api_access` açık **ve** `allowed_groups` boş, arşivde olmayan
koleksiyonu görür.
Parça tablosuna yazan tek yer `VectorIndex`'in pgvector adaptörüdür (`modules/knowledge/adapters/pg_vector_index.py`).

## studio modülü (M4, ADR-067; göç yok)

Tablolar değişmedi. Studio tablolarının SQL'i `modules/studio/adapters/pg_*.py`'de (asistan, sürüm, skill, yayın
kuralı, kurum talimatı, genel asistan, gömme ayarı); portalın kiracı işlemi bunları `StudioTablesFor`
(`PgStudioTables`) ile aynı transaction'da kurar. connections kurum kuralının asistan süzgecini `AssistantSlugs`
(yalnızca kısa adlar) ile, evaluation asistan bilgisini `AssistantFacts`'in studio uygulamasıyla okur.


## conversations modülü (M5, ADR-068; göç yok)

Tablolar değişmedi. Konuşma, ileti, ek, geri bildirim ve soru konusu SQL'i `modules/conversations/adapters/pg_*.py`'de;
portalın kiracı işlemi bunları `ConversationsTablesFor` (`PgConversationsTables`) ile kurar. Saklama süpürücüsü ve
soru konusu gömmesi de modülde (ingest-worker bağlar). Konuşma listesindeki hedef adı ve geri bildirim sayımındaki
asistan kısa adı studio / knowledge tablolarına JOIN'le değil, çağıranın işleminde sözleşmelerden okunur (B1).

## Bileşim ve platform modülü (M6, ADR-069; göç yok)

Tablolar değişmedi. Platform tablolarının SQL'i `modules/platform/adapters/pg_*.py`'de. Portalın kiracı işlemi
`apps/shared/wiring/transaction.py`: tek oturumda bütün modüllerin tabloları; her modül yalnızca kendi `*Unit`
protokolünü görür. Operatörün MCP onay kuyruğu sorgusu (connections) `tenant_directory`'ye JOIN yapmaz.

## Bağlı sistemlerde kullanıcı başına kimlik (göç 0062–0063, ADR-072)

```sql
ALTER TABLE mcp_connections
  ADD identity_mode text NOT NULL DEFAULT 'tenant' CHECK (identity_mode IN ('tenant', 'user', 'mixed')),
  ADD user_server_id text, ADD user_server_name text UNIQUE,   -- karma kipte yazma sunucusu (kullanıcı kimliği)
  ADD catalog_subject text,                                     -- kullanıcı kipinde araç listesini okuyan yönetici
  CHECK ((identity_mode = 'mixed') = (user_server_name IS NOT NULL));
CREATE TABLE mcp_oauth_clients (                     -- RLS + FORCE, hisar_ro kapalı; bağlantıya 1-1
  tenant_id, connection_id (FK mcp_connections ON DELETE CASCADE), issuer, authorization_endpoint, token_endpoint,
  registration (dcr | manual), client_id, client_secret_enc (AES-GCM, API_SECRETS_KEY; bağlam oauth:<bağlantı>),
  scopes text[], PRIMARY KEY (tenant_id, connection_id)
);
CREATE TABLE mcp_user_links (                        -- RLS + FORCE, hisar_ro kapalı; belirteç YOK (LiteLLM'de)
  tenant_id, connection_id (FK mcp_connections ON DELETE CASCADE), subject, linked_at,
  PRIMARY KEY (tenant_id, connection_id, subject)
);
```

Kullanıcının belirteci Hisar veritabanında tutulmaz: LiteLLM saklar, yeniler ve iptal eder. `mcp_user_links` yalnızca
"kim, ne zaman bağladı" (yönetici sayısı, kurum genelinde kaldırma, Bağlı hesaplarım). İki tablo da connections'ın.

## Otonom görevler (göç 0064, ADR-073)

```sql
CREATE TABLE agent_tasks (                          -- harness; RLS + FORCE, hisar_ro kapalı
  tenant_id, id, name (2–80), assistant_id (studio'ya FK yok; tetikte denetlenir), instructions (≤ 4000),
  cron (5 alan; zamanlama DBOS'ta `task-<id>`), owner_subject, notify (none | failure | always), enabled,
  paused_reason, last_run_id, last_run_at, PRIMARY KEY (tenant_id, id)
);
ALTER TABLE runs ADD task_id uuid;                  -- görevin koşuları (görev geçmişi), kanal 'task'
-- runs.channel ve tool_rules.channels kısıtlarına 'task' eklendi
```

**OT O2 (göç 0066):** `agent_tasks.level` (0 salt okunur · 1 öneri · 2 sahibinin onayıyla), `trigger_secret_enc`
(imza sırrı, `API_SECRETS_KEY` ile şifreli, aad `task-trigger:<id>`), `trigger_url_hash` (gizli adres belirtecinin
SHA-256 özeti, tekil). Olay gövdesi DBOS'a girmez:

```sql
CREATE TABLE task_events (                          -- harness; RLS + FORCE, hisar_ro kapalı; 7 gün (retention)
  tenant_id, id, task_id (agent_tasks'a FK, ON DELETE CASCADE), body jsonb (≤ 16384 bayt),
  idempotency_key (görev başına tekil), created_at, PRIMARY KEY (tenant_id, id)
);
```

**OT O3 (göç 0067, ADR-075):** `agent_tasks.level` 0–3 (3: kurala uyan yazma onaysız; yalnızca dört gözle),
`lowered_reason` / `lowered_at` (kendiliğinden kademe inişi); `tool_rules.effect` += `auto`; `change_requests.kind` +=
`task_autonomy`. Onaysız yazma kaydı (bütçe, tekrar, hata; argüman yok):

```sql
CREATE TABLE task_auto_writes (                     -- harness; RLS + FORCE, hisar_ro kapalı; 8 gün (retention)
  tenant_id, id, task_id (agent_tasks'a FK, ON DELETE CASCADE), run_id, connection, tool,
  args_hash (araç + argümanların SHA-256 özeti), ok (NULL: sürüyor ya da cevap gelmedi, CY2), created_at, PRIMARY KEY (tenant_id, id)
);
```

Görevin thread'i (K5): thread kimliği görev kimliğidir; checkpoint tablolarında `hisar_thread` işaretli, görev
silinince ya da asistanı değişince silinir.

**OT O4 (göç 0068, ADR-076):** `agent_tasks.level` 0–4 (4: onaylı yazma listesinin tamamı onaysız). Kademe geçmişi,
kurum ayarı ve görev belleği:

```sql
CREATE TABLE task_level_changes (tenant_id, id, task_id (FK, CASCADE), from_level, to_level, reason, created_at);
CREATE TABLE task_settings (tenant_id PK, full_autonomy bool DEFAULT false, changed_by, changed_at);   -- yalnızca owner
CREATE TABLE store (prefix, key, value jsonb, created_at, updated_at, expires_at, ttl_minutes,          -- LangGraph
                    tenant_id DEFAULT app.tenant_id, PRIMARY KEY (prefix, key));                       -- store 3.1.2
CREATE TABLE store_migrations (v);                                    -- paketin sürümü; uygulama yalnızca okur
```

Hepsi RLS + FORCE, hisar_ro kapalı. Görev belleğinin ad alanı `task.<görev kimliği>`; görev silinince gider.

**AM5 (göç 0080, ADR-084):** Store'un anlamsal dizini; aynı kiracı ayrımı. Kullanıcı ve asistan belleği ad alanı kiracıyı
içerir (store anahtarı kiracı içermez). Kişinin ayar kaydı (`user_settings.<kurum>.<kişi özeti>`, anahtar `settings`):
`{off, general_chat, reasoning_effort}`; ilk ikisi bellek tercihi, `reasoning_effort` genel sohbette düşünme seviyesi
(GDS; yok ya da null → kurumun seçimi). Yazma alan alan birleşir; süresi dolmaz, üye silinince gider. Göç yok.

```sql
CREATE TABLE store_vectors (prefix, key, field_name, embedding vector(1024), created_at, updated_at,
                            tenant_id DEFAULT app.tenant_id, PRIMARY KEY (prefix, key, field_name),
                            FOREIGN KEY (prefix, key) REFERENCES store ON DELETE CASCADE);   -- HNSW, kosinüs
```

**Göç 0070 (TB3, ADR-073 eki):** `agent_tasks.email_result boolean NOT NULL DEFAULT false` — tamamlanan koşunun
cevabı sahibine e-postayla (kurum `task_result_email` ile açar). Metin `runs.output` → gönderimde okunur, kurumun
koruma kurallarıyla maskelenir; iş yalnızca görev, koşu, sahip kimliği taşır. Denetimde `task.result_emailed`
(koşu, karakter sayısı; metin yok).

**Göç 0069 (TB5.1, ANAYASA §15.25):** `assistant_runs` ve `api_runs` silindi (göç 0055'ten beri okunmuyordu; koşu
izi `runs`'ta). Bağlı görünüm ya da yabancı anahtar yoktu; veri taşınmadı.

## Şablon kataloğu (göç 0071, SK, ADR-080)

```sql
catalog_templates          (slug PK, status: draft | published | withdrawn, audience: all | selected, draft jsonb,
                            latest_version, created_by, created_at, updated_at, published_at)   -- taslakta sürüm yok
catalog_template_versions  (slug, version, document jsonb, published_by, published_at)          -- değişmez
catalog_template_audience  (slug, tenant_id)          -- audience = selected; RLS + FORCE, operatöre ayrı politika
```

Kiracısız katalog: yazan `hisar_ops` (ops-api), `hisar_app` okur, `hisar_ro` görmez. `document` dosya şablonuyla aynı
biçim (`catalog/*.yaml` sözlüğü); portal her okumada aynı kurallardan geçirir. Kurum yalnızca yayındaki son sürümü ve
hedefi kendisini tutanı görür; geri çekilen şablondan yeni asistan kurulmaz, kurulmuş asistan çalışır.

**Göç 0072 (SK adım 3):** `catalog_template_events (id, slug, action: draft_saved | published | audience_changed |
withdrawn, version, audience, tenants (sayı), actor, reason, at)` — kiracısız operatör işlemlerinin denetim kaydı;
yalnızca eklenir (`hisar_ops` SELECT + INSERT), şablon içeriği yok, `hisar_app` / `hisar_ro` görmez.
`catalog_template_usage()` (SECURITY DEFINER, yalnızca `hisar_ops`): kurum başına şablondan kurulmuş, arşivde olmayan
asistan sayısı (`assistant_ops_health` deseni).

**Göç 0073 (SK adım 5):** `assistants.template_dismissed_version integer` — kurumun "şimdilik değil" dediği şablon
sürümü. Bildirim: şablonun (yerleşik ya da konsol) sürümü `template_version`'dan büyük ve kapatılan sürüm değilse.
"Taslağa uygula" tanımı ve `template_version`'ı birlikte yazar; bağlantılar, yazma ayarları, alt asistanlar, kurumun
skill'leri, koleksiyonlar ve erişim grupları korunur.

## Asistan arşivi (göç 0065, ADR-074)

```sql
ALTER TABLE assistants ADD archived_at timestamptz, ADD archived_by text;   -- arşivde: hiçbir kanalda çalışmaz
```

## Asistan varlık denetimi (göç 0118, studio, TEL adım 2b)

`studio_assistant_exists(p_tenant, p_assistant) RETURNS boolean` (SECURITY DEFINER, sahibi `hisar_owner`, `search_path` sabit): başka modülün kiracılar arası yazması (voice'un `voice_phone_assign`'ı, göç 0119) asistanın o kurumda var olduğunu yazmayla aynı işlemde bununla denetler; `assistants` tablosu ve yetkileri değişmez. Kurum bağlamını işlem yerel kurar, `WHERE tenant_id = p_tenant AND id = p_assistant` (açık süzgeç + FORCE RLS) satırını `FOR KEY SHARE` ile kilitler, önceki bağlamı geri yükler ve yalnızca boolean döner. Başka kurumun asistanı, bilinmeyen kurum ya da kimlik `false`. Kilit işlem sonuna kadar sürer: asistanın silinmesi (DELETE) bekler. "Var mı"ya bakar: **arşivli asistan için de `true`**; arşivdeki asistanın telefonda karşılanmaması çağrı anındaki okuma yolunun işidir. **EXECUTE:** `PUBLIC`'ten geri alınır, hiçbir role verilmez — yalnızca sahip, yani göçle kurulmuş SECURITY DEFINER fonksiyonların içinden; `hisar_app`, `hisar_ro`, `hisar_ops` ve `hisar_m_*` doğrudan çağıramaz.

## Kaynak düzeyinde yetki (göç 0104–0105, YT3, ADR-092)

```sql
ALTER TABLE assistants  ADD view_groups, edit_groups, delete_groups text[] NOT NULL DEFAULT '{}';   -- studio
ALTER TABLE collections ADD view_groups, edit_groups, delete_groups text[] NOT NULL DEFAULT '{}',   -- knowledge
                        ADD archived_at timestamptz, ADD archived_by text CHECK (length(archived_by) <= 200);
ALTER TABLE documents   ADD deleted_at timestamptz, ADD deleted_by text CHECK (length(deleted_by) <= 200);
CREATE INDEX documents_deleted_idx ON documents (tenant_id, deleted_at) WHERE deleted_at IS NOT NULL;
ALTER TABLE installations   ADD allowed_groups text[] NOT NULL DEFAULT '{}';   -- marketplace
ALTER TABLE mcp_connections ADD allowed_groups text[] NOT NULL DEFAULT '{}';   -- connections
ALTER TABLE voice_profiles  ADD allowed_groups text[] NOT NULL DEFAULT '{}';   -- voice
change_requests.kind += 'resource_delete'                                      -- göç 0105
```

- **Kademe sütunları** kaydın yanında dizi (K6; ayrı bağ tablosu yok): `allowed_groups` kullanır (var olan sütun,
  anlamı aynen; boş = kurumdaki herkes), `view_groups` görür, `edit_groups` düzenler, `delete_groups` siler. Kurulu
  ajan, bağlantı ve seste yalnızca `allowed_groups`. Değerler grup yolu (`departman/finans`). Hangi tablonun hangi
  sütunu tek kayıt defterinde: `hisar_core/resource_access.py` `RESOURCES`; kural da orada (saf, veritabanına
  dokunmaz). Kişisel proje bu kuralın dışındadır: defterde yoktur, paylaşımı `project_shares`'tedir (ANAYASA §7.18 ›
  Kişisel kayıt). Grup silmede sayım ve temizlik (yol ve alt yolları) her tabloda sahibi modülün `GroupReferences`
  adaptörüyle (`modules/<modül>/adapters/pg_group_refs.py`), platformun işleminde.
- **Parça süzgeci:** `chunks.acl_groups` = koleksiyonun dört kademesinin birleşimi (`allowed_groups` boşsa boş).
  Yazan yer tek (`VectorIndex`: koleksiyon güncellemesi, grup silme temizliği, alım işi). Arama SQL'i değişmedi;
  arayanın grupları üst yollarıyla açılmış gelir.
- **Koleksiyon arşivi** (`archived_at`, `archived_by` = kimlik `sub`'ı): arşivdeki koleksiyon aramada, asistanlarda,
  sohbette ve genel API'de kullanılmaz; kalıcı silme yalnızca arşivden.
- **Silinenler** (`documents.deleted_at`, `deleted_by`): silinen dokümanın parçaları aynı işlemde `is_active = false`
  (aramadan çıkar); geri alınınca güncel sürümün parçaları açılır. Kurumun `deleted_retention_days` süresini aşanı
  ingest-worker'ın zamanlanmış işi (`knowledge.purge_deleted`) kalıcı siler; ham dosyaları nesne süpürmesi toplar.
- **Dört göz:** kurumda dört göz açıkken `siler` kademesiyle (modül izni olmadan) istenen kalıcı silme
  `resource_delete` isteği olur; onaylanınca aynı servis çağrısı.
- Göç yalnızca sütun ekler; var olan kayıtlar etkin ve bugünkü erişimiyle kalır. RLS politikaları aynen.

## Bağlantı açma saga'sı (göç 0106, DZ3 A3)

```sql
ALTER TABLE mcp_connections                                                    -- connections
  ADD provision_status text NOT NULL DEFAULT 'ready'
      CHECK (provision_status IN ('provisioning', 'ready', 'failed')),
  ADD auth text CHECK (auth IN ('none', 'bearer', 'api_key', 'basic')),        -- kurum kimliğinin türü
  ADD secret_enc text CHECK (length(secret_enc) <= 8000);                      -- yalnızca açılış süresince
```

- **Sıra (ANAYASA §5 Saga):** istek önce satırı `provisioning` yazar; kısa ad tekilliği ve kurum sınırı aynı işlemde.
  LiteLLM sunucusunu DBOS iş akışı `connections.provision` kurar (portal-api, `connections.team` kuyruğu, kurum başına
  sıralı; iş kimliği `provision:<bağlantı>`). İş akışı girdisi yalnızca kiracı + bağlantı kimliği.
- **Sır:** kurum kimlikli MCP bağlantısının belirteci `Crypto` portuyla (`api-secrets` transit, bağlam
  `mcp:<bağlantı>`) `secret_enc`'e yazılır; açılış bitince (hazır ya da başarısız) silinir. Kalıcı kimlik bilgisi
  yine LiteLLM'de. REST API sırrı (`api_connections.secret_enc`) ve OAuth istemci sırrı değişmedi. `make
  crypto-rewrap` üçünü de çevirir.
- **LiteLLM kimliği:** `server_id` = bağlantı kimliği; karma kipte `user_server_id` = UUIDv5(bağlantı, "user-server").
  Yeniden denemede aynı kimlik: LiteLLM v1.103.4 var olan kimlikte 400 döner, adaptör `GET /v1/mcp/server/{id}` ile
  varlığı doğrular (ileti okunmaz).
- **Telafi:** kimlik reddi ya da geçidin uzun süre yanıt vermemesi → sunucular silinir (404 kabul),
  `provision_status = failed`, `audit_log` `mcp.provision_failed` (`detail.error_code`). Eşzamanlı yanıtta satır da
  silinir (aynı adla yeniden denenir); süre dolduktan sonra başarısız olan bağlantı listede `failed` görünür, silinir.
- `status` (pending / approved / rejected, onay) ayrı sütun, anlamı aynen. Var olan kayıtlar `ready`.

## Kurumun saat dilimi (göç 0107, DZ3 A5)

```sql
ALTER TABLE tenants ADD timezone text CHECK (length(timezone) BETWEEN 1 AND 64);   -- platform; boş = varsayılan
GRANT UPDATE (timezone) ON tenants TO hisar_app;                                  -- yalnızca bu sütun
```

- IANA adı (uygulamada `zoneinfo.available_timezones()` ile doğrulanır); boşsa kurulum varsayılanı
  (`CoreSettings.default_timezone`, ortam `DEFAULT_TIMEZONE`). Kodda saat dilimi değişmezi yalnızca orada.
- Okuma platform sözleşmesinden: işlem içinde `TenantAccount.timezone()`, işlem dışından `TenantTimezones.timezone(
  tenant_id)` (`PgTenantTimezones`). Kullananlar: harness (görev cron'u, `runs_today`, ajan koşusunun bugünü / saat
  notu / aylık bütçe), voice (görüşme günleri, gece penceresi), portal görünümleri (kişi bütçesi ayı, yoğunluk haritası).
- Değişiklik `tenant.timezone_changed` denetim kaydı ve `platform.tenant_timezone_changed` olayı; harness tüketicisi
  (`harness.on_tenant_timezone_changed`, portal-api) kurumun bütün görevlerinin DBOS cron kaydını yeni dilimle kurar.

## Yazma çağrısının "başladı" işareti (göç 0133, CY, ADR-046 eki)

```sql
ALTER TABLE mcp_pending_actions ADD started_at timestamptz;   -- harness; RLS + FORCE ve yetkiler tablodan
```

- Dış sisteme giden çağrının hakkı: çağrıdan hemen önce tek `UPDATE` ile, yalnızca `approved` satırda ve bir kez dolar
  (`PendingActions.start`). Dolu işlem bir daha çağrılmaz; kurtarılan koşu sonucun bilinmediğini söyler ve satırı
  `failed` yapar. `failed` ve `started_at` boş: çağrı hiç yapılmadı.
- **Onaysız yazma** (API `auto` kipi, `record_auto`) satırını çağrıdan önce `approved` ve `started_at` dolu yazar;
  arka plan ve thread koşusunda `thread_id` + `tool_call_id` ile tekildir. Karttan `created_at = decided_at` ile ayrılır
  (aynı işlemde yazılır; kartın kararı hep sonraki işlemde). `arguments` hiç yazılmaz.
- Göçten önceki satırlarda NULL (değer yazılmaz): başlayıp başlamadığı bilinmez.

### Çağrının sonucu (göç 0134, CY2)

```sql
ALTER TABLE mcp_pending_actions ADD outcome text CHECK (outcome IN ('done', 'error', 'no_reply'));
```

- `done`: yapıldı (`status` `approved`). `error`: sistem hata döndü (`failed`). `no_reply`: cevap gelmedi ya da koşu
  kesildi, işlem yapılmış olabilir (`failed`). Boş: başlamadı, sürüyor ya da göçten önceki satır.
- Tek yönlü (`PendingActions.finish`): `done` ve `error` değişmez; `no_reply` yalnız boşa yazılır, geç gelen gerçek sonuç
  onun yerine geçer. Koşu kesilince (`interrupt_writes`) yalnız o koşunun başlattığı satırlar `no_reply` olur.
