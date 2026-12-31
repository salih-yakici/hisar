/** Kayıt hatasında hatalı alana götürme (TPD): başka adımdaysa o adım açılır, açık adımdaysa alan odaklanır. */
import { useEffect, useRef, useState } from "react"
import type { UseFormReturn } from "react-hook-form"

import type { WizardValues } from "@/features/assistants/schemas"
import { WIZARD_STEPS } from "@/features/assistants/wizard-steps"

type Options = {
  form: UseFormReturn<WizardValues>
  step: number
  onStep: (index: number) => void
  /** Kayıt sürüyor: alanlar kapalı, odak alamaz */
  pending: boolean
}

export function useErrorFocus({ form, step, onStep, pending }: Options) {
  const fieldsRef = useRef<HTMLFieldSetElement>(null)
  const [requests, setRequests] = useState(0)

  // Sunucu hatası geldiğinde alanlar hâlâ kapalıdır; odak, açıldıkları çizimden sonra verilir. Alanın kendisi
  // işaretlenemiyorsa (çoklu seçim bölümleri) hatalı bölümün başlığı odaklanır.
  useEffect(() => {
    if (requests === 0 || pending) return
    const area = fieldsRef.current
    const target =
      area?.querySelector<HTMLElement>('[aria-invalid="true"]') ?? area?.querySelector<HTMLElement>("[data-invalid]")
    target?.focus()
  }, [requests, pending])

  /** Hatalı ilk adımı açar; hata zaten açık adımdaysa adres değişmez (sayfa başa sarmasın) ve `true` döner. */
  function openErrorStep(): boolean {
    const first = WIZARD_STEPS.findIndex((s) => s.fields.some((f) => form.getFieldState(f).invalid))
    if (first >= 0 && first !== step) onStep(first)
    return first === step
  }

  /** Sunucunun alana yazdığı hata. İstemci doğrulamasında odağı form kütüphanesi verir. */
  function showServerError() {
    if (openErrorStep()) setRequests((n) => n + 1)
  }

  return { fieldsRef, openErrorStep, showServerError }
}
