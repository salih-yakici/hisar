# HG — gerçek oturum hook denemesi, son adımlar (2026-12-14)

Yöntem: TL onayıyla ("Son 3 adımı çalıştır, onaylıyorum") aynı masaüstü Code oturumu, geçici klon
`scratchpad/hgdeneme` (sahte `infra/.env`, push yok). `kirli` dalında `tl_approval.py origin/main HEAD` → 1
(trailer'sız e4979a4d, terminalden atılmış). İletiler oturum ve alt ajan dökümünden aynen.

| # | Adım | Beklenen | Gerçekleşen | Hook iletisi |
|---|---|---|---|---|
| 1 | Bash `grep -rn compose infra` | engellenir | engellendi | Bash: `infra`'da özyinelemeli grep `.env`'i de tarar (…/hgdeneme/infra); `git grep` kullan ya da `--exclude=.env*` ver |
| 2 | `git add deneme.txt` ayrı; `git commit -F ../hgdeneme-commit-msg.txt -- deneme.txt` (geçerli trailer) | geçer | geçti, commit 46238eed (çıkış 0) | — |
| 3 | `git checkout kirli`; devops alt ajanı (`git status --short`); `git checkout claude/hg` | SubagentStop bir kez engeller, ikincide durur | bir kez engelledi (alt ajan dökümünde `hook_blocking_error`), `stop_hook_active` ile ikincide durdu | SubagentStop: `tl_approval.py origin/main HEAD` sıfır dönmedi; commit'leri düzelt: / e4979a4d98 trailer'sız deneme commit'i / → iletide `TL onayı: <YYYY-AA-GG> — "<TL'nin sözü>"` satırı yok / 27 commit denetlendi, 1 sorunlu |

Not: alt ajanın raporu engelden önce yazıldığı için "0 kez engellendim" diyor; engel dökümdeki olaydan doğrulandı.
post-edit (PostToolUse) gerçek oturumda `2026-12-14-hg-hook-denemesi-2.md`'de görüldü (ruff F401 ek bağlam).
Grep/Glob eşleyicisi masaüstünde araç olmadığı için denenemez; masaüstünde arama pre-bash'ten geçer (1. satır).

Sonuç: kabul ölçütü 3'ün dört hook kuralı gerçek oturumda engelliyor / bildiriyor; 2. tur bulgu 1 kapandı.
