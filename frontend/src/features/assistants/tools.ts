import { k } from "@/lib/i18n"
import { WEB_SEARCH_TOOL } from "@/lib/web-search/api"

/** Yerleşik araçlar (docs/07): ad backend ile aynı, label/help çeviri anahtarı. Fark, şablon ve özet görünümleri
 * etiketi buradan okur; `web_search` Araçlar kutucuklarında değil, kendi kartında (WA, `WebSearchCard`). */
export const TOOLS = [
  {
    name: "search_documents",
    label: k("Dokümanlarda ara"),
    help: k("Soruya en ilgili bölümleri bulur. Neredeyse her asistanda açık olmalı."),
  },
  { name: "list_documents", label: k("Dokümanları listele"), help: k("Hangi dokümanların olduğunu söyleyebilir.") },
  {
    name: "get_document",
    label: k("Dokümanı baştan sona oku"),
    help: k("Kısa parçalar yetmediğinde tüm metne bakar."),
  },
  {
    name: "calculate",
    label: k("Hesapla"),
    help: k("Tarih, süre ve tutar hesabını kesin yapar (kıdem, ihbar tarihi)."),
  },
  {
    name: WEB_SEARCH_TOOL,
    label: k("İnternette ara"),
    help: k("İnternette arar; cevapta kaynak adresini gösterir."),
  },
] as const

/** Araçlar bölümündeki kutucuklar: kendi kartı olan araç hariç. */
export const CHECKBOX_TOOLS = TOOLS.filter((x) => x.name !== WEB_SEARCH_TOOL)
