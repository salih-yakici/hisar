import { MessageCircleMoreIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { WaitPhraseRow, type WaitKind } from "@/components/shared/wait-phrases/wait-phrase-row"
import { useResetWaitPhrase, useUpdateWaitPhrase, useWaitPhrases } from "../hooks/use-tenant"
import type { TenantWaitPhrase } from "../types"

/** Bekleme ifadeleri (göç 0096): asistan araç kullanırken yazı modunda durum satırı, seste ara cümle; seste bekleme,
 * sessizlik ve veda. Varsayılan merkezden gelir; kurum kendi ifadesini girebilir. Herkes görür, owner/admin değiştirir. */
export function WaitPhrasesSettings({ canEdit }: { canEdit: boolean }) {
  const { t } = useTranslation()
  const phrases = useWaitPhrases()
  return (
    <section
      aria-labelledby="wait-phrases-title"
      className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs"
    >
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <MessageCircleMoreIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="wait-phrases-title" className="text-base font-semibold">
            {t("Bekleme ifadeleri")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              "Asistan belgelerde ararken ya da bir sisteme bakarken sohbette durum satırı görünür, sesli görüşmede kısa bir ara cümle söylenir. Varsayılanları kendi ifadelerinle değiştirebilirsin."
            )}
          </p>
        </div>
      </div>
      {phrases.isPending ? (
        <LoadingSkeleton rows={4} />
      ) : phrases.isError ? (
        <ErrorState error={phrases.error} onRetry={() => void phrases.refetch()} />
      ) : (
        <ul className="flex flex-col divide-y rounded-md border">
          {phrases.data.map((p) => (
            <Row key={p.kind} phrase={p} canEdit={canEdit} />
          ))}
        </ul>
      )}
    </section>
  )
}

function Row({ phrase: p, canEdit }: { phrase: TenantWaitPhrase; canEdit: boolean }) {
  const save = useUpdateWaitPhrase()
  const reset = useResetWaitPhrase()
  return (
    <WaitPhraseRow
      kind={p.kind as WaitKind}
      status={p.status}
      phrases={p.phrases}
      fallback={{ status: p.default_status, phrases: p.default_phrases }}
      custom={p.status != null || p.phrases != null}
      canEdit={canEdit}
      pending={save.isPending || reset.isPending}
      error={save.error ?? reset.error}
      onSave={(status, phrases, done) => save.mutate({ kind: p.kind, status, phrases }, { onSuccess: done })}
      onReset={() => reset.mutate(p.kind)}
    />
  )
}
