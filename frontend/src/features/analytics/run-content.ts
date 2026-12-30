/** Koşu ayrıntısının içeriği → adım satırı (KAY Aşama 2): ne yaptı ve sonucu. Metin sunucudan maskeli ve kısaltılmış gelir;
 * düz metin çizilir (`StepRows`). */
import { isCode, mainInputs } from "@/components/shared/chat/step-view"
import type { StepView } from "@/components/shared/step-rows"
import { translate } from "@/lib/i18n"
import type { RunContent } from "./types"

type ContentStep = RunContent["steps"][number]
/** Çağrı kimliği (`c1`, iç adımda `c1/w1`) → içerik */
export type ContentById = ReadonlyMap<string, ContentStep>

export const contentById = (content?: RunContent): ContentById => new Map(content?.steps.map((s) => [s.id, s]))

const textOf = ({ text, state }: NonNullable<ContentStep["output"]>) =>
  state === "dropped" ? translate("kısaltılamadı") : state === "cut" ? `${text}…` : text
const lines = (texts: ContentStep["files"]) => texts?.map(textOf).join("\n") || undefined

function inputsOf(inputs: ContentStep["inputs"], tool: string): string | undefined {
  const names = mainInputs(tool)
  if (names.length === 0) return inputs?.map((i) => `${i.name}: ${textOf(i)}`).join("\n") || undefined
  const main = inputs?.find((i) => names.includes(i.name))
  return main && textOf(main)
}

/** Aracın girdisi ve sonucu; içerik yoksa boş. */
export function contentView(step: ContentStep | undefined, tool: string): Pick<StepView, "what" | "result"> {
  if (!step) return {}
  const what = inputsOf(step.inputs, tool)
  const found = lines(step.titles)
  const output = step.output ?? step.message
  return {
    ...(what && { what: { text: what, code: isCode(tool) } }),
    ...(found
      ? { result: { label: translate("Bulunanlar"), text: found } }
      : output && { result: { label: translate("Sonuç"), text: textOf(output) } }),
  }
}

/** Üretilen dosyaların adı ("Dosya üretti" satırında). */
export function filesWhat(step: ContentStep | undefined): Pick<StepView, "what"> {
  const text = lines(step?.files ?? null)
  return text ? { what: { text } } : {}
}
