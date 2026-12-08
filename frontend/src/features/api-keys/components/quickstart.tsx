import { useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useModelNames } from "@/lib/models/hooks"
import { PUBLIC_API_URL } from "@/lib/config"
import { chatExample } from "@/lib/api-examples/chat"
import { ragExamples } from "@/lib/api-examples/knowledge"
import { MODEL_PLACEHOLDER } from "@/lib/api-examples/snippet"
import { ASSISTANT_MODEL, ASSISTANT_USE, MODEL_ROLES, MODEL_USES } from "../quickstart"

/** OpenAI uyumlu uç; müşteri hazır SDK'sını yalnızca base_url değiştirerek kullanır. */
export function Quickstart() {
  const names = useModelNames()
  const { t } = useTranslation()
  const examples = chatExample(PUBLIC_API_URL, { model: names.strong ?? MODEL_PLACEHOLDER })
  const assistant = chatExample(PUBLIC_API_URL, {
    model: ASSISTANT_MODEL,
    message: t("Yıllık izin kaç gün?"),
    sources: true,
  })
  const rag = ragExamples(PUBLIC_API_URL, "<collection-id>")
  const rows = [
    ...MODEL_ROLES.flatMap((role) => (names[role] ? [{ name: names[role], use: MODEL_USES[role] }] : [])),
    { name: ASSISTANT_MODEL, use: ASSISTANT_USE },
  ]
  // Tek GPU'da güçlü ve hızlı aynı model olabilir: aynı ad iki kez yazılmaz
  const unique = rows.filter((r, i) => rows.findIndex((x) => x.name === r.name) === i)
  return (
    <section aria-labelledby="start-title" className="flex flex-col gap-4 rounded-lg border bg-card p-5">
      <div>
        <h2 id="start-title" className="text-card-title font-medium">
          {t("Başlangıç kılavuzu")}
        </h2>
        <p className="mt-1 text-muted-foreground">
          {t("API OpenAI uyumludur; mevcut SDK'nda yalnızca adresi ve anahtarı değiştir.")}
        </p>
      </div>

      <CodeBlock code={PUBLIC_API_URL} label="base_url" />

      <Tabs defaultValue="curl">
        <TabsList>
          <TabsTrigger value="curl">curl</TabsTrigger>
          <TabsTrigger value="python">Python</TabsTrigger>
          <TabsTrigger value="typescript">TypeScript</TabsTrigger>
          <TabsTrigger value="assistant">{t("Asistan")}</TabsTrigger>
          <TabsTrigger value="knowledge">{t("Bilgi tabanı")}</TabsTrigger>
        </TabsList>
        <TabsContent value="curl">
          <CodeBlock code={examples.curl} label={t("Terminal")} />
        </TabsContent>
        <TabsContent value="python">
          <CodeBlock code={examples.python} label="Python" />
        </TabsContent>
        <TabsContent value="typescript">
          <CodeBlock code={examples.typescript} label="TypeScript" />
        </TabsContent>
        <TabsContent value="assistant" className="flex flex-col gap-2">
          <CodeBlock code={assistant.curl} label={t("Terminal")} />
          <p className="text-xs text-muted-foreground">
            {t(
              "API anahtarıyla gelen istekler yalnızca erişim grubu olmayan koleksiyonlarda arar. Gruplu koleksiyonlar portaldaki “Asistana sor” ile, kullanıcının gruplarına göre kullanılır."
            )}
          </p>
        </TabsContent>
        <TabsContent value="knowledge" className="flex flex-col gap-2">
          <CodeBlock code={`${rag.list}\n\n${rag.search}`} label={t("Terminal")} />
          <p className="text-xs text-muted-foreground">
            {t(
              "Koleksiyonu API'ye açmak, kimliğini görmek, doküman yükleme ve durum örnekleri için: Koleksiyonlar › koleksiyon › API sekmesi."
            )}
          </p>
        </TabsContent>
      </Tabs>

      <div className="flex flex-col gap-2">
        <h3 className="text-label font-medium">{t("Modeller ve asistanlar")}</h3>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-label">
          {unique.map((m) => (
            <div key={m.name} className="contents">
              <dt className="font-mono" translate="no">
                {m.name}
              </dt>
              <dd className="text-muted-foreground">{t(m.use)}</dd>
            </div>
          ))}
        </dl>
        <p className="text-xs text-muted-foreground">
          {t("İstek başına girdi/çıktı sınırları Genel bakış sayfasındaki kısıtlar tablosundadır.")}
        </p>
      </div>
    </section>
  )
}
