/** Playground kontrolleri: model seçimi, yaratıcılık, "Kodu al" penceresi (asistan ve model sekmesi ortak). */
import { Link } from "@tanstack/react-router"
import { Code2Icon } from "lucide-react"
import { Trans, useTranslation } from "react-i18next"
import { ApiExampleTabs } from "@/components/shared/api-example/api-example-tabs"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { PUBLIC_API_URL } from "@/lib/config"
import { formatNumber } from "@/lib/format"
import type { PlaygroundModel } from "@/lib/models/api"
import { chatExample, type SnippetTarget } from "@/lib/api-examples/chat"
import { KEY_ENV } from "@/lib/api-examples/snippet"
import { distinctModels } from "@/lib/models/distinct"
import { useAvailableModels, useModelLabel } from "@/lib/models/hooks"

export function ModelSelect({
  id,
  value,
  onChange,
}: {
  id: string
  value: PlaygroundModel
  onChange: (m: PlaygroundModel) => void
}) {
  const { t } = useTranslation()
  const models = useAvailableModels()
  const modelLabel = useModelLabel()
  const current = models.find((m) => m.role === value)
  const help = current && t("Bağlam: {{value}} token", { value: formatNumber(current.context) })
  return (
    <FormField id={id} label={t("Model")} help={help}>
      {(aria) => (
        <NativeSelect id={id} {...aria} value={value} onChange={(e) => onChange(e.target.value as PlaygroundModel)}>
          {(models.length ? distinctModels(models, value) : [{ role: value, name: modelLabel(value) }]).map((m) => (
            <NativeSelectOption key={m.role} value={m.role}>
              {m.name}
            </NativeSelectOption>
          ))}
        </NativeSelect>
      )}
    </FormField>
  )
}
export function TemperatureRange({
  id,
  value,
  onChange,
}: {
  id: string
  value: number
  onChange: (v: number) => void
}) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="flex items-center justify-between text-sm font-medium">
        {t("Yaratıcılık (temperature)")}
        <span className="font-mono text-xs text-muted-foreground tabular-nums">{value.toFixed(1)}</span>
      </label>
      <input
        id={id}
        type="range"
        min={0}
        max={1}
        step={0.1}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-[var(--primary)]"
      />
      <div className="flex justify-between text-xs text-muted-foreground">
        <span>{t("Tutarlı")}</span>
        <span>{t("Yaratıcı")}</span>
      </div>
    </div>
  )
}
export function CodeDialog({ target, note }: { target: SnippetTarget; note?: string }) {
  const snippets = chatExample(PUBLIC_API_URL, { model: target.modelName, sources: true })
  const { t } = useTranslation()
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="outline">
          <Code2Icon aria-hidden /> {t("Kodu al")}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{t("Uygulamandan çağır")}</DialogTitle>
          <DialogDescription>
            <Trans
              i18nKey="OpenAI uyumlu API; anahtarını <link>API anahtarları</link> sayfasından oluştur ve <code>{{env}}</code> ortam değişkenine koy."
              values={{ env: KEY_ENV }}
              components={{
                link: <Link to="/api-keys" className="text-primary underline-offset-2 hover:underline" />,
                code: <span className="font-mono" />,
              }}
            />
          </DialogDescription>
        </DialogHeader>
        <ApiExampleTabs examples={snippets} />
        {note && <p className="text-xs text-muted-foreground">{note}</p>}
        <p className="text-xs text-muted-foreground">
          {t(
            "İK, ERP gibi uygulamalara iframe ya da SDK ile gömmek için asistan sayfasının son adımındaki “Uygulamana göm” bölümünü kullan."
          )}
        </p>
      </DialogContent>
    </Dialog>
  )
}
