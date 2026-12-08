/**
 * Hizmet kataloğu (MH, Modeller sayfası ve anahtar penceresi): kurumda açık her model ve hizmet için ad, kullanım,
 * sınırlar, parametreler ve tek örnek. Ad, bağlam, vektör boyu ve parametre aralığı sunucudan (`GET /playground/models`,
 * `GET /models`), sınırlar kurumun kısıtlarından (`/tenants/me`); burada sabit yok.
 */
import { ASSISTANT_MODEL, chatExample } from "@/lib/api-examples/chat"
import { advancedSpeech, defaultSpeech, speechExample, transcriptionExample } from "@/lib/api-examples/audio"
import { embeddingExample, embeddingSamples } from "@/lib/api-examples/embedding"
import { searchExample } from "@/lib/api-examples/knowledge"
import type { Snippets } from "@/lib/api-examples/snippet"
import type { components } from "@/lib/api-types.gen"
import { formatDecimal, formatNumber } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import { customerLimits, formatLimit, type LimitKey } from "@/lib/limits/labels"
import type { AvailableModel } from "@/lib/models/api"
import { distinctModels } from "@/lib/models/distinct"
import { SAMPLING, type SamplingParam } from "@/lib/models/sampling"

type ModelOut = components["schemas"]["ModelOut"]

export const SERVICE_IDS = ["chat", "embedding", "transcription", "speech", "assistant", "knowledge"] as const
export type ServiceId = (typeof SERVICE_IDS)[number]

/** Sınır satırı; etiket çevrilmiş, değer biçimli. */
interface LimitRow {
  key: string
  label: string
  value: string
}

/** Parametre satırı; aralık ve öneri yalnızca modelin şeması veriyorsa (sohbet), ses parametrelerinde sayı yok (S6). */
export interface ParamRow {
  name: string
  label?: string
  help: string
  range?: string
  recommended?: string
}

interface ServiceModel {
  /** Dışarıya görünen gerçek ad (hizmette uç adı: bilgi tabanı). */
  name: string
  /** Kart ve panel başlığındaki özellikler (bağlam, vektör boyu). */
  chips: string[]
  limits: LimitRow[]
  params: ParamRow[]
  example: (advanced: boolean) => Snippets
  /** "Gelişmiş parametrelerle" anahtarı var mı (sohbette modelin örnekleme şeması boşsa yok). */
  advanced: boolean
}

export interface ApiService {
  id: ServiceId
  title: string
  /** Tür rozeti. */
  badge: string
  /** Kartta tek satır. */
  use: string
  /** Panelde "ne işe yarar". */
  detail: string
  /** En az bir model; sohbette iki ayrı ad varsa ikisi (panelde seçici). */
  models: ServiceModel[]
  /** Sınırların altındaki not (model kullanan hizmetlerde kurum geneli hız sınırı). */
  note?: string
  /** Bilgi tabanı: yeniden sıralama modelinin adı (K3, S4). */
  reranker?: string
}

/** API'de uygulanan kurum geneli hız sınırı: model kullanan her hizmette (şart 1). */
const RATE_LIMITS: readonly LimitKey[] = ["team_rpm", "team_tpm"]
const RATE_NOTE = k("Kurumun bütün anahtarları birlikte; anahtarın kendi hız sınırı varsa o da uygulanır.")
const COLLECTION_PLACEHOLDER = "<collection-id>"
const SEARCH_ENDPOINT = "POST /v1/search"

/** Sohbet modelinde geçerli girdi sınırı: kurumun istek başına girdisi ile model bağlamından küçük olanı (B1). */
const inputLimit = (context: number, requestInputTokens: number) => Math.min(context, requestInputTokens)

const contextChip = (context: number) => translate("Bağlam: {{value}} token", { value: formatNumber(context) })

const SPEECH_PARAMS: ParamRow[] = [
  { name: "voice", help: k("Ses kimliği; varsayılan default. Kurumunun sesleri Ses stüdyosu › Kütüphane'de.") },
  { name: "response_format", help: k("Çıktı biçimi: wav, mp3, flac, opus ya da pcm.") },
  { name: "speed", help: k("Konuşma hızı; verilmezse normal hız.") },
  { name: "instructions", help: k("Ses tarifi ya da üslup; modele iletilir.") },
  {
    name: "normalize",
    help: k("Türkçe okunuş: tutar, tarih ve kısaltmalar okunuşa çevrilir (varsayılan açık). OpenAI dışı."),
  },
]

