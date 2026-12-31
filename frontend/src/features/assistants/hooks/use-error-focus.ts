/** Doğrulama ya da kayıt hatasında hatalı alana götürme (TPD): alanın adımı açılır, alan (ya da hatası) odaklanır.
 * Formun tek odak sahibi budur (`shouldFocusError: false`): kütüphane yalnız kayıtlı girdiyi odaklayabilir, seçim
 * listelerinin (araç, alt asistan, koleksiyon) hatasını atlar. */
import { useEffect, useRef, useState } from "react"
import type { UseFormReturn } from "react-hook-form"

import type { WizardValues } from "@/features/assistants/schemas"
import { WIZARD_STEPS } from "@/features/assistants/wizard-steps"

/** `keepScroll`: sayfa başa sarmaz (hatalı alana gidiliyor, yerini odak belirler). */
export type OnStep = (index: number, options?: { keepScroll?: boolean }) => void

type Options = {
  form: UseFormReturn<WizardValues>
  step: number
  onStep: OnStep
  /** Kayıt sürüyor: alanlar kapalı, odak alamaz */
  pending: boolean
}

const INVALID_FIELD = '[aria-invalid="true"]'

/** Görünen ilk hata: girdinin kendisi; girdisi işaretlenemeyen seçimde `data-invalid` taşıyan ileti ya da bölüm
 * başlığı. Bölüm açıksa başlığı yerine içindeki hatalı girdi. */
function firstError(area: HTMLElement): HTMLElement | undefined {
  const shown = (root: HTMLElement, selector: string) =>
    [...root.querySelectorAll<HTMLElement>(selector)].find((el) => !el.closest("[hidden]"))
  const first = shown(area, `${INVALID_FIELD}, [data-invalid]`)
  const section = first?.closest("section")
  return (section && shown(section, INVALID_FIELD)) ?? first
}

export function useErrorFocus({ form, step, onStep, pending }: Options) {
  const fieldsRef = useRef<HTMLFieldSetElement>(null)
  // Kayıt sürerken adım değişebilir: karşılaştırma hatanın geldiği andaki adımla
  const stepRef = useRef(step)
  const [target, setTarget] = useState<{ step: number } | null>(null)
  const handled = useRef(target)

  useEffect(() => {
    stepRef.current = step
  }, [step])

  // Odak, hatalı adım çizilip alanlar açıldıktan sonra verilir
  useEffect(() => {
    if (!target || handled.current === target || pending || step !== target.step) return
    handled.current = target
    const el = fieldsRef.current && firstError(fieldsRef.current)
    // Tarayıcının odak kaydırması metin kutusunda imleci esas alır, yapışık şerit payını (`scroll-mt`) saymaz
    el?.focus({ preventScroll: true })
    el?.scrollIntoView?.({ block: "nearest" })
  }, [target, pending, step])

  /** `from` adımından başlayarak ilk hatalı alana götürür; hata yoksa bir şey yapmaz. Hata açık adımdaysa adres
   * değişmez. */
  function showErrors(from = 0) {
    if (!fieldsRef.current) return // kayıt sürerken sayfadan çıkıldı: adres değişmez
    const index = WIZARD_STEPS.findIndex((s, i) => i >= from && s.fields.some((f) => form.getFieldState(f).invalid))
    if (index < 0) return
    if (index !== stepRef.current) onStep(index, { keepScroll: true })
    setTarget({ step: index })
  }

  return { fieldsRef, showErrors }
}
