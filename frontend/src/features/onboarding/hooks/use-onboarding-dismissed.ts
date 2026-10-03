import { useCallback, useState } from "react"

/**
 * "Kılavuzu gizle" bu tarayıcıya özgü bir kolaylıktır, ilerleme değildir (ilerleme veriden).
 * Depolama yoksa (gizli pencere, engelli) kılavuz her girişte görünür; ekran bozulmaz.
 */
const keyFor = (tenantId: string) => `hisar:onboarding-gizli:${tenantId}`

function read(key: string) {
  try {
    return window.localStorage.getItem(key) === "1"
  } catch {
    return false
  }
}

export function useOnboardingDismissed(tenantId: string) {
  const key = keyFor(tenantId)
  const [dismissed, setDismissed] = useState(() => read(key))
  const dismiss = useCallback(() => {
    setDismissed(true)
    try {
      window.localStorage.setItem(key, "1")
    } catch {
      /* yalnızca bu oturum için gizli kalır */
    }
  }, [key])
  return { dismissed, dismiss }
}
