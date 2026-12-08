import { Link } from "@tanstack/react-router"
import { ExternalLinkIcon } from "lucide-react"
import { useId, useState } from "react"
import { useTranslation } from "react-i18next"

import { ApiExampleTabs } from "@/components/shared/api-example/api-example-tabs"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { k } from "@/lib/i18n"
import { useApiServices } from "@/lib/models/hooks"
import type { ApiService, ServiceId } from "@/lib/models/services"

/** Seçimin sırası ve adı (MH, Ne değişir 3); bilgi tabanı burada "Doküman arama". */
const USAGE_ORDER: readonly ServiceId[] = ["chat", "assistant", "knowledge", "embedding", "speech", "transcription"]
const USAGE_LABEL: Partial<Record<ServiceId, string>> = { knowledge: k("Doküman arama") }

/** Anahtar oluşturulunca "Ne için kullanacaksın?": seçilen hizmetin tek örneği; anahtar örneğe yazılmaz. */
export function KeyUsage() {
  const { t } = useTranslation()
  const catalog = useApiServices()
  if (catalog.status === "pending") return <LoadingSkeleton rows={2} />
  if (catalog.status === "error")
    return (
      <p className="text-label text-muted-foreground">{t("Örnekler şu an yüklenemedi; Modeller sayfasına bak.")}</p>
    )
  const services = USAGE_ORDER.flatMap((id) => catalog.services.filter((s) => s.id === id))
  if (services.length === 0) return null
  return <UsagePicker services={services} />
}

function UsagePicker({ services }: { services: ApiService[] }) {
  const { t } = useTranslation()
  const groupId = useId()
  const [selected, setSelected] = useState<ServiceId>(services[0]?.id ?? "chat")
  const service = services.find((s) => s.id === selected) ?? services[0]
  const model = service?.models[0]
  if (!service || !model) return null
  const label = (s: ApiService) => {
    const custom = USAGE_LABEL[s.id]
    return custom ? t(custom) : s.title
  }
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-col gap-2">
        <span id={groupId} className="text-sm font-medium">
          {t("Ne için kullanacaksın?")}
        </span>
        <RadioGroup
          aria-labelledby={groupId}
          value={selected}
          onValueChange={(v) => setSelected(services.find((s) => s.id === v)?.id ?? selected)}
          className="flex flex-wrap gap-x-4 gap-y-2"
        >
          {services.map((s) => (
            <div key={s.id} className="flex min-h-6 items-center gap-2">
              <RadioGroupItem id={`${groupId}-${s.id}`} value={s.id} />
              <Label htmlFor={`${groupId}-${s.id}`} className="text-sm font-normal">
                {label(s)}
              </Label>
            </div>
          ))}
        </RadioGroup>
      </div>
      <p className="text-label">
        <span className="font-mono" translate="no">
          {model.name}
        </span>
        <span className="text-muted-foreground"> — {service.use}</span>
      </p>
      <ApiExampleTabs examples={model.example(false)} />
      <p className="text-label">
        <Link
          to="/models"
          search={{ model: service.id }}
          target="_blank"
          rel="noopener"
          className="inline-flex items-center gap-1 font-medium text-primary underline-offset-4 hover:underline"
        >
          {t("Tüm modeller")}
          <ExternalLinkIcon aria-hidden className="size-3.5" />
          <span className="sr-only">{t("(yeni sekmede açılır)")}</span>
        </Link>
        <span className="ml-2 text-xs text-muted-foreground" aria-hidden>
          {t("yeni sekmede açılır")}
        </span>
      </p>
    </div>
  )
}
