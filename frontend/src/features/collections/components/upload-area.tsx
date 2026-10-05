import { useId, useRef, useState } from "react"
import { UploadIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { errorMessage, messageForCode } from "@/lib/errors"
import { k } from "@/lib/i18n"
import { useUploadDocument } from "../hooks/use-collections"
import { ACCEPT_ATTRIBUTE, isAcceptedFile } from "../schemas"

interface Item {
  key: string
  name: string
  progress: number
  state: "waiting" | "uploading" | "done" | "unchanged" | "error"
  message?: string
}

/**
 * Sürükle-bırak + dosya seç (docs/10). Dosyalar SIRAYLA yüklenir (sunucu tek eşzamanlı indeksleme
 * yapar; paralel yükleme yalnızca saatlik sınırı hızlı tüketir). Yükleme bitince işleme durumu
 * doküman listesinde canlı izlenir; bu alan ekranı kilitlemez.
 */
export function UploadArea({ collectionId }: { collectionId: string }) {
  const upload = useUploadDocument()
  const { t } = useTranslation()
  const inputRef = useRef<HTMLInputElement>(null)
  const hintId = useId()
  const [dragging, setDragging] = useState(false)
  const [items, setItems] = useState<Item[]>([])
  const busy = items.some((i) => i.state === "waiting" || i.state === "uploading")

  const patch = (key: string, change: Partial<Item>) =>
    setItems((list) => list.map((i) => (i.key === key ? { ...i, ...change } : i)))

  async function start(files: File[]) {
    if (!files.length) return
    const batch: Item[] = files.map((f, n) => ({
      key: `${Date.now()}-${n}-${f.name}`,
      name: f.name,
      progress: 0,
      state: isAcceptedFile(f.name) ? "waiting" : "error",
      message: isAcceptedFile(f.name) ? undefined : messageForCode("unsupported_document_type"),
    }))
    setItems((list) => [...batch, ...list.filter((i) => i.state !== "done" && i.state !== "unchanged")])
    for (const [n, file] of files.entries()) {
      const item = batch[n]
      if (item.state === "error") continue
      patch(item.key, { state: "uploading" })
      try {
        const result = await upload.mutateAsync({
          collectionId,
          file,
          onProgress: (progress) => patch(item.key, { progress }),
        })
        patch(item.key, {
          state: result.unchanged ? "unchanged" : "done",
          progress: 1,
          message: result.unchanged
            ? t("İçerik aynı; yeniden işlenmedi.")
            : result.replaced
              ? t("Yeni sürüm yüklendi.")
              : undefined,
        })
        // İşleme durumu doküman listesinde; başarılı satır birkaç saniye sonra kalkar (hatalar kalır)
        window.setTimeout(() => setItems((list) => list.filter((i) => i.key !== item.key)), DONE_VISIBLE_MS)
      } catch (error) {
        patch(item.key, { state: "error", message: errorMessage(error) })
      }
    }
  }

  return (
    <section aria-label={t("Doküman yükle")} className="flex flex-col gap-3">
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          void start([...e.dataTransfer.files])
        }}
        className={cn(
          "flex flex-col items-center gap-3 rounded-lg border border-dashed bg-card px-6 py-8 text-center transition-[border-color,background-color] duration-[120ms]",
          dragging && "border-primary bg-accent-soft"
        )}
      >
        <UploadIcon aria-hidden className="size-5 text-muted-foreground" />
        <p id={hintId} className="max-w-prose text-muted-foreground">
          {t(
            "Dosyaları buraya sürükle ya da seç. PDF, DOCX, XLSX, PPTX, HTML, MD, TXT. Aynı adlı dosya yeni sürüm olur."
          )}
        </p>
        <Button type="button" variant="outline" onClick={() => inputRef.current?.click()} aria-describedby={hintId}>
          {t("Dosya seç")}
        </Button>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={ACCEPT_ATTRIBUTE}
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={(e) => {
            void start([...(e.target.files ?? [])])
            e.target.value = ""
          }}
        />
      </div>
      {items.length > 0 && (
        <ul aria-live="polite" aria-busy={busy} className="flex flex-col gap-2">
          {items.map((i) => (
            <li key={i.key} className="flex flex-col gap-1 rounded-md border bg-card px-3 py-2">
              <div className="flex min-w-0 items-center justify-between gap-3 text-[13px]">
                <span className="min-w-0 truncate">{i.name}</span>
                <span className={i.state === "error" ? "shrink-0 text-destructive" : "shrink-0 text-muted-foreground"}>
                  {t(LABEL[i.state])}
                </span>
              </div>
              {i.state === "uploading" && (
                <Progress
                  value={Math.round(i.progress * 100)}
                  aria-label={t("{{name}} yükleniyor", { name: i.name })}
                />
              )}
              {i.message && (
                <span className={i.state === "error" ? "text-xs text-destructive" : "text-xs text-muted-foreground"}>
                  {i.message}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

const DONE_VISIBLE_MS = 4000

const LABEL: Record<Item["state"], string> = {
  waiting: k("Bekliyor"),
  uploading: k("Yükleniyor…"),
  done: k("Yüklendi"),
  unchanged: k("Değişmedi"),
  error: k("Yüklenemedi"),
}
