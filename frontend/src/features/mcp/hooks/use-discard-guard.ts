/** Panelde yarım form: kapatma ya da geri dönme, yazılan silinecekse önce sorar; temiz formda hemen olur. */
import { useCallback, useEffect, useRef, useState } from "react"

export type ReportDirty = (dirty: boolean) => void

/** `onDirty` formlara verilir (`useReportDirty`), `leave` ayrılma eylemini sarar; soru `DiscardDialog`'da. */
export function useDiscardGuard() {
  const dirty = useRef(false)
  const pending = useRef<(() => void) | null>(null)
  const [asking, setAsking] = useState(false)
  const onDirty = useCallback<ReportDirty>((value) => {
    dirty.current = value
  }, [])
  const leave = (action: () => void) => {
    if (!dirty.current) return action()
    pending.current = action
    setAsking(true)
  }
  return { onDirty, leave, asking, setAsking, proceed: () => pending.current?.() }
}

/** Formun kirli olduğunu panele bildirir; form kalkınca temizdir. */
export function useReportDirty(dirty: boolean, onDirty: ReportDirty | undefined) {
  useEffect(() => {
    onDirty?.(dirty)
    return () => onDirty?.(false)
  }, [dirty, onDirty])
}
