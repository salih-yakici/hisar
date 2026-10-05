import { k } from "@/lib/i18n"

/** Yerleşik araçlar (docs/07) — formdaki kutucuk listesi. Ad backend ile aynı. label/help çeviri anahtarı. */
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
] as const

export const MODELS = [
  { value: "strong", label: k("Güçlü (strong)"), help: k("En doğru cevaplar; biraz daha yavaş.") },
  { value: "medium", label: k("Hızlı (medium)"), help: k("Kısa, basit sorular için hızlı ve ucuz.") },
] as const
