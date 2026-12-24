import { k } from "@/lib/i18n"
import { WEB_SEARCH_TOOL } from "@/lib/web-search/api"

/** Sunum aracının adı (backend `BUILTIN_TOOLS`, SM): kendi kartında (`PresentationCard`). */
export const PRESENTATION_TOOL = "create_presentation"

/** Yerleşik araçlar (docs/07): ad backend ile aynı, label/help çeviri anahtarı. Fark, şablon ve özet görünümleri
 * etiketi buradan okur. Sihirbazda her biri tek satır (ATA): belge araçları `DOCUMENT_TOOLS`, Hesapla `CALCULATE_TOOL`;
 * `web_search` ve `create_presentation` kendi satır bileşenlerinde (WA `WebSearchCard`, SM `PresentationCard`). */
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
  {
    name: PRESENTATION_TOOL,
    label: k("Sunum hazırla"),
    help: k("Kurum şablonuyla, PowerPoint'te düzenlenebilir .pptx sunum üretir."),
  },
] as const

type BuiltinTool = (typeof TOOLS)[number]
const isDocumentTool = (x: BuiltinTool) =>
  x.name === "search_documents" || x.name === "list_documents" || x.name === "get_document"
/** Belge araçları (koleksiyonlarda arama, listeleme, okuma): sihirbazda belge satırları. */
export const DOCUMENT_TOOLS = TOOLS.filter(isDocumentTool)
/** Hesapla aracı: Yetenekler › Araçlar › Hesap ve kod. */
export const CALCULATE_TOOLS = TOOLS.filter((x) => x.name === "calculate")
