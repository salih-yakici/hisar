import { useId } from "react"
import { useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type { Snippets } from "@/lib/api-examples/snippet"

interface Advanced {
  checked: boolean
  onChange: (checked: boolean) => void
}

/** Bir API örneğinin curl · Python · TypeScript sekmeleri (MH). `advanced` verilirse "Gelişmiş parametrelerle"
 * anahtarı aynı örneğin parametreli hâline geçirir; örneği çağıran üretir. */
export function ApiExampleTabs({ examples, advanced }: { examples: Snippets; advanced?: Advanced }) {
  const { t } = useTranslation()
  const switchId = useId()
  return (
    <Tabs defaultValue="curl" className="min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <TabsList>
          <TabsTrigger value="curl">curl</TabsTrigger>
          <TabsTrigger value="python">Python</TabsTrigger>
          <TabsTrigger value="typescript">TypeScript</TabsTrigger>
        </TabsList>
        {advanced && (
          <div className="flex min-h-9 items-center gap-2">
            <Switch id={switchId} checked={advanced.checked} onCheckedChange={advanced.onChange} />
            <Label htmlFor={switchId} className="text-sm">
              {t("Gelişmiş parametrelerle")}
            </Label>
          </div>
        )}
      </div>
      <TabsContent value="curl" className="min-w-0">
        <CodeBlock code={examples.curl} label={t("Terminal")} />
      </TabsContent>
      <TabsContent value="python" className="min-w-0">
        <CodeBlock code={examples.python} label="Python" />
      </TabsContent>
      <TabsContent value="typescript" className="min-w-0">
        <CodeBlock code={examples.typescript} label="TypeScript" />
      </TabsContent>
    </Tabs>
  )
}
