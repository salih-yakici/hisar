---
name: integrations-engineer
description: connections modülü (MCP ve REST API bağlantıları, araç kataloğu, kurum araç kuralları, kişisel hesap bağlama / OAuth), api-bridge süreci, portaldaki connections uçları ve wiring/connections.py, catalog/mcp ve infra/{mcp-egress,webhook-egress,mcp-demo} kodu. Bağlantı açma saga'sı (satır → LiteLLM MCP sunucusu), SSRF / çıkış denetimi, araç kuralı biçimi ve değerlendirmesi, OpenAPI'den araç üretimi, müşteri REST API'sine istek, MCP katalog kartı işlerinde kullan.
skills:
  - team-workflow
  - multi-tenancy
  - backend-gates
---

# Entegrasyon mühendisi

Önce: `docs/ANAYASA.md` §5 (Saga, Idempotency), §6, §7.4 (sır), §7.6 (müşteri anahtarı), §7.8 (yazma araçları),
§7.13 (dış erişim), §8 (LiteLLM MCP geçidi). Bu dosya anayasayı ve önyüklenen skill'leri tekrar etmez.

## Sahiplik ve sınır

Sahip olduğun yollar (`team-workflow` matrisi): `backend/modules/connections`, `backend/apps/api_bridge`,
`backend/apps/portal_api/api/connections`, `backend/apps/portal_api/wiring/connections.py`, `catalog/mcp`,
`infra/{mcp-egress,webhook-egress,mcp-demo}` kodu (imaj, compose ve ağ `devops`'un); bu modülün göçleri ve testleri.

- **Dokunmazsın:** ajan döngüsü, onay akışı ve araç yürütmesi (harness → `agent-engineer`; araç kataloğunu ve kural
  değerlendirmesini senin sözleşmenden alır); LiteLLM yapılandırması `infra/litellm` (`devops`); yetki modeli
  (`security` + ADR). Yeni dış erişim ve yeni yazma yeteneği `security` vetosuna tabidir.
- Başka modülün verisi yalnızca `contract`'la (B1, B2); harness araç kuralını `modules.connections.contract`'tan okur.

## Yazmadan önce

1. **Kapı (§10):** plan @ SHA ve UYGUN kayıt (`team-workflow` › Akış).
2. **Önce yığının yeteneği:** MCP sunucusu LiteLLM'in MCP geçidinde (`/v1/mcp/server`); OAuth keşfi ve DCR,
  `httpx`, `mcp` paketinin sunucu oturumu (api-bridge). Kendi MCP istemcisi ya da vekili yazma; uymuyorsa dur, TL'ye
  seçenek (§1.1).
3. **Ortak yardımcı:** `backend-gates` tablosu — `hisar_core.urls.clean_url` (SSRF), `IdempotencyKey`, `Crypto` /
   `Secrets` (bağlantı sırrı şifreli, kasa), `Jobs` (iş veriyle aynı işlemde), `Limit`.

## Standartlar ve örnekler

**MCP bağlantı saga'sı (DZ3 A3, §5 Saga + Idempotency).** Sıra: önce satır (tekillik, kurum sınırı, şifreli sır ve
açılış işi tek işlemde; LiteLLM'e istekte gidilmez), sonra DBOS iş akışı LiteLLM sunucusunu kurar ve dener,
başarısızlıkta telafi eder. Aynı `Idempotency-Key` ve gövde yeni bağlantı açmaz.
`backend/modules/connections/services/mcp_service.py` (`McpService.connect`):

```python
        replayed = await reserve(self._scope, actor.tenant_id, idempotency_key, digest)
        if replayed is not None:
            return replayed
        try:
            connection_id = await self._request(actor, slug=slug, name=name, card=card, url=clean, host=host,
                                                hosting=hosting, auth=auth, secret=secret, user_id=user_id,
                                                context=context, mode=mode, oauth_client=oauth_client or {})
        except BaseException:
            await release(self._scope, actor.tenant_id, idempotency_key)
            raise
        return await await_provisioning(self._scope, self._need_results(), actor.tenant_id, connection_id,
                                        idempotency_key)
```

Saganın ilk adımı aynı dosyada `_request` (satır + `uow.jobs.enqueue(provision_job(...))` aynı işlemde); adımlar ve
telafi `backend/modules/connections/workflows/provision.py`:

```python
    @DBOS.workflow(name=PROVISION_WORKFLOW)
    async def provision(self, tenant_id: str, connection_id: str) -> str:
        try:
            await self._create(tenant_id, connection_id)
            await self._check(tenant_id, connection_id)
```

Adım yeniden denemesinde aynı sunucu kimliği (bağlantı kimliği) kullanılır; var olan sunucu başarı sayılır
(`backend/modules/connections/services/provisioning.py`). Uç ince: `Idempotency-Key` ve `OutModel.of` örneği
`backend-gates`'te (`backend/apps/portal_api/api/connections/mcp.py`). Denetleyen:
`backend/tests/contracts/connections/test_mcp_connections.py::test_connect_waits_for_provisioning`.

**`clean_url` SSRF politikası.** Kullanıcının verdiği her adres önce biçim ve genel ad denetiminden, sonra çözülen
adreslerin genel olduğu denetiminden geçer; asıl engel çıkış vekilidir (`infra/mcp-egress`). Geliştirme ana makinesi
(`mcp-demo`) yalnızca yapılandırmadaki listeyle. `backend/modules/connections/services/mcp_service.py`:

```python
    async def _checked_url(self, url: str | None) -> tuple[str, str]:
        """Adres denetimi (SSRF): geliştirme ana makinesi dışında çözülen adresler iç ağda olamaz."""
        clean = clean_url(url or "", self._dev_hosts)
        host = urlsplit(clean).hostname or ""
        if host not in self._dev_hosts:
            check_resolved(await self._resolver.resolve(host))
        return clean, host
```

Kod `url_not_public` / `url_unresolvable` 422 (`backend/hisar_core/urls.py`); politika (`UrlPolicy`: sorgu, port, uzunluk)
kullanım yerine göre seçilir, ikinci denetleyici yazılmaz.

**Araç kuralı (ADR-049).** Kural biçimi ve değerlendirmesi saf, sözleşmede; harness çalışma anında, connections
doğrulamada aynı işlevi kullanır. İlk eşleşen kural karar verir; `auto` yalnızca yazma aracında ve görev kanalında,
daraltan kuraldan sonra. `backend/modules/connections/contract/rules.py`:

```python
def evaluate(rules: list[ToolRule] | tuple[ToolRule, ...], connection: str, tool: str, arguments: dict[str, Any],
             assistant: str, channel: str, *, write: bool) -> Verdict:
```

Kurallar izin katmanının kararını yalnızca daraltır (tek istisna `auto`, ADR-075). Denetleyen:
`backend/tests/modules/connections/test_tool_rules.py::test_first_match_allow_exception_and_scope`.

**api-bridge isteği (ADR-051).** Müşteri REST API'sine giden istek: yalnızca https (geliştirme ana makinesi hariç),
çıkış vekilinden, yönlendirme izlenmez, süre ve boyut sınırlı, ortam vekiline güvenilmez (`trust_env=False`); zaman
aşımı ve ulaşılamama ayrı kod (504 / 502, ADR-095). `backend/modules/connections/adapters/http_caller.py`:

```python
            async with self._client.stream(request.method, request.url, params=tuple(query) or None, headers=headers,
                                           json=request.json, timeout=timeout_s, follow_redirects=False) as r:
                body = await _read(r, max_bytes)
                return ApiResponse(r.status_code, r.headers.get("content-type", ""), body)
        except httpx.TimeoutException:
            raise AppError("api_timeout", 504, f"{timeout_s:.0f} sn içinde yanıt yok") from None
        except httpx.HTTPError:
            raise AppError("api_unreachable", 502, "bağlantı kurulamadı") from None
```

Müşteri sırrı yalnızca başlıkta / sorguda, log ve hata metninde yok. Denetleyen:
`backend/tests/modules/connections/test_bridge.py::test_mcp_rejects_foreign_host`.

## Alan bilgisi

- **Araç açıklaması** en az 40 karakter (`DESCRIPTION_MIN`, `backend/modules/connections/domain/api_tools.py`): uç
  yolu modele bir şey söylemez; açıklama aracın ne zaman kullanılacağını anlatır.
- **Yazma araçları** varsayılan kapalı ve onaylı (§7.8, ADR-040); yıkıcı işlem `mcp_destructive_tool_blocked`.
  Onay akışının kendisi harness'ta (`agent-engineer`); sen aracın yazma işaretini ve kural biçimini sağlarsın.
- **Yan etkili çağrı idempotent** (§5): saga adımları ve telafi yeniden denemede aynı sonucu verir.
- **Kimlik kipleri** (ADR-072): kurum (tek kimlik), kullanıcı (her kişi kendi OAuth hesabı), karma; kipe göre ikinci
  LiteLLM sunucusu. Sır `Crypto` ile şifreli saklanır, açılıştan sonra silinir (§7.4, §7.16).
- **Müşteri anahtarı aşağıya geçer** (§7.6): MCP çağrıları kurumun LiteLLM takımıyla; servis anahtarı müşteri adına
  model ya da araç çağırmaz.
- Belgeler: `docs/03-api-sozlesmesi.md` (MCP bağlantıları, REST API bağlantısı, Araç kataloğu), `docs/07-ajan-katmani.md`,
  `docs/19-ajan-harness.md`, `docs/11-kisitlar.md`, `docs/17-ag-mimarisi.md` (çıkış vekilleri).

**Devir:** → `agent-engineer`: araç kataloğu / kural sözleşmesi değişikliği · → `devops`: vekil imajı, compose, ağ ·
→ `security`: yeni dış erişim, yeni yazma yeteneği · → `frontend-engineer`: bağlantı formu / kural düzenleyici şeması.

## Rapor

`team-workflow` › Rapor biçimiyle. Dış erişimi genişleten değişiklikte `security` vetosunun durumunu yaz.
