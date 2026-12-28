import { useEffect, useState } from "react"
import { CoinsIcon, RefreshCwIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { dateFormat } from "@/lib/format"
import { useEmbed, useEmbedPreview } from "../hooks/use-assistants"
import { codeOnline, useDelegateDefinitions } from "../hooks/use-delegate-definitions"
import type { Assistant } from "../types"
import { oneOf } from "@/lib/lookup"
import { writableSystems } from "@/features/assistants/write-connections"

const THEMES = ["light", "dark"] as const
type Theme = (typeof THEMES)[number]

/**
 * Gömülü pencere önizlemesi: müşterinin sitesinde görünecek pencerenin aynısı, örnek bir sayfanın içinde.
 * Gerçek pencere (aynı sayfa, aynı sohbet) 10 dakikalık bir oturumla açılır; yalnızca portalda çerçevelenir ve
 * gömme kapalıyken de çalışır. Sorular kurumun harcamasına yazılır.
 */
export function EmbedPreview({ assistant }: { assistant: Assistant }) {
  const { t } = useTranslation()
  const preview = useEmbedPreview()
  const settings = useEmbed(assistant.id)
  const origin = settings.data?.allowed_origins[0]
  const definitions = [assistant.definition, ...useDelegateDefinitions(assistant.definition.delegates)]
  const [theme, setTheme] = useState<Theme>("light")
  const open = preview.mutate
  useEffect(() => {
    open(assistant.id)
  }, [assistant.id, open])
  const host = origin ? origin.replace(/^https?:\/\//, "").replace("*.", "") : "uygulaman.firma.com"
  const until = preview.data
    ? dateFormat({ hour: "2-digit", minute: "2-digit" }).format(new Date(preview.data.expires_at))
    : null
  return (
    <section aria-labelledby="preview-title" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-col">
          <h4 id="preview-title" className="text-sm font-semibold">
            {t("Önizleme")}
          </h4>
          <p className="text-xs text-muted-foreground">
            {until
              ? t(
                  "Müşterinin göreceği pencerenin aynısı; deneyebilirsin. Oturum saat {{until}} itibarıyla sona erer.",
                  { until }
                )
              : t("Müşterinin göreceği pencerenin aynısı; deneyebilirsin.")}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Tabs
            value={theme}
            onValueChange={(v) => {
              if (oneOf(THEMES, v)) setTheme(v)
            }}
          >
            <TabsList aria-label={t("Tema")}>
              <TabsTrigger value="light">{t("Açık")}</TabsTrigger>
              <TabsTrigger value="dark">{t("Koyu")}</TabsTrigger>
            </TabsList>
          </Tabs>
          <Button
            type="button"
            variant="outline"
            size="icon"
            aria-label={t("Önizlemeyi yenile")}
            disabled={preview.isPending}
            onClick={() => open(assistant.id)}
          >
            <RefreshCwIcon aria-hidden />
          </Button>
        </div>
      </div>
      <p
        role="note"
        className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning/10 px-3 py-2 text-label"
      >
        <CoinsIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
        {t(
          "Önizleme kaydedilmiş taslağı gerçek modelle çalıştırır (yayındaki sürümü değil): sorular kurumunun harcamasına yazılır."
        )}
      </p>
      {writableSystems(assistant.definition).length > 0 && (
        <p role="note" className="rounded-md border px-3 py-2 text-label text-muted-foreground">
          {t(
            "Kuru çalıştırma: önizlemede yazma işlemleri (kayıt açma, güncelleme) gerçek sisteme gitmez; asistan ne yapacağını gösterir. Gerçek işlem Sohbet ekranında, kullanıcı onayıyla yapılır."
          )}
        </p>
      )}
      {definitions.some(codeOnline) && (
        <p role="note" className="rounded-md border px-3 py-2 text-label text-muted-foreground">
          {t(
            "Önizlemede kod internete çıkmaz; internetten veri isteyen cevaplar eksik kalabilir. İnternetle denemek için asistanı test ortamına yayınla."
          )}
        </p>
      )}
      {/* Örnek müşteri sayfası: pencere sağ altta, gerçek yerleşimine benzer */}
      <div className="overflow-hidden rounded-xl border bg-muted/40 shadow-xs">
        <div className="flex items-center gap-2 border-b bg-card px-3 py-2" aria-hidden>
          <span className="size-2.5 rounded-full bg-destructive/60" />
          <span className="size-2.5 rounded-full bg-warning/60" />
          <span className="size-2.5 rounded-full bg-success/60" />
          <span className="ml-2 truncate rounded-md bg-muted px-2 py-0.5 font-mono text-2xs text-muted-foreground">
            https://{host}
          </span>
        </div>
        <div className="relative flex min-h-[600px] gap-4 p-4">
          <div className="hidden flex-1 flex-col gap-3 md:flex" aria-hidden>
            <span className="h-6 w-1/3 rounded bg-muted" />
            <span className="h-3 w-3/4 rounded bg-muted" />
            <span className="h-3 w-2/3 rounded bg-muted" />
            <span className="mt-4 h-24 w-full rounded-lg bg-muted" />
            <span className="h-3 w-1/2 rounded bg-muted" />
          </div>
          <div className="flex w-full justify-end md:w-[380px] md:shrink-0">
            {preview.isError ? (
              <ErrorState error={preview.error} onRetry={() => open(assistant.id)} />
            ) : !preview.data ? (
              <Skeleton className="h-[560px] w-full rounded-xl" />
            ) : (
              <iframe
                key={`${preview.data.frame_url}-${theme}`}
                title={t("{{name}} pencere önizlemesi", { name: assistant.name })}
                src={`${preview.data.frame_url}&theme=${theme}`}
                className="h-[560px] w-full rounded-xl border bg-card shadow-lg"
                sandbox="allow-scripts allow-same-origin allow-forms"
                referrerPolicy="no-referrer"
              />
            )}
          </div>
        </div>
      </div>
    </section>
  )
}
