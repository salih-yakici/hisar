/** "Uygulamana göm" örnekleri (ADR-020). API anahtarı yalnızca müşterinin sunucusunda; tarayıcı belirteç alır. */
import { KEY_ENV } from "@/lib/api-examples/snippet"
import { currentLanguage, translate as t } from "@/lib/i18n"

export interface EmbedSnippets {
  curl: string
  python: string
  node: string
  page: string
  iframe: string
}

export function embedSnippets(opts: {
  sessionsUrl: string
  widgetUrl: string
  modelName: string
  /** Pencerede onaylı yazma açık (ADR-046): ziyaretçinin kimliği oturuma verilir */
  withUser?: boolean
}): EmbedSnippets {
  const { sessionsUrl, widgetUrl, modelName, withUser } = opts
  const body = JSON.stringify({
    assistant: modelName,
    user_groups: ["ik"],
    ...(withUser ? { user: { id: "P-1002", name: "Ayşe Yılmaz" } } : {}),
  })
  return {
    curl: `curl -X POST ${sessionsUrl} \\
  -H "Authorization: Bearer $${KEY_ENV}" \\
  -H "Content-Type: application/json" \\
  -d '${body}'
# → {"token": "hes_…", "expires_at": "…", "frame_url": "…"}  (${t("15 dakika geçerli")})
# ${t("user_groups isteğe bağlı: verilirse yalnızca bu grupların gördüğü bağlı koleksiyonlarda arar.")}${
      withUser
        ? `\n# ${t("user: ziyaretçinin kurum içi kimliği; pencerede onaylı yazma yalnızca bu verilirse çalışır.")}`
        : ""
    }`,
    python: `# ${t("Kendi sunucunda (ör. Flask/FastAPI): tarayıcı bu uca gelir, API anahtarı burada kalır")}
import os

import httpx


def hisar_token(kullanici_gruplari: list[str]${withUser ? ", kullanici_no: str, ad_soyad: str" : ""}) -> str:
    r = httpx.post(
        ${JSON.stringify(sessionsUrl)},
        headers={"Authorization": f"Bearer {os.environ['${KEY_ENV}']}"},
        json={"assistant": ${JSON.stringify(modelName)}, "user_groups": kullanici_gruplari${
          withUser
            ? `,
              "user": {"id": kullanici_no, "name": ad_soyad}`
            : ""
        }},
        timeout=10,
    )
    r.raise_for_status()
    return r.json()["token"]`,
    node: `// ${t("Kendi sunucunda (Express): oturum açmış kullanıcın için belirteç üretir")}
app.get("/hisar-token", requireLogin, async (req, res) => {
  const r = await fetch(${JSON.stringify(sessionsUrl)}, {
    method: "POST",
    headers: { Authorization: \`Bearer \${process.env.${KEY_ENV}}\`, "Content-Type": "application/json" },
    body: JSON.stringify({ assistant: ${JSON.stringify(modelName)}, user_groups: req.user.groups${
      withUser ? ", user: { id: req.user.id, name: req.user.name }" : ""
    } }),
  })
  if (!r.ok) return res.status(502).end()
  res.json({ token: (await r.json()).token })
})`,
    page: `<!-- ${t("İK / ERP sayfanda")} -->
<div id="hisar-assistant"></div>
<script src="${widgetUrl}"></script>
<script>
  Hisar.mount({
    target: "#hisar-assistant",
    height: 560,
    lang: "${currentLanguage()}", // ${t('pencerenin dili: "tr" ya da "en"')}
    // ${t("Süre dolunca SDK bunu yeniden çağırır; sohbet kesilmez")}
    getToken: () => fetch("/hisar-token").then((r) => r.json()).then((d) => d.token),
  })
</script>`,
    iframe: `<!-- ${t("SDK'sız: sunucun frame_url'i sayfaya yazar (belirteç 15 dakika geçerli)")} -->
<iframe src="{{ frame_url }}" title="${t("Asistan")}" referrerpolicy="no-referrer"
        style="width:100%;height:560px;border:0;border-radius:14px"></iframe>`,
  }
}
