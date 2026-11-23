/** Görev belleği (OT O4): görevin koşular arası kaydettiği kısa notlar; görevi gören herkes okur, siler. Boşsa
 * bölüm görünmez. */
import { Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { useForgetMemory, useTaskMemory } from "@/features/tasks/hooks"

export function TaskMemorySection({ taskId }: { taskId: string }) {
  const { t } = useTranslation()
  const memory = useTaskMemory(taskId)
  const forget = useForgetMemory()
  if (!memory.data?.length) return null
  const remove = async (key: string) => {
    try {
      await forget.mutateAsync({ id: taskId, key })
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("Not silindi."))
  }
  return (
    <section aria-labelledby="task-memory" className="flex flex-col gap-3">
      <h2 id="task-memory" className="text-base font-semibold">
        {t("Görev belleği")}
      </h2>
      <ul className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Görev belleği")}>
        {memory.data.map((m) => (
          <li key={m.key} className="flex items-start gap-3 p-3 text-sm">
            <div className="flex min-w-0 flex-1 flex-col gap-0.5">
              <span className="font-mono break-all" translate="no">
                {m.key}
              </span>
              <span className="break-words text-muted-foreground">{m.note}</span>
              <span className="text-xs text-muted-foreground">{formatDateTime(m.updated_at)}</span>
            </div>
            <Button
              size="sm"
              variant="ghost"
              disabled={forget.isPending}
              onClick={() => void remove(m.key)}
              aria-label={t("{{key}} notunu sil", { key: m.key })}
            >
              <Trash2Icon aria-hidden />
            </Button>
          </li>
        ))}
      </ul>
    </section>
  )
}
