import { useId, useState } from "react"
import { RefreshCwIcon, SparklesIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { useSuggestEvalCases } from "../hooks/use-evaluations"
import type { EvalCase } from "../types"

/**
 * Bağlı dokümanlardan aday sorular (ADR-024 › Soru önerisi). Model pasajdan soru ve cevap yazar; kullanıcı
 * seçtiklerini düzenleyiciye ekler, gözden geçirip kaydeder. Asistanın KAYITLI koleksiyonları kullanılır.
 */
export function SuggestionPanel({
  assistantId,
  existing,
  onAdd,
}: {
  assistantId: string
  existing: string[]
  onAdd: (cases: EvalCase[]) => void
}) {
  const { t } = useTranslation()
  const id = useId()
  const suggest = useSuggestEvalCases()
  const [items, setItems] = useState<EvalCase[] | null>(null)
  const [picked, setPicked] = useState<Set<number>>(new Set())

  async function run() {
    try {
      const found = await suggest.mutateAsync({ assistantId, existing })
      setItems(found)
      setPicked(new Set(found.map((_, i) => i)))
    } catch {
      // hata aşağıda
    }
  }

  function add() {
    if (!items) return
    onAdd(items.filter((_, i) => picked.has(i)))
    setItems(null)
  }

  if (!items) {
    return (
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" variant="outline" size="sm" onClick={() => void run()} disabled={suggest.isPending}>
            <SparklesIcon aria-hidden /> {suggest.isPending ? t("Dokümanlar okunuyor…") : t("Dokümanlardan soru öner")}
          </Button>
          {suggest.isPending && (
            <span role="status" className="text-xs text-muted-foreground">
              {t("Yarım dakika kadar sürebilir.")}
            </span>
          )}
        </div>
        {suggest.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(suggest.error)}
          </p>
        )}
      </div>
    )
  }

  return (
    <section aria-labelledby={`${id}-h`} className="flex flex-col gap-3 rounded-lg border bg-secondary/40 p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-col gap-0.5">
          <h4 id={`${id}-h`} className="text-sm font-semibold">
            {t("Önerilen sorular ({{count}})", { count: items.length })}
          </h4>
          <p className="text-xs text-muted-foreground">
            {t("Model dokümanlarından yazdı; cevapları kontrol et, eklediklerini istediğin gibi düzenleyebilirsin.")}
          </p>
        </div>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={t("Önerileri kapat")}
          onClick={() => setItems(null)}
        >
          <XIcon aria-hidden />
        </Button>
      </div>
      <ul className="flex flex-col divide-y rounded-md border bg-card">
        {items.map((c, i) => (
          <li key={i}>
            <label htmlFor={`${id}-${i}`} className="flex cursor-pointer items-start gap-3 px-3 py-2.5">
              <input
                id={`${id}-${i}`}
                type="checkbox"
                className="mt-0.5 size-4 shrink-0 accent-[var(--primary)]"
                checked={picked.has(i)}
                onChange={(e) =>
                  setPicked((cur) => {
                    const next = new Set(cur)
                    if (e.target.checked) next.add(i)
                    else next.delete(i)
                    return next
                  })
                }
              />
              <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="text-sm font-medium break-words">{c.question}</span>
                <span className="text-sm break-words text-muted-foreground">{c.expected}</span>
                {c.source && <span className="text-xs break-words text-muted-foreground">{c.source}</span>}
              </span>
            </label>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" onClick={add} disabled={picked.size === 0}>
          {t("Seçilenleri ekle ({{count}})", { count: picked.size })}
        </Button>
        <Button type="button" variant="ghost" size="sm" onClick={() => void run()} disabled={suggest.isPending}>
          <RefreshCwIcon aria-hidden /> {suggest.isPending ? t("Dokümanlar okunuyor…") : t("Başka öner")}
        </Button>
        {suggest.isError && (
          <span role="alert" className="text-xs text-destructive">
            {errorMessage(suggest.error)}
          </span>
        )}
      </div>
    </section>
  )
}
