import { useId, useState } from "react"
import { Building2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { useAgentSettings, useSaveAgentSettings } from "../hooks/use-tenant"
import type { AgentSettings } from "../types"

const INSTRUCTIONS_MAX = 4000

/**
 * Kurum talimatı (docs/19 §3.1): kurumun BÜTÜN asistanlarına uygulanır (dil, hitap, üslup). Katmanlı talimatta
 * platform kurallarından sonra, asistanın görevinden önce gelir; platform kurallarıyla çelişirse onlar geçerli.
 */
export function AgentInstructionsSettings() {
  const settings = useAgentSettings()
  if (settings.isPending) return <LoadingSkeleton rows={2} />
  if (settings.isError) return <ErrorState error={settings.error} onRetry={() => void settings.refetch()} />
  return <AgentInstructionsForm key={settings.data.changed_at ?? "varsayilan"} data={settings.data} />
}

function AgentInstructionsForm({ data }: { data: AgentSettings }) {
  const { t } = useTranslation()
  const save = useSaveAgentSettings()
  const [instructions, setInstructions] = useState(data.instructions)
  const textId = useId()
  const helpId = useId()
  const dirty = instructions.trim() !== data.instructions

  async function onSave() {
    try {
      await save.mutateAsync(instructions.trim())
      toast.success(t("Kurum talimatı kaydedildi; bütün asistanlarına uygulanır."))
    } catch {
      // hata aşağıda
    }
  }

  return (
    <section
      aria-labelledby="org-instructions-title"
      className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs"
    >
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Building2Icon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="org-instructions-title" className="text-base font-semibold">
            {t("Kurum talimatı")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              "Kurumunun bütün asistanlarına uygulanır: dil, hitap, üslup gibi ortak kurallar. Her asistanın kendi talimatından önce gelir."
            )}
          </p>
          {data.changed_at && (
            <p className="text-xs text-muted-foreground">
              {t("Son değişiklik: {{date}}", { date: formatDateTime(data.changed_at) })}
            </p>
          )}
        </div>
      </div>

      <div className="flex flex-col gap-1.5">
        <Label htmlFor={textId}>{t("Talimat")}</Label>
        <Textarea
          id={textId}
          rows={3}
          maxLength={INSTRUCTIONS_MAX}
          value={instructions}
          aria-describedby={helpId}
          onChange={(e) => setInstructions(e.target.value)}
          placeholder={t("ör. Resmi bir dil kullan, “siz” diye hitap et; kişisel veri isteme.")}
        />
        <p id={helpId} className="text-xs text-muted-foreground">
          {t("Platformun temel kurallarıyla çelişirse temel kurallar geçerlidir.")}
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
            onClick={() => setInstructions(data.instructions)}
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
