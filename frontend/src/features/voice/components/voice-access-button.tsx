import { useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { UseGroupsDialog } from "@/components/shared/access-levels-parts"
import { Button } from "@/components/ui/button"
import { useUpdateVoiceAccess } from "@/features/voice/hooks/use-library"
import type { VoiceProfile } from "@/features/voice/types"

/** Sesin "Kullananlar"ı (YT3 K9): seslendirme, sesli asistan ve sesli görüşme aynı kuraldan. */
export function VoiceAccessButton({ voice }: { voice: VoiceProfile }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const save = useUpdateVoiceAccess()
  return (
    <>
      <Button size="sm" variant="ghost" onClick={() => setOpen(true)}>
        <span aria-hidden="true">{t("Kullananlar")}</span>
        <span className="sr-only">{t("{{name}} sesini kullananlar", { name: voice.name })}</span>
      </Button>
      <UseGroupsDialog
        open={open}
        onOpenChange={setOpen}
        title={t("“{{name}}” sesini kullananlar", { name: voice.name })}
        description={t(
          "Seçtiğin grupların dışındaki kişiler bu sesle seslendiremez; bu sesi kullanan sesli asistanla görüşemez (varsayılan sese düşülmez)."
        )}
        initial={voice.allowed_groups ?? []}
        pending={save.isPending}
        onSave={async (groups) => {
          await save.mutateAsync({ id: voice.id, groups })
          toast.success(t("“{{name}}” erişimi kaydedildi.", { name: voice.name }))
        }}
      />
    </>
  )
}
