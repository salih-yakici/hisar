import { useState, type ReactNode } from "react"
import { AppWindowIcon, KeyRoundIcon, ServerIcon } from "lucide-react"
import { toast } from "sonner"

import { CodeBlock } from "@/components/shared/code-block"
import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import type { EmbedSettings } from "../api"
import { embedSnippets } from "../embed-snippets"
import { useEmbed, useSaveEmbed } from "../hooks/use-assistants"
import type { Assistant } from "../types"

/** "Uygulamana göm" (docs/10, ADR-020): izin + izinli adresler + sunucu ve sayfa kodu. Yalnızca owner/admin. */
export function EmbedPanel({ assistant }: { assistant: Assistant }) {
  const q = useEmbed(assistant.id)
  return (
    <section aria-labelledby="gomme-baslik" className="flex flex-col gap-4 border-t pt-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id="gomme-baslik" className="text-base font-semibold">
          Uygulamana göm
        </h3>
        {q.data && (
          <StatusBadge tone={q.data.enabled ? "success" : "neutral"}>{q.data.enabled ? "Açık" : "Kapalı"}</StatusBadge>
        )}
      </div>
      <p className="text-[13px] text-muted-foreground">
        İK, ERP gibi kendi uygulamana sohbet penceresi olarak koy. API anahtarın tarayıcıya inmez: kendi sunucun 15
        dakikalık bir belirteç alır, pencere yalnızca izin verdiğin adreslerde açılır.
      </p>
      {q.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : (
        <EmbedForm key={q.data.allowed_origins.join(",") + q.data.enabled} assistant={assistant} data={q.data} />
      )}
    </section>
  )
}

function EmbedForm({ assistant, data }: { assistant: Assistant; data: EmbedSettings }) {
  const [enabled, setEnabled] = useState(data.enabled)
  const [origins, setOrigins] = useState(data.allowed_origins.join("\n"))
  const save = useSaveEmbed()
  const list = origins
    .split(/\s+/)
    .map((o) => o.trim())
    .filter(Boolean)
  const dirty = enabled !== data.enabled || list.join(",") !== data.allowed_origins.join(",")
  const snippets = embedSnippets({
    sessionsUrl: data.sessions_url,
    widgetUrl: data.widget_url,
    modelName: assistant.model_name,
  })

  async function onSave() {
    try {
      await save.mutateAsync({ id: assistant.id, body: { enabled, allowed_origins: list } })
      toast.success(enabled ? "Gömme açıldı." : "Gömme kapatıldı.")
    } catch {
      // hata aşağıda
    }
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-4 rounded-lg border bg-secondary/40 p-4">
        <label className="flex items-center justify-between gap-4">
          <span className="flex flex-col gap-0.5">
            <span className="text-sm font-medium">Gömmeye izin ver</span>
            <span className="text-xs text-muted-foreground">
              Kapatınca açık pencereler de bir sonraki soruda durur.
            </span>
          </span>
          <Switch checked={enabled} onCheckedChange={setEnabled} aria-label="Gömmeye izin ver" />
        </label>
        <FormField
          id="gomme-adresler"
          label="İzinli adresler"
          help="Her satıra bir adres: https://ik.firma.com ya da https://*.firma.com. En fazla 10."
          error={save.isError ? errorMessage(save.error) : undefined}
        >
          {(aria) => (
            <Textarea
              id="gomme-adresler"
              {...aria}
              rows={3}
              className="font-mono text-[13px]"
              value={origins}
              placeholder="https://ik.firma.com"
              onChange={(e) => setOrigins(e.target.value)}
            />
          )}
        </FormField>
        <Button type="button" className="self-start" disabled={!dirty || save.isPending} onClick={() => void onSave()}>
          {save.isPending ? "Kaydediliyor…" : "Gömme ayarını kaydet"}
        </Button>
      </div>

      <ol className="flex flex-col gap-4">
        <Step icon={ServerIcon} title="1. Sunucunda belirteç al">
          <Tabs defaultValue="curl" className="min-w-0">
            <TabsList>
              <TabsTrigger value="curl">curl</TabsTrigger>
              <TabsTrigger value="python">Python</TabsTrigger>
              <TabsTrigger value="node">Node.js</TabsTrigger>
            </TabsList>
            <TabsContent value="curl" className="min-w-0">
              <CodeBlock code={snippets.curl} label="Terminal" />
            </TabsContent>
            <TabsContent value="python" className="min-w-0">
              <CodeBlock code={snippets.python} label="Python" />
            </TabsContent>
            <TabsContent value="node" className="min-w-0">
              <CodeBlock code={snippets.node} label="Node.js" />
            </TabsContent>
          </Tabs>
        </Step>
        <Step icon={AppWindowIcon} title="2. Sayfana pencereyi koy">
          <Tabs defaultValue="sdk" className="min-w-0">
            <TabsList>
              <TabsTrigger value="sdk">SDK</TabsTrigger>
              <TabsTrigger value="iframe">iframe</TabsTrigger>
            </TabsList>
            <TabsContent value="sdk" className="min-w-0">
              <CodeBlock code={snippets.page} label="HTML" />
            </TabsContent>
            <TabsContent value="iframe" className="min-w-0">
              <CodeBlock code={snippets.iframe} label="HTML (iframe)" />
            </TabsContent>
          </Tabs>
        </Step>
        <li className="flex items-start gap-2 text-xs text-muted-foreground">
          <KeyRoundIcon aria-hidden className="mt-0.5 size-3.5 shrink-0" />
          Belirteç tek asistana bağlıdır ve 15 dakika geçerlidir. user_groups gönderirsen pencere yalnızca o grupların
          gördüğü koleksiyonlarda arar; göndermezsen asistana bağlı koleksiyonların hepsinde.
        </li>
      </ol>
    </div>
  )
}

function Step({ icon: Icon, title, children }: { icon: typeof ServerIcon; title: string; children: ReactNode }) {
  return (
    <li className="flex min-w-0 flex-col gap-2">
      <span className="flex items-center gap-2 text-sm font-medium">
        <Icon aria-hidden className="size-4 text-muted-foreground" /> {title}
      </span>
      {children}
    </li>
  )
}
