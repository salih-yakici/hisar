import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { errorMessage } from "@/lib/errors"
import { useForgetAll, useMemory, useMemorySettings, useSaveMemorySettings } from "../hooks"
import { MemoryNotes } from "./memory-notes"

/** Belleğim (AM5, KVKK): kullanıcı asistanların onun için kaydettiği notları görür, düzeltir, siler, kapatır. */
export function MyMemory() {
  const { t } = useTranslation()
  const notes = useMemory(null)
  const settings = useMemorySettings()
  const save = useSaveMemorySettings()
  const clear = useForgetAll()
  const toggle = async (on: boolean) => {
    try {
      await save.mutateAsync(!on)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  const removeAll = async () => {
    try {
      await clear.mutateAsync()
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("Bütün notlar silindi."))
  }
  return (
    <section aria-labelledby="my-memory-title" className="flex flex-col gap-4">
      <div>
        <h2 id="my-memory-title" className="text-lg font-semibold">
          {t("Belleğim")}
        </h2>
        <p className="max-w-3xl text-sm text-muted-foreground">
          {t(
            "Bellek açık asistanların sonraki sohbetlerde hatırlamak için senin hakkında kaydettiği notlar. Yalnızca sen görürsün; kapatırsan yeni not yazılmaz, var olanlar da kullanılmaz."
          )}
        </p>
      </div>
      <label className="flex w-fit items-center gap-3 text-sm">
        <Switch
          checked={settings.data ? !settings.data.off : false}
          disabled={!settings.data || save.isPending}
          onCheckedChange={(on) => void toggle(on)}
        />
        {t("Asistanlar benim için not tutabilir")}
      </label>
      <MemoryNotes
        assistantId={null}
        emptyText={t("Bellek açık bir asistana kalıcı bir tercihini söylediğinde burada görünür.")}
      />
      {(notes.data?.length ?? 0) > 0 && (
        <AlertDialog>
          <AlertDialogTrigger asChild>
            <Button variant="outline" className="w-fit">
              {t("Tümünü sil")}
            </Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>{t("Bütün notlar silinsin mi?")}</AlertDialogTitle>
              <AlertDialogDescription>
                {t("Bu işlem geri alınamaz. Yedeklerdeki kopyalar yedek süresi dolunca gider.")}
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>{t("Vazgeç")}</AlertDialogCancel>
              <AlertDialogAction onClick={() => void removeAll()}>{t("Tümünü sil")}</AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      )}
    </section>
  )
}
