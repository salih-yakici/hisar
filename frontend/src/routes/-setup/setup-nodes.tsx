import type { CSSProperties } from "react"
import { CheckIcon, FileTextIcon, IdCardIcon, ImageIcon, MessageSquareTextIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { k } from "@/lib/i18n"

const STEPS = [
  { label: k("Kimlik"), icon: IdCardIcon },
  { label: k("Üslup"), icon: MessageSquareTextIcon },
  { label: k("Görünüm"), icon: ImageIcon },
  { label: k("Belgeler"), icon: FileTextIcon },
]
const QUARTER = 360 / STEPS.length

/** Adımlar kürenin yörüngesinde: bulunulan adım sağa döner, tamamlanan işaretlenir; ad verilince hepsine geçilebilir.
 * Dar ekranda yörünge yok (adım çubukları başlıkta). */
export function SetupNodes({
  step,
  done,
  locked,
  onStep,
}: {
  step: number
  done: number[]
  /** Kaydedilirken adım değişmez */
  locked: boolean
  onStep: (step: number) => void
}) {
  const { t } = useTranslation()
  const turn: CSSProperties & Record<"--setup-turn", string> = {
    "--setup-turn": `${-QUARTER * Math.min(step, STEPS.length - 1)}deg`,
  }
  return (
    <div className="setup-orbit" style={turn}>
      <div aria-hidden className="setup-ring" />
      <ol aria-label={t("Kurulum adımları")}>
        {STEPS.map(({ label: key, icon: Icon }, n) => {
          const label = t(key, { context: "step" })
          const at: CSSProperties & Record<"--setup-at", string> = { "--setup-at": `${n * QUARTER}deg` }
          const finished = done.includes(n)
          return (
            <li
              key={key}
              className="setup-node"
              style={at}
              data-state={n === step ? "on" : finished ? "done" : undefined}
            >
              <button
                type="button"
                aria-label={finished ? t("{{step}} (tamamlandı)", { step: label }) : label}
                aria-current={n === step ? "step" : undefined}
                disabled={locked || !(finished || n <= step || done.includes(0))}
                onClick={() => onStep(n)}
              >
                {finished && n !== step ? <CheckIcon aria-hidden /> : <Icon aria-hidden />}
              </button>
              <small aria-hidden>{label}</small>
            </li>
          )
        })}
      </ol>
    </div>
  )
}
