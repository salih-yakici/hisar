import { k } from "@/lib/i18n"
import type { Perm } from "@/lib/permissions"

/** Başlangıç kılavuzundaki yönlendirme (AKB): hedef, başlık, tek satır açıklama ve hedefin görünme izni. */
export interface StartLink {
  to: "/models" | "/assistants" | "/collections"
  title: string
  /** `Trans` ile çizilir: `{{model}}` yerleşik asistanın adı, `<code>` mono. */
  description: string
  perm: Perm
}

/** Sıra: Modeller, Asistanlar, Koleksiyonlar. Rota izinle süzer (`can`), bileşen yalnızca çizer. */
export const START_LINKS: readonly StartLink[] = [
  {
    to: "/models",
    title: k("Modeller"),
    description: k("Sohbet, vektör gömme, ses tanıma ve seslendirme; örnekler ve gelişmiş parametreler."),
    perm: "platform.catalog.view",
  },
  {
    to: "/assistants",
    title: k("Asistanlar"),
    description: k(
      "Kendi asistanın: asistanı aç › Dene ve yayınla › API ile kullan. Yerleşik doküman asistanı için model: <code>{{model}}</code>."
    ),
    perm: "studio.assistants.view",
  },
  {
    to: "/collections",
    title: k("Koleksiyonlar"),
    description: k("Dokümanlarında ara ya da doküman yükle: koleksiyonu aç › API sekmesi."),
    // API sekmesinin görünme koşuluyla aynı izin (`collections/access.ts::changeAccess`, arka uçta
    // `COLLECTIONS_MANAGE`); sekme koşulu değişirse bu da değişir.
    perm: "knowledge.collections.manage",
  },
]