const TRANSCRIPTION_PARAMS: ParamRow[] = [
  { name: "language", help: k("Dil kodu (ör. tr); boşsa model kendisi bulur.") },
  { name: "prompt", help: k("Yazım ipucu: özel adlar ve kısaltmalar.") },
  { name: "response_format", help: k("json, text ya da verbose_json (bölüm bölüm zaman damgalı).") },
  { name: "timestamp_granularities[]", help: k("segment: verbose_json'da bölüm zamanları.") },
]

function samplingRows(sampling: readonly SamplingParam[]): ParamRow[] {
  return sampling.map((p) => ({
    name: p.name,
    label: SAMPLING[p.name].label,
    help: SAMPLING[p.name].help,
    range: `${formatDecimal(p.low)} – ${formatDecimal(p.high)}`,
    recommended: formatDecimal(p.default),
  }))
}

const translated = (rows: ParamRow[]) =>
  rows.map((r) => ({ ...r, label: r.label && translate(r.label), help: translate(r.help) }))

/** Kısıt satırları (yanıtta olmayan anahtar düşer, `customerLimits`), etiket çevrilmiş. */
const limitRows = (limits: Record<string, number>, keys: readonly LimitKey[]): LimitRow[] =>
  customerLimits(limits, keys).map((r) => ({ ...r, label: translate(r.label) }))

