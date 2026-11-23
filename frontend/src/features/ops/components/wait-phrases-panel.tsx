import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { WaitPhraseRow, type WaitKind } from "@/components/shared/wait-phrases/wait-phrase-row"
import { useUpdateWaitPhrase, useWaitPhrases } from "../hooks"
import type { OpsWaitPhrase } from "../types"

/** Operatör konsolu › Katalog › Bekleme ifadeleri (göç 0096): merkezi varsayılanlar; kurum kendi ifadesini girerse
 * onunki geçerli. */
export function WaitPhrasesPanel() {
  const { t } = useTranslation()
  const phrases = useWaitPhrases()
  if (phrases.isPending) return <LoadingSkeleton rows={6} />
  if (phrases.isError) return <ErrorState error={phrases.error} onRetry={() => void phrases.refetch()} />
  return (
    <div className="flex flex-col gap-3">
      <p className="max-w-prose text-sm text-muted-foreground">
        {t(
          "Asistan bir araç kullanırken yazı modunda durum satırı görünür, sesli görüşmede ara cümle söylenir. Kurumlar bunları kendi ifadeleriyle değiştirebilir; değişiklik en geç bir dakikada geçerli olur."
        )}
      </p>
      <ul className="flex flex-col divide-y rounded-md border bg-card">
        {phrases.data.map((p) => (
          <Row key={p.kind} phrase={p} />
        ))}
      </ul>
    </div>
  )
}

function Row({ phrase: p }: { phrase: OpsWaitPhrase }) {
  const update = useUpdateWaitPhrase()
  return (
    <WaitPhraseRow
      kind={p.kind as WaitKind}
      status={p.status}
      phrases={p.phrases}
      canEdit
      pending={update.isPending}
      error={update.error}
      onSave={(status, phrases, done) =>
        update.mutate({ kind: p.kind, status, phrases: phrases ?? [] }, { onSuccess: done })
      }
    />
  )
}
