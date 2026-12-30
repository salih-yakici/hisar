/** Seçilen ya da bırakılan dosyaları skill formuna ekler (DYS): uygun olan girer, ötekiler adı ve nedeniyle döner. */
import { useState } from "react"
import type { UseFieldArrayReturn, UseFormReturn } from "react-hook-form"

import { k, translate } from "@/lib/i18n"
import type { TenantLimits } from "@/lib/tenant-limits/defaults"
import { freePath, pathFor, placeFile, readText, rejectTotal, rejectUnread } from "../files"
import type { SkillValues } from "../schemas"

export function useSkillFiles(
  form: UseFormReturn<SkillValues>,
  rows: UseFieldArrayReturn<SkillValues, "files">,
  limits: TenantLimits
) {
  const [rejected, setRejected] = useState<{ name: string; reason: string }[]>([])
  const [replaced, setReplaced] = useState<readonly string[]>([])
  const { isDirty, isSubmitted } = form.formState
  // Kaydedilen içerik artık "yeni" değil
  if (!isDirty && replaced.length > 0) setReplaced([])

  const current = () => form.getValues("files")
  const taken = () => new Set(current().map((f) => f.path.trim()))
  const append = (path: string, text: string, shouldFocus: boolean) => {
    setReplaced((paths) => paths.filter((p) => p !== path))
    rows.append({ path, text }, { shouldFocus })
  }
  /** `target`: Değiştir düğmesinin satırı; yolu korunur. */
  const add = async (file: File, batch: Set<string>, target?: string): Promise<string | null> => {
    const unread = rejectUnread(file, limits)
    if (unread) return unread
    const place = () => {
      const path = target ?? pathFor(file.name, new Set([...taken(), ...batch]))
      return { path, ...placeFile(path, current(), limits, batch) }
    }
    const before = place()
    if ("reason" in before) return before.reason
    const text = await readText(file)
    if (text === null) return translate(k("metin olarak okunamadı. UTF-8 olarak kaydedip yeniden seç."))
    // Okunurken form değişmiş olabilir: yer yeniden bulunur
    const at = place()
    if ("reason" in at) return at.reason
    if (target !== undefined && at.index < 0) return null
    const large = rejectTotal(text, at.index, current(), limits)
    if (large) return large
    batch.add(at.path)
    if (at.index < 0) append(at.path, text, false)
    else {
      form.setValue(`files.${at.index}.text`, text, { shouldDirty: true })
      if (isSubmitted) void form.trigger("files") // toplam boyut hatası da yenilenir
      setReplaced((paths) => [...paths, at.path])
    }
    return null
  }
  const take = async (files: File[], target?: string) => {
    const batch = new Set<string>()
    const out: { name: string; reason: string }[] = []
    for (const file of files) {
      const reason = await add(file, batch, target)
      if (reason) out.push({ name: file.name, reason })
    }
    setRejected(out)
  }
  return {
    rejected,
    isReplaced: (path: string) => replaced.includes(path.trim()),
    take,
    addBlank: () => append(freePath("references", ".md", taken()), "", true),
  }
}
