/**
 * Onboarding ilerlemesi AYRI SAKLANMAZ, veriden türetilir (docs/10 › Onboarding).
 * 2. adım: hazır dokümanı olan koleksiyon (1.3); 3. adım: en az bir asistan (1.6).
 */
import { k } from "@/lib/i18n"

export type StepStatus = "done" | "todo" | "soon"

export interface OnboardingStep {
  id: "key" | "collection" | "assistant"
  title: string
  description: string
  status: StepStatus
}

export interface OnboardingData {
  keyCount: number
  /** Hazır dokümanı olan koleksiyon sayısı ("aç ve doküman yükle" ikisi birden) */
  collectionCount?: number
  assistantCount?: number
}

const countStatus = (count: number | undefined): StepStatus =>
  count === undefined ? "soon" : count > 0 ? "done" : "todo"

export function onboardingSteps(data: OnboardingData): OnboardingStep[] {
  return [
    {
      id: "key",
      title: k("İlk anahtarını oluştur"),
      description: k("Uygulamanı platforma bağlar. Anahtar yalnızca bir kez gösterilir."),
      status: countStatus(data.keyCount),
    },
    {
      id: "collection",
      title: k("İlk koleksiyonunu aç ve doküman yükle"),
      description: k("Asistanın yanıtlarını bu dokümanlara dayandırır."),
      status: countStatus(data.collectionCount),
    },
    {
      id: "assistant",
      title: k("Bir asistan seç"),
      description: k("Katalogdan bir şablon seç, koleksiyonuna bağla ve dene."),
      status: countStatus(data.assistantCount),
    },
  ]
}

export function progress(steps: OnboardingStep[]) {
  const done = steps.filter((s) => s.status === "done").length
  return { done, total: steps.length, complete: done === steps.length }
}
