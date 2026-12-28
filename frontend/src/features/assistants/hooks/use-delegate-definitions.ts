/** Doğrudan alt asistanların kayıtlı tanımı (asistan listesindeki taslağından). Tanımı görünmeyen alt asistan ve
 * okunamayan liste boş geçer: uyarı çıkmaz. */
import type { Definition } from "../types"
import { hasDefinition } from "../types"
import { useAssistants } from "./use-assistants"

export function useDelegateDefinitions(delegates: Definition["delegates"] = []): Definition[] {
  const assistants = useAssistants(delegates.length > 0).data ?? []
  return assistants
    .filter((a) => delegates.some((d) => d.assistant === a.slug))
    .filter(hasDefinition)
    .map((a) => a.definition)
}

/** Kod internete çıkabilir: önizleme ve değerlendirme kodu ağsız çalıştırır, ikisi de bunu söyler (DAK, KGD). */
export const codeOnline = (d: Pick<Definition, "code_exec" | "code_network">) => d.code_exec && d.code_network
