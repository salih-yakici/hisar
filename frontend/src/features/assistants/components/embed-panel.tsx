import { useState, type ReactNode } from "react"
import { AppWindowIcon, KeyRoundIcon, ServerIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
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
import { useEmbed, useUpdateEmbed } from "../hooks/use-assistants"
import type { Assistant } from "../types"
import { writableSystems } from "@/features/assistants/write-connections"

/** İzinli adres sayısının üst sınırı (sunucu da uygular). */
const ORIGINS_MAX = 10

/** "Uygulamana göm" (docs/10, ADR-020): izin + izinli adresler + sunucu ve sayfa kodu. Yalnızca owner/admin. */
export function EmbedPanel({ assistant }: { assistant: Assistant }) {
  const q = useEmbed(assistant.id)
  const { t } = useTranslation()
  return (
    <section aria-labelledby="embed-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id="embed-title" className="text-base font-semibold">
          {t("Uygulamana göm")}
        </h3>
        {q.data && (
          <StatusBadge tone={q.data.enabled ? "success" : "neutral"}>
            {q.data.enabled ? t("Açık") : t("Kapalı")}
          </StatusBadge>
        )}
      </div>
      <p className="text-label text-muted-foreground">
        {t(
          "İK, ERP gibi kendi uygulamana sohbet penceresi olarak koy. API anahtarın tarayıcıya inmez: kendi sunucun 15 dakikalık bir belirteç alır, pencere yalnızca izin verdiğin adreslerde açılır."
        )}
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
  const [write, setWrite] = useState(data.write_enabled ?? false)
  // Ortam (ADR-047): pencere test sürümünü çalıştırabilir (test sitesinde deneme); oturum ayrıca seçebilir
  const [environment, setEnvironment] = useState<"test" | "production">(
    data.environment === "test" ? "test" : "production"
  )
  const hasTest = assistant.test_version != null
  const canWrite = writableSystems(assistant.definition).length > 0
  const [origins, setOrigins] = useState(data.allowed_origins.join("\n"))
  const save = useUpdateEmbed()
  const { t } = useTranslation()
  const list = origins
    .split(/\s+/)
    .map((o) => o.trim())
    .filter(Boolean)
  const dirty =
    enabled !== data.enabled ||
    write !== (data.write_enabled ?? false) ||
    environment !== (data.environment ?? "production") ||
    list.join(",") !== data.allowed_origins.join(",")
  const snippets = embedSnippets({
    sessionsUrl: data.sessions_url,
    widgetUrl: data.widget_url,
    modelName: assistant.model_name,
    withUser: canWrite && write,
  })

  // Hata mutasyon durumunda, aşağıda gösterilir
  function onSave() {
    save.mutate(
      { id: assistant.id, body: { enabled, allowed_origins: list, write_enabled: canWrite && write, environment } },
      { onSuccess: () => toast.success(enabled ? t("Gömme açıldı.") : t("Gömme kapatıldı.")) }
    )
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-4 rounded-lg border bg-secondary/40 p-4">
        <label className="flex items-center justify-between gap-4">
          <span className="flex flex-col gap-0.5">
            <span className="text-sm font-medium">{t("Gömmeye izin ver")}</span>
            <span className="text-xs text-muted-foreground">
              {t("Kapatınca açık pencereler de bir sonraki soruda durur.")}
            </span>
          </span>
          <Switch checked={enabled} onCheckedChange={setEnabled} aria-label={t("Gömmeye izin ver")} />
        </label>
        <FormField
          id="embed-addresses"
          label={t("İzinli adresler")}
          help={t("Her satıra bir adres: https://ik.firma.com ya da https://*.firma.com. En fazla {{max}}.", {
            max: ORIGINS_MAX,
          })}
          error={save.isError ? errorMessage(save.error) : undefined}
        >
          {(aria) => (
            <Textarea
              id="embed-addresses"
              {...aria}
              rows={3}
              className="font-mono text-label"
              value={origins}
              placeholder="https://ik.firma.com"
              onChange={(e) => setOrigins(e.target.value)}
            />
          )}
        </FormField>
        {(hasTest || environment === "test") && (
          <label className="flex flex-col gap-1.5">
            <span className="text-sm font-medium">{t("Ortam")}</span>
            <select
              className="h-9 w-fit rounded-md border bg-background px-2 text-sm"
              value={environment}
              onChange={(e) => setEnvironment(e.target.value === "test" ? "test" : "production")}
            >
              <option value="production">{t("Üretim (v{{v}})", { v: assistant.published_version ?? "—" })}</option>
              <option value="test" disabled={!hasTest}>
                {t("Test (v{{v}})", { v: assistant.test_version ?? "—" })}
              </option>
            </select>
            <span className="text-xs text-muted-foreground">
              {t(
                "Test: pencere testteki sürümü çalıştırır; test sitende dene, sonra “Üretime al”. Sunucun oturum açarken environment ile de seçebilir."
              )}
            </span>
          </label>
        )}
        {canWrite && (
          <label className="flex items-center justify-between gap-4 rounded-md border border-warning/30 bg-warning/5 p-3">
            <span className="flex flex-col gap-0.5">
              <span className="text-sm font-medium">{t("Pencerede onaylı yazmaya izin ver")}</span>
              <span className="text-xs text-muted-foreground">
                {t(
                  "Asistan pencerede kayıt açma, güncelleme gibi işlemleri önerir; ziyaretçi onay kartından onaylar. Yalnızca sunucun oturumu açarken ziyaretçinin kimliğini (user) verirse; onay ve denetimde bu kimlik görünür."
                )}
              </span>
            </span>
            <Switch checked={write} onCheckedChange={setWrite} aria-label={t("Pencerede onaylı yazmaya izin ver")} />
          </label>
        )}
        <Button type="button" className="self-start" disabled={!dirty || save.isPending} onClick={onSave}>
          {save.isPending ? t("Kaydediliyor…") : t("Gömme ayarını kaydet")}
        </Button>
      </div>

      <ol className="flex flex-col gap-4">
        <Step icon={ServerIcon} title={t("1. Sunucunda belirteç al")}>
          <Tabs defaultValue="curl" className="min-w-0">
            <TabsList>
              <TabsTrigger value="curl">curl</TabsTrigger>
              <TabsTrigger value="python">Python</TabsTrigger>
              <TabsTrigger value="node">Node.js</TabsTrigger>
            </TabsList>
            <TabsContent value="curl" className="min-w-0">
              <CodeBlock code={snippets.curl} label={t("Terminal")} />
            </TabsContent>
            <TabsContent value="python" className="min-w-0">
              <CodeBlock code={snippets.python} label="Python" />
            </TabsContent>
            <TabsContent value="node" className="min-w-0">
              <CodeBlock code={snippets.node} label="Node.js" />
            </TabsContent>
          </Tabs>
        </Step>
        <Step icon={AppWindowIcon} title={t("2. Sayfana pencereyi koy")}>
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
          {t(
            "Belirteç tek asistana bağlıdır ve 15 dakika geçerlidir. user_groups gönderirsen pencere yalnızca o grupların gördüğü koleksiyonlarda arar; göndermezsen asistana bağlı koleksiyonların hepsinde."
          )}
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
