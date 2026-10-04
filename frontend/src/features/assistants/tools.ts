/** Yerleşik araçlar (docs/07) — formdaki kutucuk listesi. Ad backend ile aynı. */
export const TOOLS = [
  {
    name: "search_documents",
    label: "Dokümanlarda ara",
    help: "Soruya en ilgili bölümleri bulur. Neredeyse her asistanda açık olmalı.",
  },
  { name: "list_documents", label: "Dokümanları listele", help: "Hangi dokümanların olduğunu söyleyebilir." },
  { name: "get_document", label: "Dokümanı baştan sona oku", help: "Kısa parçalar yetmediğinde tüm metne bakar." },
  { name: "calculate", label: "Hesapla", help: "Tarih, süre ve tutar hesabını kesin yapar (kıdem, ihbar tarihi)." },
] as const

export const MODELS = [
  { value: "strong", label: "Güçlü (strong)", help: "En doğru cevaplar; biraz daha yavaş." },
  { value: "medium", label: "Hızlı (medium)", help: "Kısa, basit sorular için hızlı ve ucuz." },
] as const
