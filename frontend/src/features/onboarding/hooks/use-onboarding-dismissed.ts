import { useCallback, useState } from "react"

import { readLocal, STORAGE_KEYS, writeLocal } from "@/lib/storage"

/**
 * "Kılavuzu gizle" bu tarayıcıya özgü bir kolaylıktır, ilerleme değildir (ilerleme veriden).
 * Depolama yoksa (gizli pencere, engelli) kılavuz her girişte görünür; ekran bozulmaz.
 */
export function useOnboardingDismissed(tenantId: string) {
  const key = `${STORAGE_KEYS.onboardingDismissed}.${tenantId}`
  const [dismissed, setDismissed] = useState(() => readLocal(key) === "1")
  const dismiss = useCallback(() => {
    setDismissed(true)
    writeLocal(key, "1")
  }, [key])
  return { dismissed, dismiss }
}
