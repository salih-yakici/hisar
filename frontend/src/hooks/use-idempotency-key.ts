import { useState } from "react"

import { ApiError } from "@/lib/api-error"

/** Sunucu isteği kesin reddetti: kayıt yok. Cevap gelmediyse (ağ, 5xx, 408), sınıra takıldıysa (429) ya da ilk istek
 * sürüyorsa iş yapılmış olabilir. */
const refused = (error: unknown) =>
  error instanceof ApiError &&
  error.status >= 400 &&
  error.status < 500 &&
  error.status !== 408 &&
  error.status !== 429 &&
  error.code !== "idempotency_in_progress"

/** Formun `Idempotency-Key`'i (docs/03): form açık kaldıkça aynı, böylece cevapsız kalan isteğin tekrarı ikinci kayıt
 * açmaz. Yalnızca kesin redde yenilenir; düzeltilen gövde yeni istektir. */
export function useIdempotencyKey() {
  const [key, setKey] = useState(() => crypto.randomUUID())
  const renew = () => {
    const next = crypto.randomUUID()
    setKey(next)
    return next
  }
  return { key, renew, afterError: (error: unknown) => void (refused(error) && renew()) }
}
