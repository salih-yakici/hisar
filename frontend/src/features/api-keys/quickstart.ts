import { k } from "@/lib/i18n"

/** Başlangıç kılavuzu: model adları sunucudan (infra/models.toml, ADR-026) — rol başına açıklama burada. */
/** Hızlı başlangıçta gösterilen model rolleri, sırasıyla. */
export const MODEL_ROLES = ["strong", "medium", "embedding"] as const
export const MODEL_USES = {
  strong: k("Genel amaçlı, en yetenekli model"),
  medium: k("Hızlı ve ucuz; sınıflandırma, özet"),
  embedding: k("Vektör gömme (1024 boyut)"),
} as const satisfies Record<(typeof MODEL_ROLES)[number], string>
export const ASSISTANT_USE = k("Doküman asistanı: dokümanlarında arar, kaynak numarasıyla cevap verir")

export { ASSISTANT_MODEL } from "@/lib/api-examples/chat"
