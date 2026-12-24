/** Sunum yerleşimlerinin Türkçe adı (SM; docgen kataloğu, üretilen `Layout` değer kümesi, S18). Şablon tablosunda
 * eksik yerleşim listesi bu adlarla. */
import { layoutValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"

export const LAYOUT_LABELS = enumMap(layoutValues)<string>({
  cover: k("Kapak"),
  section: k("Bölüm"),
  title_bullets: k("Başlık ve maddeler"),
  two_column: k("İki sütun"),
  comparison: k("Karşılaştırma"),
  chart: k("Tam grafik"),
  chart_text: k("Grafik ve yorum"),
  kpis: k("KPI kartları"),
  table: k("Tablo"),
  timeline: k("Zaman çizelgesi"),
  highlight: k("Öne çıkan sayı"),
  closing: k("Kapanış"),
  grid: k("Serbest ızgara"),
})
