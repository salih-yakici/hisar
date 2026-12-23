import { PencilIcon, PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { promptPreview } from "@/components/shared/chat/add-menu"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { formatNumber } from "@/lib/format"
import type { ProjectPrompt } from "../api"

const ROW_BUTTON = "size-11 shrink-0 text-muted-foreground sm:size-8"

/** Proje sayfasında "Hazır prompt'lar" (PPY maketi): seç, ekle, düzenle, sil; dört durum. Sınır dolunca Ekle pasif ve
 * nedeni yazılı. Veri çekmez; diyaloglar çağıranda. */
export function PromptsCard({
  prompts,
  error,
  onRetry,
  max,
  onPick,
  onAdd,
  onEdit,
  onDelete,
}: {
  /** Yüklenene kadar yok */
  prompts: ProjectPrompt[] | undefined
  error: unknown
  onRetry: () => void
  /** Kurumun `project_prompts_max` kısıtı; 0 → eklenemez, var olanlar kalır */
  max: number
  /** Metin yazma alanına (gönderilmez) */
  onPick: (body: string) => void
  onAdd: () => void
  onEdit: (p: ProjectPrompt) => void
  onDelete: (p: ProjectPrompt) => void
}) {
  const { t } = useTranslation()
  const full = !!prompts && prompts.length >= max
  return (
    <section
      aria-labelledby="project-prompts-title"
      className="flex min-w-0 flex-col gap-2.5 rounded-xl border bg-card p-4 text-left"
    >
      <div className="flex items-center gap-2">
        <h3 id="project-prompts-title" className="flex-1 text-card-title font-semibold">
          {t("Hazır prompt'lar")}
        </h3>
        <Button variant="outline" size="sm" aria-label={t("Prompt ekle")} disabled={!prompts || full} onClick={onAdd}>
          <PlusIcon aria-hidden /> {t("Ekle")}
        </Button>
      </div>
      {prompts ? (
        prompts.length > 0 ? (
          <ul className="-mx-2 flex flex-col">
            {prompts.map((p) => (
              <li key={p.id} className="flex items-center">
                <button
                  type="button"
                  onClick={() => onPick(p.body)}
                  className="flex min-h-11 min-w-0 flex-1 flex-col justify-center rounded-md px-2 py-1 text-left outline-none hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <span className="w-full truncate text-label font-medium">{p.name}</span>
                  <span className="w-full truncate text-xs text-muted-foreground">{promptPreview(p.body)}</span>
                </button>
                <Button
                  variant="ghost"
                  size="icon"
                  className={ROW_BUTTON}
                  aria-label={t("“{{name}}” prompt'unu düzenle", { name: p.name })}
                  onClick={() => onEdit(p)}
                >
                  <PencilIcon aria-hidden />
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  className={ROW_BUTTON}
                  aria-label={t("“{{name}}” prompt'unu sil", { name: p.name })}
                  onClick={() => onDelete(p)}
                >
                  <Trash2Icon aria-hidden />
                </Button>
              </li>
            ))}
          </ul>
        ) : (
          max > 0 && (
            <p className="text-label text-muted-foreground">
              {t("Hazır prompt yok. Sık sorduğun bir isteği adıyla kaydet; seçince yazma kutusuna gelsin.")}
            </p>
          )
        )
      ) : error ? (
        <ErrorState error={error} onRetry={onRetry} />
      ) : (
        <LoadingSkeleton rows={2} />
      )}
      {full && (
        <p role="status" className="rounded-md border border-warning/30 bg-warning/10 px-2.5 py-1.5 text-xs">
          {max > 0
            ? t(
                "Hazır prompt sınırı doldu ({{n}} / {{max}}). Yenisi için kullanmadığın birini sil; sınırı kurum yöneticin belirler.",
                { n: formatNumber(prompts.length), max: formatNumber(max) }
              )
            : t("Kurumunda yeni hazır prompt eklemek kapalı. Bunu kurum yöneticin belirler.")}
        </p>
      )}
      {!!prompts?.length && (
        <p className="border-t pt-2.5 text-xs text-muted-foreground">
          {t("Seçince metin yazma kutusuna gelir; düzenleyip gönderirsin.")}
        </p>
      )}
    </section>
  )
}
