import { useState } from "react"

import { ApiError } from "@/lib/api-error"

/** Düzenlenen satır biri yazarken değişti (409 `project_conflict`, PPY Kabul 6). */
const isConflict = (error: unknown) => error instanceof ApiError && error.code === "project_conflict"

/** Dokunulmamış alan güncel değeri alır, kişinin değiştirdiği durur: ötekinin değişikliği sessizce ezilmez. */
export const keepMine = <T>(mine: T, base: T, latest: T) => (mine === base ? latest : mine)

/**
 * Sürüm kilidi ve çakışma (PPY Kabul 6): `base` düzenlemenin dayandığı satır (sürümü kayıtta gider; arka plan
 * yenilemesi değiştirmez). Çakışmada güncel satır okunur ve yeni `base` olur, böylece yeniden Kaydet tek adımdır;
 * yazılanlar `merge` ile korunur. `toggle` güncel hâl ile kişinin yazdığı arasında geçer, metin kaybolmaz.
 */
export function useEditConflict<Row, Draft>({
  row,
  load,
  toDraft,
  merge,
  onDraft,
}: {
  row: Row
  /** Güncel satır (önbellekten değil sunucudan) */
  load: () => Promise<Row>
  toDraft: (row: Row) => Draft
  merge: (mine: Draft, base: Draft, latest: Draft) => Draft
  /** Düzenlenen değerleri değiştirir */
  onDraft: (draft: Draft) => void
}) {
  const [base, setBase] = useState(row)
  // `other`: ekranda olmayan hâl; `latest`: ekranda güncel hâl mi
  const [conflict, setConflict] = useState<{ other: Draft; latest: boolean } | null>(null)
  /** Çakışmaysa güncel satırı alır ve `true` döner; satır okunamazsa okuma hatasını atar. */
  const resolve = async (error: unknown, mine: Draft) => {
    if (!isConflict(error)) return false
    const latest = await load()
    onDraft(merge(mine, toDraft(base), toDraft(latest)))
    setBase(latest)
    setConflict({ other: toDraft(latest), latest: false })
    return true
  }
  const toggle = (shown: Draft) => {
    if (!conflict) return
    onDraft(conflict.other)
    setConflict({ other: shown, latest: !conflict.latest })
  }
  return { base, conflict, resolve, toggle }
}
