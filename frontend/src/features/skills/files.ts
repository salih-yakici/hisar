/** Skill'in ek dosyaları (DYS): dosya adından yol, sunucuyla aynı boyut sayımı, okumadan ve okuduktan sonra denetim,
 * yönergede adı geçip ekli olmayan dosyalar. Asıl denetim sunucuda (`check_files`). */
import { formatBytes, formatNumber } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import type { TenantLimits } from "@/lib/tenant-limits/defaults"
import { FILE_EXT, PATH_PART_MAX, SKILL_MD, SKILL_MD_MESSAGE, asciiTr, bytesOf } from "./schemas"

export interface SkillFile {
  path: string
  text: string
}

const SCRIPT_EXT = /\.(py|sh|js|ts|sql)$/i
export const isScript = (path: string) => SCRIPT_EXT.test(path)

/** Sadeleştirme (NFC, satır sonu) bir metni en çok üçte bire indirir, BOM 3 bayttır: bunu aşan dosya sığamaz, okunmaz. */
const RAW_MAX_FACTOR = 3
const BOM_BYTES = 3

/** Kullanılmayan ilk `dosya-N`. */
export function freePath(folder: string, ext: string, taken: ReadonlySet<string>): string {
  let n = 1
  while (taken.has(`${folder}/dosya-${n}${ext}`)) n++
  return `${folder}/dosya-${n}${ext}`
}

/** Dosya adı → skill içindeki yol: betikler `scripts/`, ötekiler `references/`. Ad geçerli uzantı taşır. */
export function pathFor(fileName: string, taken: ReadonlySet<string>): string {
  const name = fileName.normalize("NFC")
  const dot = name.lastIndexOf(".")
  const ext = name.slice(dot).toLowerCase()
  const folder = isScript(name) ? "scripts" : "references"
  const stem = asciiTr(name.slice(0, dot))
    .replace(/[^A-Za-z0-9_.-]+/g, "-")
    .replace(/^[.-]+/, "")
    .slice(0, PATH_PART_MAX - ext.length)
  return stem ? `${folder}/${stem}${ext}` : freePath(folder, ext, taken)
}

/** Okumadan önce: tür, yönergenin kendisi, okunamayacak kadar büyük. Neden döner; uygunsa null. */
export function rejectUnread(file: File, limits: TenantLimits): string | null {
  if (!FILE_EXT.test(file.name)) return translate(k("yalnız metin dosyası eklenebilir."))
  if (SKILL_MD.test(file.name)) return translate(SKILL_MD_MESSAGE)
  if (file.size > limits.skill_total_max_bytes * RAW_MAX_FACTOR + BOM_BYTES) return tooLarge(limits)
  return null
}

const tooLarge = (limits: TenantLimits) =>
  translate(k("toplam {{max}} sınırını aşıyor."), { max: formatBytes(limits.skill_total_max_bytes) })

/** Dosyanın gideceği satır: `index` var olan satır, yoksa yeni. Neden döner: sayı doldu ya da yol bu seçimde dolu. */
export function placeFile(
  path: string,
  files: readonly SkillFile[],
  limits: TenantLimits,
  batch: ReadonlySet<string>
): { index: number } | { reason: string } {
  if (batch.has(path))
    return { reason: translate(k("bu seçimdeki başka bir dosyayla aynı yola düşüyor ({{path}})."), { path }) }
  const index = files.findIndex((f) => f.path.trim() === path)
  if (index < 0 && files.length >= limits.skill_files_max)
    return { reason: translate(k("en çok {{max}} dosya."), { max: formatNumber(limits.skill_files_max) }) }
  return { index }
}

/** Metin, `files[index]`'in yerine (−1: yeni satır) konunca toplam sığıyor mu; sığmıyorsa neden. */
export function rejectTotal(text: string, index: number, files: readonly SkillFile[], limits: TenantLimits) {
  const others = files.reduce((sum, f, i) => (i === index ? sum : sum + bytesOf(f.text)), 0)
  return others + bytesOf(text) > limits.skill_total_max_bytes ? tooLarge(limits) : null
}

/** UTF-8 metin, BOM atılır. Neden döner: dosya okunamadı (silinmiş, izin yok) ya da metin değil (kodlama, ikili). */
export async function readText(file: File): Promise<{ text: string } | { reason: string }> {
  let bytes: ArrayBuffer
  try {
    bytes = await file.arrayBuffer()
  } catch {
    return { reason: translate(k("Dosya okunamadı. Yeniden seçip dene.")) }
  }
  const notText = { reason: translate(k("metin olarak okunamadı. UTF-8 olarak kaydedip yeniden seç.")) }
  try {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes)
    return text.includes("\0") ? notText : { text }
  } catch {
    return notText
  }
}

/** `skills/<kısa ad>/` önekli ya da öneksiz yol; başka bir yolun parçası (docs/references/…) sayılmaz. */
const MENTION =
  /(?:skills\/([a-z0-9-]+)\/|(?<![\p{L}\p{N}_./-])(?:\.\/)?)((?:scripts|references)\/[\p{L}\p{N}_./-]+\.[A-Za-z0-9]+)/gu

/** Yönergede adı geçip ekli olmayan dosyalar; başka skill'in dosyası (`skills/<başka>/…`) sayılmaz. */
export function missingFiles(body: string, slug: string, files: readonly SkillFile[]): string[] {
  const have = new Set(files.map((f) => f.path.trim()))
  const named = [...body.normalize("NFC").matchAll(MENTION)]
    .filter(([, skill]) => skill === undefined || skill === slug)
    .map(([, , path]) => path)
  return [...new Set(named)].filter((path) => !have.has(path))
}
