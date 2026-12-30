/** Seçilen ya da bırakılan dosyaları skill formuna ekler (DYS): uygun olan girer, ötekiler adı ve nedeniyle döner. */
import { useEffect, useRef, useState } from "react"
import type { UseFieldArrayReturn, UseFormReturn } from "react-hook-form"

import type { TenantLimits } from "@/lib/tenant-limits/defaults"
import { freePath, pathFor, placeFile, readText, rejectTotal, rejectUnread } from "../files"
import type { SkillValues } from "../schemas"

export function useSkillFiles(
  form: UseFormReturn<SkillValues>,
  rows: UseFieldArrayReturn<SkillValues, "files">,
  limits: TenantLimits
) {
  const [rejected, setRejected] = useState<{ name: string; reason: string }[]>([])
  /** İçeriği değişen satırların kimliği (`field.id`); aynı yolu iki satır taşıyabilir. */
  const [replaced, setReplaced] = useState<readonly string[]>([])
  // Dosya okunurken satırlar değişebilir: kimlik, okuma bitince güncel listede aranır
  const fields = useRef(rows.fields)
  useEffect(() => {
    fields.current = rows.fields
  }, [rows.fields])
  const { isDirty, isSubmitted } = form.formState
  // Kaydedilen içerik artık "yeni" değil
  if (!isDirty && replaced.length > 0) setReplaced([])

  const current = () => form.getValues("files")
  const taken = () => new Set(current().map((f) => f.path.trim()))
  /** `target`: Değiştir düğmesinin satır kimliği; satırın yolu korunur. */
  const add = async (file: File, batch: Set<string>, target?: string): Promise<string | null> => {
    const unread = rejectUnread(file, limits)
    if (unread) return unread
    const place = () => {
      if (target !== undefined) return { index: fields.current.findIndex((f) => f.id === target) }
      const path = pathFor(file.name, new Set([...taken(), ...batch]))
      return { path, ...placeFile(path, current(), limits, batch) }
    }
    const before = place()
    if ("reason" in before) return before.reason
    const read = await readText(file)
    if ("reason" in read) return read.reason
    const { text } = read
    // Okunurken form değişmiş olabilir: yer yeniden bulunur
    const at = place()
    if ("reason" in at) return at.reason
    if (!("path" in at) && at.index < 0) return null // satır kaldırıldı
    const large = rejectTotal(text, at.index, current(), limits)
    if (large) return large
    if ("path" in at) batch.add(at.path)
    if ("path" in at && at.index < 0) rows.append({ path: at.path, text }, { shouldFocus: false })
    else {
      form.setValue(`files.${at.index}.text`, text, { shouldDirty: true })
      if (isSubmitted) void form.trigger("files") // toplam boyut hatası da yenilenir
      setReplaced((ids) => [...ids, fields.current[at.index].id])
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
    isReplaced: (id: string) => replaced.includes(id),
    take,
    addBlank: () => rows.append({ path: freePath("references", ".md", taken()), text: "" }),
  }
}
