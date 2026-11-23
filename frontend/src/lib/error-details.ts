/**
 * Ayrıntıdan ileti kuran hata kodları (docs/10 kural 3): `code → (ayrıntı) => ileti | null`. null dönerse kodun düz
 * iletisi (`ERROR_MESSAGES`) kullanılır. Alan dosyaları kendi kayıtlarını katar (`errors-sandbox.ts` …).
 */
import type { ApiError } from "@/lib/api-error"

/** Ayrıntı alanını okur (`details[].field` → `issue`). */
type DetailReader = (field: string) => string | undefined

export type DetailMessage = (detail: DetailReader, error: ApiError) => string | null

export const readDetail =
  (error: ApiError): DetailReader =>
  (field) =>
    error.details.find((d) => d.field === field)?.issue
