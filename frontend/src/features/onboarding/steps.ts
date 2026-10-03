/**
 * Onboarding ilerlemesi AYRI SAKLANMAZ, veriden türetilir (docs/10 › Onboarding).
 * 1.3'ten beri 2. adım da çalışır (hazır dokümanı olan koleksiyon); 3. adım (asistan, 1.6) "yakında".
 */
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
  /** 1.6'da gelir */
  assistantCount?: number
}

const countStatus = (count: number | undefined): StepStatus =>
  count === undefined ? "soon" : count > 0 ? "done" : "todo"

export function onboardingSteps(data: OnboardingData): OnboardingStep[] {
  return [
    {
      id: "key",
      title: "İlk anahtarını oluştur",
      description: "Uygulamanı platforma bağlar. Anahtar yalnızca bir kez gösterilir.",
      status: countStatus(data.keyCount),
    },
    {
      id: "collection",
      title: "İlk koleksiyonunu aç ve doküman yükle",
      description: "Asistanın yanıtlarını bu dokümanlara dayandırır.",
      status: countStatus(data.collectionCount),
    },
    {
      id: "assistant",
      title: "Bir asistan seç",
      description: "Katalogdan bir şablon seç, koleksiyonuna bağla ve dene.",
      status: countStatus(data.assistantCount),
    },
  ]
}

export function progress(steps: OnboardingStep[]) {
  const done = steps.filter((s) => s.status === "done").length
  return { done, total: steps.length, complete: done === steps.length }
}
