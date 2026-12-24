import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { errorMessage } from "@/lib/errors"
import { useForgetAll, useMemory, useMemorySettings, useUpdateMemorySettings } from "../hooks"
import { MemoryNotes } from "./memory-notes"

/** Belleğim (AM5, KVKK): kullanıcı asistanların onun için kaydettiği notları görür, düzeltir, siler, kapatır.
 * `generalChatAllowed`: kurum genel sohbette kişisel belleğe izin veriyor (GY); o zaman "Genel sohbette hatırla"
 * anahtarı da görünür (kişi başına, varsayılan kapalı). Her yazım yalnızca değişen alanı gönderir, öbürü korunur. */
export function MyMemory({ generalChatAllowed = false }: { generalChatAllowed?: boolean }) {
  const { t } = useTranslation()
  const notes = useMemory(null)
  const settings = useMemorySettings()
  const save = useUpdateMemorySettings()
  const clear = useForgetAll()
  const off = settings.data?.off ?? false
  const update = async (body: { off: boolean; general_chat?: boolean }) => {
    try {
      await save.mutateAsync(body)
    } catch (e) {
      toast.error(errorMessage(e))
    }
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
          onCheckedChange={(on) => void update({ off: !on })}
        />
        {t("Asistanlar benim için not tutabilir")}
      </label>
      {generalChatAllowed && (
        <div className="flex flex-col gap-1">
          <label className="flex w-fit items-center gap-3 text-sm">
            <Switch
              checked={settings.data?.general_chat ?? false}
              disabled={!settings.data || off || save.isPending}
              onCheckedChange={(on) => void update({ off, general_chat: on })}
            />
            {t("Genel sohbette hatırla")}
          </label>
          <p className="max-w-3xl text-label text-muted-foreground">
            {off
              ? t("Önce asistanların not tutmasını aç; kapalıyken genel asistan da hatırlamaz.")
              : t(
                  "Açarsan Sohbet ekranındaki genel asistan da tercihlerini not alır ve sonraki sohbetlerde kullanır. Kapalı başlar."
                )}
          </p>
        </div>
      )}
      <MemoryNotes
        assistantId={null}
        emptyText={t("Bellek açık bir asistana kalıcı bir tercihini söylediğinde burada görünür.")}
      />
      {(notes.data?.length ?? 0) > 0 && (
        <ConfirmDialog
          title={t("Bütün notlar silinsin mi?")}
          description={t("Bu işlem geri alınamaz. Yedeklerdeki kopyalar yedek süresi dolunca gider.")}
          confirmLabel={t("Tümünü sil")}
          pendingLabel={t("Siliniyor…")}
          destructive={false}
          mutation={clear}
          onConfirm={(close) =>
            clear.mutate(undefined, {
              onSuccess: () => {
                close()
                toast.success(t("Bütün notlar silindi."))
              },
            })
          }
          trigger={
            <Button variant="outline" className="w-fit">
              {t("Tümünü sil")}
            </Button>
          }
        />
      )}
    </section>
  )
}
