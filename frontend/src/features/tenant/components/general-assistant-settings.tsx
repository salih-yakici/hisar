import { useId, useState } from "react"
import { MessageSquareIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { cn } from "cn"
import { useGeneralAssistant, useSaveGeneralAssistant } from "../hooks/use-tenant"
import type { GeneralAssistant } from "../types"

const INSTRUCTIONS_MAX = 4000

/**
 * Yerleşik genel asistan (ADR-037): Sohbet ekranındaki dokümansız asistan. Kurum yöneticisi kapatabilir ve kurum
 * talimatı ekler; talimat platformun temel talimatının ardına eklenir, güvenlik kurallarının yerine geçmez.
 */
export function GeneralAssistantSettings() {
  const settings = useGeneralAssistant()
  if (settings.isPending) return <LoadingSkeleton rows={2} />
  if (settings.isError) return <ErrorState error={settings.error} onRetry={() => void settings.refetch()} />
  return <GeneralAssistantForm key={settings.data.changed_at ?? "varsayilan"} data={settings.data} />
}

function GeneralAssistantForm({ data }: { data: GeneralAssistant }) {
  const { t } = useTranslation()
  const save = useSaveGeneralAssistant()
  const [enabled, setEnabled] = useState(data.enabled)
  const [instructions, setInstructions] = useState(data.instructions)
  const textId = useId()
  const dirty = enabled !== data.enabled || instructions.trim() !== data.instructions

  async function onSave() {
    try {
      await save.mutateAsync({ enabled, instructions: instructions.trim() })
      toast.success(enabled ? t("Genel asistan ayarı kaydedildi.") : t("Genel asistan kapatıldı."))
    } catch {
      // hata aşağıda
    }
  }

  return (
    <section
      aria-labelledby="general-assistant-baslik"
      className={cn("flex flex-col gap-4 rounded-xl border p-5 shadow-xs", enabled ? "bg-card" : "bg-muted/40")}
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <MessageSquareIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="general-assistant-baslik" className="text-base font-semibold">
            {t("Genel asistan")} <span className="text-xs font-normal text-muted-foreground">{t("yerleşik")}</span>
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              "Sohbet ekranında çalışanlarına yazma, özetleme ve genel sorularda yardım eder. Dokümanlarına erişmez; kuruma özgü sorularda bilmediğini söyler."
            )}
          </p>
          {data.changed_at && (
            <p className="text-xs text-muted-foreground">
              {t("Son değişiklik: {{date}}", { date: formatDateTime(data.changed_at) })}
            </p>
          )}
        </div>
        <label className="flex items-center gap-3 text-sm font-medium">
          <Switch checked={enabled} onCheckedChange={setEnabled} aria-label={t("Genel asistan")} />
          {enabled ? t("Açık") : t("Kapalı")}
        </label>
      </div>

      <div className="flex flex-col gap-1.5">
        <Label htmlFor={textId}>{t("Genel asistana talimat (isteğe bağlı)")}</Label>
        <Textarea
          id={textId}
          rows={3}
          maxLength={INSTRUCTIONS_MAX}
          value={instructions}
          disabled={!enabled}
          onChange={(e) => setInstructions(e.target.value)}
          placeholder={t("ör. Resmi bir dil kullan; müşteri adı ve fiyat bilgisi isteme.")}
        />
        <p className="text-xs text-muted-foreground">
          {t("Platformun temel kurallarına eklenir, onların yerine geçmez.")}
        </p>
      </div>

      {(dirty || save.isError) && (
        <div className="flex flex-wrap items-center justify-end gap-3">
          {save.isError && (
            <p role="alert" className="min-w-0 flex-1 text-sm text-destructive">
              {errorMessage(save.error)}
            </p>
          )}
          <Button
            type="button"
            variant="ghost"
            disabled={save.isPending}
            onClick={() => {
              setEnabled(data.enabled)
              setInstructions(data.instructions)
            }}
          >
            {t("Vazgeç")}
          </Button>
          <Button type="button" disabled={save.isPending || !dirty} onClick={() => void onSave()}>
            {save.isPending ? t("Kaydediliyor…") : t("Kaydet")}
          </Button>
        </div>
      )}
    </section>
  )
}
