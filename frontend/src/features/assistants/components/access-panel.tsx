import { useState } from "react"
import { UsersIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { AccessLevelsFields, sameGroups } from "@/components/shared/access-levels"
import { SidePanel } from "@/components/shared/side-panel"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { errorMessage } from "@/lib/errors"
import type { AccessLevels } from "@/lib/groups"
import { useSetAssistantAccess } from "../hooks/use-assistants"
import type { Assistant } from "../types"

/** Kademe grupları sunucudan yalnızca erişimi değiştirebilene döner (YT3: `studio.assistants.manage`). */
export const canChangeAccess = (a: Assistant) => a.view_groups != null

const levelsOf = (a: Assistant): AccessLevels => ({
  allowed: a.allowed_groups ?? [],
  view: a.view_groups ?? [],
  edit: a.edit_groups ?? [],
  delete: a.delete_groups ?? [],
})

/**
 * Asistan › Erişim (AY, YT3 K1): "Kullananlar / Görenler / Düzenleyenler / Silebilenler". Tanımın parçası değil:
 * yayın beklemeden, taslak ve yayına birlikte geçerli. Kullananlar boşsa kurumdaki herkes kullanır.
 */
export function AccessButton({ assistant }: { assistant: Assistant }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)}>
        <UsersIcon aria-hidden /> {t("Erişim")}
      </Button>
      <SidePanel open={open} onOpenChange={setOpen}>
        {open && <AccessForm assistant={assistant} onDone={() => setOpen(false)} />}
      </SidePanel>
    </>
  )
}

function AccessForm({ assistant, onDone }: { assistant: Assistant; onDone: () => void }) {
  const { t } = useTranslation()
  const save = useSetAssistantAccess()
  const initial = levelsOf(assistant)
  const [levels, setLevels] = useState<AccessLevels>(initial)
  const dirty = (Object.keys(initial) as (keyof AccessLevels)[]).some((key) => !sameGroups(levels[key], initial[key]))
  const submit = async () => {
    try {
      await save.mutateAsync({ id: assistant.id, levels })
    } catch {
      return
    }
    toast.success(t("“{{name}}” erişimi kaydedildi; hemen geçerli.", { name: assistant.name }))
    onDone()
  }
  return (
    <div className="flex flex-col gap-5">
      <DialogHeader>
        <DialogTitle className="break-words">{t("“{{name}}” erişimi", { name: assistant.name })}</DialogTitle>
        <DialogDescription>
          {t(
            "Gruplara kademe ver. Yayın beklemeden geçerli olur; gruba açık asistan API anahtarıyla çağrılamaz, gömülü pencerede imzalı oturumun grubu bakılır."
          )}
        </DialogDescription>
      </DialogHeader>
      <AccessLevelsFields kind="assistant" value={levels} onChange={setLevels} disabled={save.isPending} />
      {levels.allowed.length === 0 && (
        <p className="rounded-lg border bg-muted/40 px-3 py-2 text-[13px] text-muted-foreground">
          {t(
            "Kullananlar boş: kurumdaki herkes sohbet eder. Görenler ve düzenleyenler yine yalnızca seçtiğin gruplar."
          )}
        </p>
      )}
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
      <DialogFooter>
        <Button type="button" onClick={() => void submit()} disabled={!dirty || save.isPending}>
          {save.isPending ? t("Kaydediliyor…") : t("Erişimi kaydet")}
        </Button>
      </DialogFooter>
    </div>
  )
}