/** Kurumda açık hizmetler; model listeleri boşsa boş (kurumda açık model yok). */
export function apiServices(
  playground: readonly ModelOut[],
  available: readonly AvailableModel[],
  limits: Record<string, number>,
  base: string
): ApiService[] {
  if (playground.length === 0 && available.length === 0) return []
  const byRole = (role: ModelOut["role"]) => playground.find((m) => m.role === role)
  const rate = limitRows(limits, RATE_LIMITS)
  const note = translate(RATE_NOTE)
  const out: ApiService[] = []

  const chatModels = distinctModels([...available], available[0]?.role ?? "")
  if (chatModels.length > 0) {
    out.push({
      id: "chat",
      title: translate("Sohbet"),
      badge: translate("Sohbet (LLM)"),
      use: translate("Metin üretir: soru cevap, özet, sınıflandırma, araç çağırma."),
      detail: translate(
        "Genel amaçlı dil modeli; OpenAI sohbet API'siyle uyumlu. İsteğe ileti geçmişini koyarsın, model cevabı üretir; akışlı yanıt ve araç çağırma desteklenir."
      ),
      models: chatModels.map((m) => {
        const sampling = m.sampling ?? []
        const input = limits.request_input_tokens
        const output = limits.request_output_tokens
        return {
          name: m.name,
          chips: [contextChip(m.context)],
          limits: [
            ...(input === undefined
              ? []
              : [
                  {
                    key: "input",
                    label: translate("Girdi"),
                    value: formatLimit("request_input_tokens", inputLimit(m.context, input)),
                  },
                ]),
            ...(output === undefined
              ? []
              : [{ key: "output", label: translate("Çıktı"), value: formatLimit("request_output_tokens", output) }]),
            ...rate,
          ],
          params: translated(samplingRows(sampling)),
          example: (advanced) => chatExample(base, { model: m.name, sampling: advanced ? sampling : [] }),
          advanced: sampling.length > 0,
        }
      }),
      note,
    })
  }

  const embedding = byRole("embedding")
  if (embedding) {
    const dimensions = embedding.dimensions
    out.push({
      id: "embedding",
      title: translate("Vektör gömme"),
      badge: translate("Vektör gömme"),
      use: dimensions
        ? translate("Metni {{dimensions}} boyutlu vektöre çevirir; kendi arama ve benzerlik sistemin için.", {
            dimensions: formatNumber(dimensions),
          })
        : translate("Metni vektöre çevirir; kendi arama ve benzerlik sistemin için."),
      detail: translate(
        "Metni yoğun vektöre çevirir: kendi vektör veritabanında arama, kümeleme ya da benzerlik için. Kurumunun bilgi tabanı aynı modeli kullanır; dokümanlarında aramak için Bilgi tabanı kartına bak."
      ),
      models: [
        {
          name: embedding.name,
          chips: [
            ...(dimensions ? [translate("{{value}} boyut", { value: formatNumber(dimensions) })] : []),
            ...(embedding.context ? [contextChip(embedding.context)] : []),
          ],
          limits: rate,
          params: [],
          example: (advanced) => {
            const samples = embeddingSamples()
            return embeddingExample(base, embedding.name, advanced ? samples : samples.slice(0, 1))
          },
          advanced: true,
        },
      ],
      note,
    })
  }

  const stt = byRole("stt")
  if (stt) {
    out.push({
      id: "transcription",
      title: translate("Ses tanıma"),
      badge: translate("Ses tanıma"),
      use: translate("Ses kaydını yazıya döker; Türkçe ve çok dilli, zaman damgalı çıktı."),
      detail: translate(
        "Ses dosyasını yazıya döker (OpenAI transcriptions uyumlu). Dil kodu ve yazım ipucu verilebilir; verbose_json bölüm bölüm zaman damgası döner."
      ),
      models: [
        {
          name: stt.name,
          chips: [],
          limits: [...limitRows(limits, ["stt_file_max_bytes"]), ...rate],
          params: translated(TRANSCRIPTION_PARAMS),
          example: (advanced) =>
            transcriptionExample(base, stt.name, {
              language: "tr",
              prompt: advanced ? translate("KVKK, SGK") : "",
              verbose: advanced,
            }),
          advanced: true,
        },
      ],
      note,
    })
  }

  const tts = byRole("tts")
  if (tts) {
    out.push({
      id: "speech",
      title: translate("Seslendirme"),
      badge: translate("Seslendirme"),
      use: translate("Metni doğal Türkçe sese çevirir; sayı, tarih ve kısaltmalar doğru okunur."),
      detail: translate(
        "Metni sese çevirir (OpenAI speech uyumlu). Türkçe okunuş açıkken tutar, tarih, saat ve kısaltmalar okunuşa çevrilir. Model alanı kabul edilir; kullanılan model yanıtın X-Hisar-Model başlığında."
      ),
      models: [
        {
          name: tts.name,
          chips: [],
          limits: [...limitRows(limits, ["tts_input_chars"]), ...rate],
          params: translated(SPEECH_PARAMS),
          example: (advanced) =>
            speechExample(base, tts.name, defaultSpeech(), advanced ? advancedSpeech() : undefined),
          advanced: true,
        },
      ],
      note,
    })
  }

  if (chatModels.length > 0) {
    out.push({
      id: "assistant",
      title: translate("Asistan"),
      badge: translate("Asistan"),
      use: translate("Asistanını sohbet API'sinden çağırır; dokümanlarında arar, kaynaklı cevap verir."),
      detail: translate(
        "Yerleşik doküman asistanı dokümanlarında arar ve kaynak numarasıyla cevap verir. Kendi asistanın için model alanına assistant:<kısa ad> yaz. API anahtarıyla gelen istekler yalnızca erişim grubu olmayan koleksiyonlarda arar."
      ),
      models: [
        {
          name: ASSISTANT_MODEL,
          chips: [],
          limits: rate,
          params: [],
          example: () =>
            chatExample(base, { model: ASSISTANT_MODEL, message: translate("Yıllık izin kaç gün?"), sources: true }),
          advanced: false,
        },
      ],
      note,
    })
  }

  out.push({
    id: "knowledge",
    title: translate("Bilgi tabanı"),
    badge: translate("Bilgi tabanı araması"),
    use: translate("API'ye açık koleksiyonlarında arar; en ilgili parçaları kaynağıyla döner."),
    detail: translate(
      "Koleksiyonlarında hibrit arama (vektör ve tam metin). Yanıt parça metni, dosya, bölüm ve sayfa taşır; cevabı kendin üretirsin. Doküman yükleme ve durum örnekleri: Koleksiyonlar › koleksiyon › API sekmesi."
    ),
    models: [
      {
        name: SEARCH_ENDPOINT,
        chips: [],
        limits: limitRows(limits, ["search_per_minute", "document_max_bytes", "upload_per_hour"]),
        params: [],
        example: () => searchExample(base, COLLECTION_PLACEHOLDER),
        advanced: false,
      },
    ],
    reranker: byRole("reranker")?.name,
  })
  return out
}
