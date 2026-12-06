/**
 * Gelişmiş model ayarları (MAY): hangi parametre, hangi aralık ve öneri modelin kendi şemasından gelir (`GET /models`
 * `sampling`, kaynağı `infra/models.toml`). Temizleme kuralı arka ucun `inference.contract.clean_sampling`'inin
 * aynasıdır: şemada olmayan ad, aralık dışı ya da tamsayı alanda kesirli değer düşer. Boş alan gönderilmez (K2).
 */
import { z } from "zod"

import { type components, samplingNameValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { formatDecimal } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import type { AvailableModel } from "@/lib/models/api"

type SamplingName = components["schemas"]["SamplingName"]
export type SamplingParam = components["schemas"]["SamplingParamOut"]
/** Formdaki değerler: boş alan `null` (modele gitmez, model kendi önerisiyle çalışır). */
type SamplingValues = Partial<Record<SamplingName, number | null>>
/** Tanıma giden değerler (yalnızca geçerli olanlar). */
type SamplingBody = Partial<Record<SamplingName, number>>

/** Form alanı; aralık seçili modele bağlı olduğu için `samplingIssues` ile denetlenir. */
export const samplingField = z.partialRecord(z.enum(samplingNameValues), z.number().nullable())

/** Ad → etiket ve kısa açıklama (teknik ad yanında ayrıca yazılır, `translate="no"`). */
export const SAMPLING = enumMap(samplingNameValues)<{ label: string; help: string }>({
  top_p: {
    label: k("Olasılık eşiği"),
    help: k("En olası kelimelerden, toplam olasılığı bu orana ulaşanlar arasından seçer; düşük değer daha tutarlı."),
  },
  top_k: {
    label: k("Aday sayısı"),
    help: k("Her adımda en olası bu kadar kelime arasından seçer; düşük değer daha tutarlı."),
  },
  min_p: {
    label: k("En düşük olasılık"),
    help: k("En olası kelimeye göre olasılığı bu oranın altında kalan kelimeleri eler."),
  },
  presence_penalty: {
    label: k("Varlık cezası"),
    help: k("Geçmiş kelimeyi yeniden kullanmayı azaltır; cevabı yeni konulara açar."),
  },
  frequency_penalty: {
    label: k("Sıklık cezası"),
    help: k("Kelimeyi yeniden kullanmayı geçme sayısıyla orantılı azaltır."),
  },
  repetition_penalty: {
    label: k("Tekrar cezası"),
    help: k("1'den büyük değer tekrarı azaltır; 1 etkisizdir."),
  },
})

const RANGE_MSG = k("{{min}} ile {{max}} arasında bir sayı yaz.")
const INTEGER_MSG = k("{{min}} ile {{max}} arasında bir tam sayı yaz.")

/** Değer bu parametrenin aralığında mı (uçlar dahil; tamsayı alanda kesir yok). */
const fitsParam = (value: number, p: SamplingParam) =>
  Number.isFinite(value) && value >= p.low && value <= p.high && (!p.integer || Number.isInteger(value))

/** Rolün (asistanın `model` alanı) şeması; liste yüklenmediyse `null` (bilinmiyor: değerlere dokunulmaz). */
export function samplingParamsFor(
  models: readonly AvailableModel[] | undefined,
  role: AvailableModel["role"]
): SamplingParam[] | null {
  if (!models) return null
  return models.find((m) => m.role === role)?.sampling ?? []
}

/** Yalnızca şemadaki adların geçerli değerleri kalır (model değişince, kayıtta). */
export function cleanSampling(
  values: Readonly<Record<string, number | null | undefined>> | null | undefined,
  params: readonly SamplingParam[]
): SamplingBody {
  const out: SamplingBody = {}
  for (const p of params) {
    const v = values?.[p.name]
    if (typeof v === "number" && fitsParam(v, p)) out[p.name] = v
  }
  return out
}

/** Model değişince formun yeni değeri: geçerli değer kalır, düşen alan `null` olur (açık alanın kutusu da boşalsın). */
export function samplingForModel(values: SamplingValues, params: readonly SamplingParam[]): SamplingValues {
  const kept = cleanSampling(values, params)
  const out: SamplingValues = {}
  for (const name of samplingNameValues) if (name in values) out[name] = kept[name] ?? null
  return out
}

/** Şema bilinmezken (liste yüklenmedi) yalnızca dolu sayılar kalır; aralığı arka uç denetler. */
export function filledSampling(values: SamplingValues): SamplingBody {
  const out: SamplingBody = {}
  for (const name of samplingNameValues) {
    const v = values[name]
    if (typeof v === "number") out[name] = v
  }
  return out
}

/** Formda gösterilen (şemadaki) alanların hataları; şemada olmayan değer gösterilmez, kayıtta düşer. */
export function samplingIssues(
  values: SamplingValues,
  params: readonly SamplingParam[]
): { name: SamplingName; message: string }[] {
  return params.flatMap((p) => {
    const v = values[p.name]
    if (v === null || v === undefined || fitsParam(v, p)) return []
    // Sınır metne gömülmez (S11); ondalık sınır (0,05) yuvarlanmasın diye formatDecimal
    const message = translate(p.integer ? INTEGER_MSG : RANGE_MSG, {
      min: formatDecimal(p.low),
      max: formatDecimal(p.high),
    })
    return [{ name: p.name, message }]
  })
}
