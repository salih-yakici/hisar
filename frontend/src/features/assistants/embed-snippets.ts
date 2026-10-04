/** "Uygulamana göm" örnekleri (ADR-020). API anahtarı yalnızca müşterinin sunucusunda; tarayıcı belirteç alır. */
export interface EmbedSnippets {
  curl: string
  python: string
  node: string
  page: string
  iframe: string
}

export function embedSnippets(opts: { sessionsUrl: string; widgetUrl: string; modelName: string }): EmbedSnippets {
  const { sessionsUrl, widgetUrl, modelName } = opts
  const body = JSON.stringify({ assistant: modelName, user_groups: ["ik"] })
  return {
    curl: `curl -X POST ${sessionsUrl} \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '${body}'
# → {"token": "hes_…", "expires_at": "…", "frame_url": "…"}  (15 dakika geçerli)
# user_groups isteğe bağlı: verilirse yalnızca bu grupların gördüğü bağlı koleksiyonlarda arar.`,
    python: `# Kendi sunucunda (ör. Flask/FastAPI): tarayıcı bu uca gelir, API anahtarı burada kalır
import os

import httpx


def hisar_token(kullanici_gruplari: list[str]) -> str:
    r = httpx.post(
        ${JSON.stringify(sessionsUrl)},
        headers={"Authorization": f"Bearer {os.environ['HISAR_API_KEY']}"},
        json={"assistant": ${JSON.stringify(modelName)}, "user_groups": kullanici_gruplari},
        timeout=10,
    )
    r.raise_for_status()
    return r.json()["token"]`,
    node: `// Kendi sunucunda (Express): oturum açmış kullanıcın için belirteç üretir
app.get("/hisar-token", requireLogin, async (req, res) => {
  const r = await fetch(${JSON.stringify(sessionsUrl)}, {
    method: "POST",
    headers: { Authorization: \`Bearer \${process.env.HISAR_API_KEY}\`, "Content-Type": "application/json" },
    body: JSON.stringify({ assistant: ${JSON.stringify(modelName)}, user_groups: req.user.groups }),
  })
  if (!r.ok) return res.status(502).end()
  res.json({ token: (await r.json()).token })
})`,
    page: `<!-- İK / ERP sayfanda -->
<div id="hisar-asistan"></div>
<script src="${widgetUrl}"></script>
<script>
  Hisar.mount({
    target: "#hisar-asistan",
    height: 560,
    // Süre dolunca SDK bunu yeniden çağırır; sohbet kesilmez
    getToken: () => fetch("/hisar-token").then((r) => r.json()).then((d) => d.token),
  })
</script>`,
    iframe: `<!-- SDK'sız: sunucun frame_url'i sayfaya yazar (belirteç 15 dakika geçerli) -->
<iframe src="{{ frame_url }}" title="Asistan" referrerpolicy="no-referrer"
        style="width:100%;height:560px;border:0;border-radius:14px"></iframe>`,
  }
}
