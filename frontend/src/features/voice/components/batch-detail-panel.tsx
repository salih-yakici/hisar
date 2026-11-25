import { useNavigate } from "@tanstack/react-router"
import { DownloadIcon, PlayIcon, UploadIcon } from "lucide-react"
import { useId, useMemo, useRef, useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { NativeSelect } from "@/components/ui/native-select"
import { formatDateTime } from "@/lib/format"
import { errorMessage, messageForCode } from "@/lib/errors"
import { batchCsvUrl } from "@/features/voice/api"
import {
  useAddBatchFile,
  useBatch,
  useCancelBatch,
  useDeleteBatch,
  useStartBatch,
} from "@/features/voice/hooks/use-batches"
import type { BatchDetail, Sentiment } from "@/features/voice/types"
import { BatchItems } from "@/features/voice/components/batch-items"
import { BatchProgress, BatchStatusBadge, SENTIMENT } from "@/features/voice/components/batch-status-parts"
import { pathsVoiceCallsGetParametersQuerySentimentAnyOf0Values } from "@/lib/api-types.gen"
import { nonNullValues } from "@/lib/enum-map"
import { InlineError } from "@/components/shared/inline-error"
import { oneOf } from "@/lib/lookup"

const OPEN = ["waiting_window", "queued", "running"]

export interface BatchFilter {
  sentiment?: Sentiment
  topic?: string
}

/** Toplu işin sayfası (SES S5): taslakta kayıt ekleme ve başlatma; işlenirken ilerleme (5 sn'de bir yenilenir);
 * bitince kayıtların sonucu, duygu / konu süzgeci (adreste), CSV. */
export function BatchDetailPanel({
  batchId,
  isAdmin,
  filter,
  onFilter,
}: {
  batchId: string
  isAdmin: boolean
  filter: BatchFilter
  onFilter: (next: BatchFilter) => void
}) {
  const batch = useBatch(batchId)
  if (batch.isPending) return <LoadingSkeleton rows={6} />
  if (batch.isError) return <ErrorState error={batch.error} onRetry={() => void batch.refetch()} />
  return <Loaded batch={batch.data} isAdmin={isAdmin} filter={filter} onFilter={onFilter} />
}

function Loaded({
  batch: b,
  isAdmin,
  filter,
  onFilter,
}: {
  batch: BatchDetail
  isAdmin: boolean
  filter: BatchFilter
  onFilter: (next: BatchFilter) => void
}) {
  const { t } = useTranslation()
  const canManage = b.mine || isAdmin
  const topics = useMemo(() => [...new Set(b.items.flatMap((i) => i.topics))].sort(), [b.items])
  const shown = b.items.filter(
    (i) => (!filter.sentiment || i.sentiment === filter.sentiment) && (!filter.topic || i.topics.includes(filter.topic))
  )
  const processed = b.done + b.failed
  return (
    <div className="flex flex-col gap-5">
      <section className="flex flex-col gap-3 rounded-xl border border-t-4 border-t-voice bg-card p-5">
        <p className="flex flex-wrap items-center gap-2">
          <BatchStatusBadge status={b.status} />
          <span className="text-sm text-muted-foreground">
            {[b.created_by, formatDateTime(b.created_at)].join(" · ")}
          </span>
        </p>
        {b.status === "waiting_window" && b.not_before && (
          <p className="text-sm">
            {t("Gece penceresinde, {{date}} tarihinde başlayacak.", { date: formatDateTime(b.not_before) })}
          </p>
        )}
        {b.status === "failed" && b.error_code && (
          <InlineError>{t("İş durdu: {{reason}}", { reason: messageForCode(b.error_code) })}</InlineError>
        )}
        {b.questions.length > 0 && (
          <p className="text-sm text-muted-foreground">{t("Sorular: {{list}}", { list: b.questions.join(" · ") })}</p>
        )}
        {b.status !== "draft" && <BatchProgress batch={b} />}
        <Actions batch={b} canManage={canManage} processed={processed} />
      </section>

      {b.status === "draft" && canManage && <Uploader batch={b} />}

      {processed > 0 && (
        <div className="flex flex-wrap items-end gap-3">
          <FilterSelect
            label={t("Duygu")}
            value={filter.sentiment ?? ""}
            onChange={(v) =>
              onFilter({
                ...filter,
                sentiment: oneOf(nonNullValues(pathsVoiceCallsGetParametersQuerySentimentAnyOf0Values), v)
                  ? v
                  : undefined,
              })
            }
            options={nonNullValues(pathsVoiceCallsGetParametersQuerySentimentAnyOf0Values).map((s) => [
              s,
              t(SENTIMENT[s][0]),
            ])}
          />
          {topics.length > 0 && (
            <FilterSelect
              label={t("Konu")}
              value={filter.topic ?? ""}
              onChange={(v) => onFilter({ ...filter, topic: v || undefined })}
              options={topics.map((topic) => [topic, topic])}
            />
          )}
          <p className="text-sm text-muted-foreground tabular-nums">
            {t("{{shown}} / {{total}} kayıt", { shown: shown.length, total: b.items.length })}
          </p>
        </div>
      )}
      {b.items.length > 0 &&
        (shown.length > 0 ? (
          <BatchItems batchId={b.id} items={shown} />
        ) : (
          <p className="text-sm text-muted-foreground">{t("Süzgece uyan kayıt yok; süzgeci değiştir.")}</p>
        ))}
    </div>
  )
}

function Actions({ batch: b, canManage, processed }: { batch: BatchDetail; canManage: boolean; processed: number }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [confirm, setConfirm] = useState(false)
  const start = useStartBatch()
  const cancel = useCancelBatch()
  const remove = useDeleteBatch()
  const fail = (err: unknown) => toast.error(errorMessage(err))
  return (
    <div className="flex flex-wrap items-center gap-2">
      {b.status === "draft" && canManage && (
        <Button
          disabled={b.files === 0 || start.isPending}
          className="bg-voice text-voice-foreground hover:bg-voice/90"
          onClick={() => start.mutate(b.id, { onError: fail })}
        >
          <PlayIcon aria-hidden />
          {b.night ? t("Gece işlenmek üzere başlat") : t("Başlat")}
        </Button>
      )}
      {processed > 0 && (
        <Button asChild variant="outline" size="sm">
          <a href={batchCsvUrl(b.id)} download>
            <DownloadIcon aria-hidden />
            {t("CSV indir")}
          </a>
        </Button>
      )}
      {canManage && OPEN.includes(b.status) && (
        <Button
          size="sm"
          variant="ghost"
          disabled={cancel.isPending}
          onClick={() => cancel.mutate(b.id, { onError: fail })}
        >
          {t("İptal et")}
        </Button>
      )}
      {canManage && !OPEN.includes(b.status) && !confirm && (
        <Button size="sm" variant="ghost" className="text-destructive" onClick={() => setConfirm(true)}>
          {t("Sil")}
        </Button>
      )}
      {confirm && (
        <span
          role="group"
          aria-label={t("Onay")}
          className="flex flex-wrap items-center gap-2 rounded-md bg-muted p-2 text-sm"
        >
          {t("Kayıtlar, transkriptler ve analizler silinsin mi? Geri alınamaz.")}
          <Button
            size="sm"
            variant="destructive"
            disabled={remove.isPending}
            onClick={() =>
              remove.mutate(b.id, {
                onSuccess: () => void navigate({ to: "/voice/batches" }),
                onError: fail,
              })
            }
          >
            {t("Sil")}
          </Button>
          <Button size="sm" variant="ghost" autoFocus onClick={() => setConfirm(false)}>
            {t("Vazgeç")}
          </Button>
        </span>
      )}
    </div>
  )
}

/** Kayıtlar tek tek yüklenir (büyük tek istek yok); yükleme sırasında ekran kilitlenmez. */
function Uploader({ batch: b }: { batch: BatchDetail }) {
  const { t } = useTranslation()
  const input = useRef<HTMLInputElement>(null)
  const add = useAddBatchFile()
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null)
  const upload = async (files: File[]) => {
    setProgress({ done: 0, total: files.length })
    for (const [n, file] of files.entries()) {
      try {
        await add.mutateAsync({ id: b.id, file })
      } catch (err) {
        toast.error(t("{{name}}: {{reason}}", { name: file.name, reason: errorMessage(err) }))
      }
      setProgress({ done: n + 1, total: files.length })
    }
    setProgress(null)
  }
  return (
    <section className="flex flex-col items-start gap-3 rounded-xl border border-dashed p-5">
      <p className="text-sm text-muted-foreground">
        {t("Kayıtları ekle (WAV, MP3, M4A, FLAC, OGG). Hepsini ekleyince Başlat'a bas.")}
      </p>
      <Button variant="outline" disabled={progress != null} onClick={() => input.current?.click()}>
        <UploadIcon aria-hidden />
        {t("Kayıt ekle")}
      </Button>
      <input
        ref={input}
        type="file"
        multiple
        accept="audio/*,.wav,.mp3,.m4a,.flac,.ogg,.webm"
        className="sr-only"
        aria-label={t("Eklenecek ses kayıtları")}
        onChange={(e) => {
          const files = [...(e.target.files ?? [])]
          e.target.value = ""
          if (files.length) void upload(files)
        }}
      />
      <p aria-live="polite" className="text-sm tabular-nums">
        {progress
          ? t("{{done}} / {{total}} kayıt yükleniyor…", progress)
          : t("{{count}} kayıt eklendi.", { count: b.files })}
      </p>
    </section>
  )
}

function FilterSelect({
  label,
  value,
  onChange,
  options,
}: {
  label: string
  value: string
  onChange: (v: string) => void
  options: [string, string][]
}) {
  const { t } = useTranslation()
  const id = useId()
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <NativeSelect id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">{t("Tümü")}</option>
        {options.map(([v, l]) => (
          <option key={v} value={v}>
            {l}
          </option>
        ))}
      </NativeSelect>
    </div>
  )
}
