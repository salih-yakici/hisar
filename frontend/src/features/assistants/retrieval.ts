import { retrievalModeValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"

import type { RetrievalMode } from "./types"

/**
 * Doküman araması kipi (RM): sihirbazdaki seçenekler, varsayılan ve fark görünümündeki ad. Değerler backend
 * `RetrievalMode` ile aynı. Varsayılan backend `DEFAULT_RETRIEVAL_MODE`'un tek ön yüz kopyası (anahtar yok = `always`,
 * bugünkü davranış; K4): sunucuda ölçülünce RM adım 10'da `routed` olur; `openapi.json` ile eşitliği testte.
 */
export const DEFAULT_RETRIEVAL_MODE: RetrievalMode = "always"
/** Önerilen kip (K10): rozet bunda; ölçümle doğrulanana kadar varsayılan değil (kartta not). */
export const RECOMMENDED_RETRIEVAL_MODE: RetrievalMode = "routed"
/** Kipi anlamlı kılan yerleşik araç: seçili değilse kart görünmez, tanıma varsayılan gider. */
export const RETRIEVAL_TOOL = "search_documents"

/**
 * Kip başına satır (S18): değer kümesi üretilen `retrievalModeValues`'tan; eksik satır derleme hatası, kümede olmayan
 * satır listeye girmez. `rank` sihirbaz sırası içindir: üretilen sıra (`auto`, `routed`, `always`) ekranda istenen
 * değil, satırların anahtar sırasını `Object.keys` / `entries` ile okumak `string` döndürür ve `as` isterdi (K10).
 */
const RETRIEVAL_MODE_ROWS = enumMap(retrievalModeValues)<{ rank: number; label: string; help: string }>({
  routed: {
    rank: 1,
    label: k("Gerektiğinde ara"),
    help: k(
      "Kısa bir ön kontrol, sorunun dokümanlarda arama gerektirip gerektirmediğine karar verir. Selamlaşma ve sohbette arama yapılmaz."
    ),
  },
  auto: {
    rank: 2,
    label: k("Model karar versin"),
    help: k("Model aramaya kendisi karar verir. Güçlü modelde hızlıdır; küçük modelde aramadan cevap verebilir."),
  },
  always: {
    rank: 3,
    label: k("Her soruda ara"),
    help: k("Her soruda önce dokümanlarda arar; selamlaşmada da."),
  },
})

/** Sihirbazdaki seçenekler: değerlerden türer, `rank` sırasıyla (routed, auto, always). */
export const RETRIEVAL_MODES = Object.freeze(
  retrievalModeValues.map((value) => ({ value, ...RETRIEVAL_MODE_ROWS[value] })).sort((a, b) => a.rank - b.rank)
)

/** Kipin okunur adı (fark görünümü); bilinmeyen değer olduğu gibi. */
export const retrievalLabel = (mode: string) => RETRIEVAL_MODES.find((m) => m.value === mode)?.label ?? mode
