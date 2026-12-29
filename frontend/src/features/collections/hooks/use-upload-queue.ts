import { useState } from "react"
import { useTranslation } from "react-i18next"

import { errorMessage, messageForCode } from "@/lib/errors"
import { isAcceptedFile } from "../schemas"
import { useUploadDocument } from "./use-collections"

export interface UploadItem {
  key: string
  name: string
  progress: number
  state: "waiting" | "uploading" | "done" | "unchanged" | "error"
  message?: string
}

/** Başarılı satır bu kadar sonra kalkar */
const DONE_VISIBLE_MS = 4000

/**
 * Doküman yükleme sırası: dosyalar SIRAYLA yüklenir (sunucu tek eşzamanlı indeksleme yapar; paralel yükleme yalnızca
 * saatlik sınırı hızlı tüketir), her dosyanın durumu satırında. `collection`: kimlik ya da kimliği dosya seçilince
 * bulan / açan işlev (ilk kurulum); bulunamazsa hata bekleyen satırlara yazılır.
 */
export function useUploadQueue(collection: string | (() => Promise<string>)) {
  const upload = useUploadDocument()
  const { t } = useTranslation()
  const [items, setItems] = useState<UploadItem[]>([])
  const busy = items.some((i) => i.state === "waiting" || i.state === "uploading")

  const patch = (key: string, change: Partial<UploadItem>) =>
    setItems((list) => list.map((i) => (i.key === key ? { ...i, ...change } : i)))

  /** Yüklenemeyen dosya sayısını döner */
  async function start(files: File[]): Promise<number> {
    if (!files.length) return 0
    const batch: UploadItem[] = files.map((f, n) => ({
      key: `${Date.now()}-${n}-${f.name}`,
      name: f.name,
      progress: 0,
      state: isAcceptedFile(f.name) ? "waiting" : "error",
      message: isAcceptedFile(f.name) ? undefined : messageForCode("unsupported_document_type"),
    }))
    setItems((list) => [...batch, ...list.filter((i) => i.state !== "done" && i.state !== "unchanged")])
    let failed = batch.filter((i) => i.state === "error").length
    for (const [n, file] of files.entries()) {
      const item = batch[n]
      if (item.state === "error") continue
      patch(item.key, { state: "uploading" })
      try {
        const result = await upload.mutateAsync({
          collectionId: typeof collection === "string" ? collection : await collection(),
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
        failed++
        patch(item.key, { state: "error", message: errorMessage(error) })
      }
    }
    return failed
  }

  return { items, busy, start }
}
