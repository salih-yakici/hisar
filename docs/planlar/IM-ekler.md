# IM — ekler (harfiyen metin)

Plan: `docs/planlar/IM.md` sürüm 3, adım 2c. TL kararı: `docs/denetim/2026-12-17-im.md` §7 ("onaylıyorum", yol (a)).
Ajan dışı yol; yürürlük TL onaylı commit ve denetmenin anayasa değişikliği incelemesiyle (ADR-098 ek 5).

## E1 — `.claude/agents/devops.md:49`

TL kaydı satırı `:48` diye anıyor; ölçülen satır 49 (`git grep -n "prom/prometheus" -- .claude/agents/devops.md`),
çitin ilk satırı. Yalnızca bu satır değişir; girinti (4 boşluk) aynı kalır.

Eski:

```text
    image: prom/prometheus:v3.15.0@sha256:efd719c99d83b060d9daefdcf00360461adf279f45ef5391f8d111892118753e
```

Yeni:

```text
    image: prom/prometheus:v3.15.1@sha256:fa3302279710be2f21a8301ec17a8b4f2301fd829bd113839b3b6b02b6f191a2
```

Kanıt: yeni satır `infra/compose.yml:1357` ile aynı ve dosyada tam bir kez geçiyor; çitin çapası `infra/compose.yml`
(`backend/tests/test_agent_docs.py::test_example_anchors_resolve`).
