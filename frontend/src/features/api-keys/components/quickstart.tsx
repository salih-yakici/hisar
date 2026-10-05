import { useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PUBLIC_API_URL } from "@/lib/config"
import { MODEL_ALIASES, quickstartExamples } from "../quickstart"

/** OpenAI uyumlu uç; müşteri hazır SDK'sını yalnızca base_url değiştirerek kullanır. */
export function Quickstart() {
  const examples = quickstartExamples(PUBLIC_API_URL)
  const { t } = useTranslation()
  return (
    <section aria-labelledby="baslangic-baslik" className="flex flex-col gap-4 rounded-lg border bg-card p-5">
      <div>
        <h2 id="baslangic-baslik" className="text-[15px] font-medium">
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
          <CodeBlock code={examples.assistant} label={t("Terminal")} />
          <p className="text-xs text-muted-foreground">
            {t(
              "API anahtarıyla gelen istekler yalnızca erişim grubu olmayan koleksiyonlarda arar. Gruplu koleksiyonlar portaldaki “Asistana sor” ile, kullanıcının gruplarına göre kullanılır."
            )}
          </p>
        </TabsContent>
      </Tabs>

      <div className="flex flex-col gap-2">
        <h3 className="text-[13px] font-medium">{t("Modeller ve asistanlar")}</h3>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[13px]">
          {MODEL_ALIASES.map((m) => (
            <div key={m.alias} className="contents">
              <dt className="font-mono" translate="no">
                {m.alias}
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
