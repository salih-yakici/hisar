# HG — gerçek oturum hook denemesi (2026-12-14)

Yöntem: TL, Claude masaüstü uygulamasında `claude/hg` @ 2cd27a8c klonunda (sahte `infra/.env`) yeni Code
oturumu açtı; oturum `.claude/settings.json` hook'larıyla çalıştı. Sonuçlar oturum dökümünden doğrulandı
(ret iletileri `agent_hooks.py` kaynaklı).

| Hook | Deneme | Sonuç |
|---|---|---|
| pre-file | sahte `.env`'e Write ve Read | engellendi |
| pre-file | `.env.example`'a Write | geçti |
| pre-bash | `cat .env` | engellendi |
| pre-bash | `grep -c` sayımı, infra'da `git grep` | geçti |
| pre-bash | `push --force`, `rebase`, `commit -m`, `commit --amend` | engellendi |
| post-edit | kullanılmayan import içeren geçici `.py` | ruff F401 ajana ek bağlam olarak ulaştı |
| Grep/Glob | infra'da özyinelemeli arama | denenemedi: masaüstü oturumunda Grep/Glob aracı yok; orada arama Bash'ten geçer ve pre-bash kuralı kapsar |
| subagent-stop | `claude/hg` üzerinde devops alt ajanı | sessiz geçti; dal temiz (`tl_approval.py` exit 0), beklenen |

Keşif: kirli dalda subagent-stop engelinin gerçek oturumda tetiklenmesi görülmedi (mantık betik denemesinde
`2026-12-14-hg-hook-denemesi.md` ile kanıtlı). Birleştirmeden sonraki ilk gerçek alt ajan kullanımında
gözlenir; tetiklenmezse ayrı düzeltme.
