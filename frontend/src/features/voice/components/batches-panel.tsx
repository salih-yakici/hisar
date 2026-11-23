import { Link, useNavigate } from "@tanstack/react-router"
import { PlusIcon } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { formatDateTime } from "@/lib/format"
import { useBatches, useCreateBatch } from "../hooks/use-batches"
import { BatchFormView } from "@/features/voice/components/batch-form-view"
import { BatchProgress, BatchStatusBadge } from "@/features/voice/components/batch-status-parts"

/** Toplu işler (SES S5): liste, ilerleme; yeni iş formu. İşlenen iş varken liste kendiliğinden yenilenir. */
export function BatchesPanel() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [creating, setCreating] = useState(false)
  const batches = useBatches()
  const create = useCreateBatch()

  if (batches.isPending) return <LoadingSkeleton rows={4} />
  if (batches.isError) return <ErrorState error={batches.error} onRetry={() => void batches.refetch()} />
  const form = creating ? (
    <BatchFormView
      pending={create.isPending}
      error={create.error}
      onCancel={() => setCreating(false)}
      onSubmit={(body) =>
        create.mutate(body, {
          onSuccess: (batch) => void navigate({ to: "/voice/batches/$batchId", params: { batchId: batch.id } }),
        })
      }
    />
  ) : null

  if (batches.data.length === 0)
    return (
      form ?? (
        <EmptyState
          art="toplu-transkripsiyon"
          description={t(
            "Çağrı merkezi ya da toplantı kayıtlarını toplu yükle; her kayıt yazıya dökülür, özeti, duygusu ve konuları çıkarılır, sorduğun soruların cevabı bulunur."
          )}
          action={
            <Button onClick={() => setCreating(true)} className="bg-voice text-voice-foreground hover:bg-voice/90">
              <PlusIcon aria-hidden />
              {t("İlk toplu işini oluştur")}
            </Button>
          }
        />
      )
    )

  return (
    <div className="flex flex-col gap-4">
      {form ?? (
        <Button
          onClick={() => setCreating(true)}
          className="self-start bg-voice text-voice-foreground hover:bg-voice/90"
        >
          <PlusIcon aria-hidden />
          {t("Yeni toplu iş")}
        </Button>
      )}
      <ul className="flex flex-col gap-3">
        {batches.data.map((b) => (
          <li key={b.id}>
            <Link
              to="/voice/batches/$batchId"
              params={{ batchId: b.id }}
              className="flex flex-col gap-2 rounded-xl border bg-card p-4 transition-colors hover:border-voice/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none sm:p-5"
            >
              <span className="flex flex-wrap items-center gap-2">
                <span className="font-medium break-words">{b.name}</span>
                <BatchStatusBadge status={b.status} />
              </span>
              <span className="text-sm text-muted-foreground">
                {[b.created_by, formatDateTime(b.created_at), b.night ? t("gece işlenir") : null]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
              {b.status !== "draft" && b.files > 0 && <BatchProgress batch={b} />}
              {b.status === "draft" && (
                <span className="text-sm">{t("{{count}} kayıt eklendi; başlatılmadı.", { count: b.files })}</span>
              )}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}
