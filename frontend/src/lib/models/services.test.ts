import { describe, expect, it } from "vitest"

import type { components } from "@/lib/api-types.gen"
import type { AvailableModel } from "@/lib/models/api"
import { type ApiService, apiServices, type ServiceId } from "@/lib/models/services"

type ModelOut = components["schemas"]["ModelOut"]

const BASE = "https://api.ornek.test/v1"
const SAMPLING = [
  { name: "top_p", low: 0.05, high: 1, default: 0.95, integer: false },
  { name: "top_k", low: 1, high: 100, default: 20, integer: true },
] satisfies AvailableModel["sampling"]

/** Sunucu benzeri yanıtlar (vllm kataloğu); değerler testte değiştirilir, ön yüzde sabit yok. */
const playground = (over: Partial<Record<ModelOut["role"], Partial<ModelOut> | null>> = {}): ModelOut[] => {
  const all: ModelOut[] = [
    { role: "strong", name: "hisar-qwen4", kind: "chat", context: 65536 },
    { role: "medium", name: "hisar-qwen4", kind: "chat", context: 65536 },
    { role: "embedding", name: "hisar-bge-m3", kind: "embedding", context: 8192, dimensions: 1024 },
    { role: "stt", name: "hisar-whisper", kind: "transcription" },
    { role: "tts", name: "hisar-voxcpm2", kind: "speech" },
    { role: "reranker", name: "hisar-reranker", kind: "rerank", context: 8192 },
  ]
  return all.flatMap((m) => {
    const o = over[m.role]
    return o === null ? [] : [{ ...m, ...o }]
  })
}
const available = (context = 65536, sampling: AvailableModel["sampling"] = SAMPLING): AvailableModel[] => [
  { role: "strong", name: "hisar-qwen4", context, sampling },
  { role: "medium", name: "hisar-qwen4", context, sampling },
]
const LIMITS = {
  request_input_tokens: 100000,
  request_output_tokens: 8000,
  team_rpm: 600,
  team_tpm: 200000,
  agent_calls_per_minute: 30,
  stt_file_max_bytes: 26214400,
  tts_input_chars: 4000,
  search_per_minute: 60,
  document_max_bytes: 52428800,
  upload_per_hour: 20,
}

const find = (services: ApiService[], id: ServiceId) => {
  const s = services.find((x) => x.id === id)
  if (!s) throw new Error(`${id} yok`)
  return s
}
const labels = (s: ApiService) => s.models[0]?.limits.map((r) => r.label) ?? []
const value = (s: ApiService, label: string) => s.models[0]?.limits.find((r) => r.label === label)?.value

describe("model kataloğu (MH, AKB)", () => {
  it("sunucu benzeri girdide yalnızca 4 model; aynı ada giden güçlü ve hızlı tek sohbet kartı", () => {
    const services = apiServices(playground(), available(), LIMITS, BASE)
    expect(services.map((s) => s.id)).toEqual(["chat", "embedding", "transcription", "speech"])
    expect(find(services, "chat").models.map((m) => m.name)).toEqual(["hisar-qwen4"])
  })

  it("iki ayrı adda iki sohbet modeli (panelde seçici)", () => {
    const two: AvailableModel[] = [
      { role: "strong", name: "hisar-buyuk", context: 65536, sampling: SAMPLING },
      { role: "medium", name: "hisar-kucuk", context: 16384, sampling: [] },
    ]
    const chat = find(apiServices(playground(), two, LIMITS, BASE), "chat")
    expect(chat.models.map((m) => m.name)).toEqual(["hisar-buyuk", "hisar-kucuk"])
    // Örnekleme şeması boş modelde "Gelişmiş" anahtarı yok
    expect(chat.models.map((m) => m.advanced)).toEqual([true, false])
  })

  it("ses rolü yoksa ses kartları yok (yerel katalog: 2 kart)", () => {
    const local = apiServices(playground({ stt: null, tts: null, reranker: null }), available(), LIMITS, BASE)
    expect(local.map((s) => s.id)).toEqual(["chat", "embedding"])
  })

  it("model listeleri boşsa hizmet yok (boş durum)", () => {
    expect(apiServices([], [], LIMITS, BASE)).toEqual([])
    // Bilgi tabanı kartı kalktı: yalnızca sıralama modeli varken de kart yok
    expect(
      apiServices(playground({ strong: null, medium: null, embedding: null, stt: null, tts: null }), [], LIMITS, BASE)
    ).toEqual([])
  })

  it("kart adı Vektör gömme; metin sunucudaki vektör boyunu gösterir", () => {
    const s = find(apiServices(playground({ embedding: { dimensions: 768 } }), available(), LIMITS, BASE), "embedding")
    expect(s.title).toBe("Vektör gömme")
    expect(s.use).toContain("768")
    expect(s.models[0]?.chips).toContain("768 boyut")
    expect(s.models[0]?.name).toBe("hisar-bge-m3")
  })

  it("sohbet sınırları: Girdi her iki yönde min(kurum, bağlam), Çıktı kurumdan; bağlam yalnızca çipte", () => {
    // kurum sınırı < bağlam → kurum değeri
    const a = find(
      apiServices(playground(), available(65536), { ...LIMITS, request_input_tokens: 32000 }, BASE),
      "chat"
    )
    expect(value(a, "Girdi")).toBe("32.000\u00a0token")
    // bağlam < kurum sınırı → bağlam
    const b = find(
      apiServices(playground(), available(16384), { ...LIMITS, request_input_tokens: 100000 }, BASE),
      "chat"
    )
    expect(value(b, "Girdi")).toBe("16.384\u00a0token")
    expect(value(b, "Çıktı")).toBe("8.000\u00a0token")
    for (const s of [a, b]) {
      expect(labels(s).slice(0, 2)).toEqual(["Girdi", "Çıktı"])
      expect(labels(s).join(" ")).not.toMatch(/Bağlam/)
    }
    expect(a.models[0]?.chips).toEqual(["Bağlam: 65.536 token"])
    expect(b.models[0]?.chips).toEqual(["Bağlam: 16.384 token"])
  })

  it("not satırı yalnızca kurum geneli hız sınırını anlatır; bağlam / girdi notu yok", () => {
    const chat = find(apiServices(playground(), available(), LIMITS, BASE), "chat")
    expect(chat.note).toBe("Kurumun bütün anahtarları birlikte; anahtarın kendi hız sınırı varsa o da uygulanır.")
    expect(chat.note).not.toMatch(/bağlam|girdi/i)
  })

  it("dört modelde team_rpm ve team_tpm; hiçbir hizmette agent_calls_per_minute yok", () => {
    const services = apiServices(playground(), available(), LIMITS, BASE)
    for (const id of ["chat", "embedding", "transcription", "speech"] as const) {
      const keys = find(services, id).models[0]?.limits.map((r) => r.key)
      expect(keys, id).toEqual(expect.arrayContaining(["team_rpm", "team_tpm"]))
    }
    for (const s of services) expect(s.models[0]?.limits.map((r) => r.key)).not.toContain("agent_calls_per_minute")
  })

  it("Vektör gömme: sıralama modeli dönünce adıyla, dönmeyince yok (K1); ayrıntı koleksiyon API sekmesine yönetme koşuluyla", () => {
    const withRerank = find(apiServices(playground(), available(), LIMITS, BASE), "embedding")
    expect(withRerank.reranker).toBe("hisar-reranker")
    expect(find(apiServices(playground({ reranker: null }), available(), LIMITS, BASE), "embedding").reranker).toBe(
      undefined
    )
    expect(withRerank.detail).toContain("koleksiyonları yönetiyorsan")
    expect(withRerank.detail).toContain("API sekmesine")
    expect(withRerank.detail).not.toContain("Bilgi tabanı kartı")
    // sıralama modeli yalnızca gömme hizmetinde
    for (const s of apiServices(playground(), available(), LIMITS, BASE).filter((x) => x.id !== "embedding"))
      expect(s.reranker, s.id).toBeUndefined()
  })

  it("ses hizmetlerinde parametre satırlarında sayı yok (S6)", () => {
    const services = apiServices(playground(), available(), LIMITS, BASE)
    for (const id of ["transcription", "speech"] as const) {
      const params = find(services, id).models[0]?.params ?? []
      expect(params.length).toBeGreaterThan(0)
      for (const p of params) {
        // Sayı yok (biçim adındaki "mp3" sayı değil): aralık ve öneri alanı da yok
        expect(p.help, p.name).not.toMatch(/(^|[^A-Za-z])\d/)
        expect(p.range ?? p.recommended).toBeUndefined()
      }
    }
  })

  it("sınır satırı yanıttaki değerle; yanıtta olmayan anahtar satırsız", () => {
    const services = apiServices(playground(), available(), { team_rpm: 120 }, BASE)
    expect(find(services, "speech").models[0]?.limits).toEqual([
      { key: "team_rpm", label: "Dakikada istek (kurum)", value: "120" },
    ])
    expect(labels(find(services, "chat"))).toEqual(["Dakikada istek (kurum)"])
  })

  it("parametre aralığı ve öneri sunucu şemasından", () => {
    const sampling = [{ name: "top_p", low: 0.2, high: 0.8, default: 0.5, integer: false }] as const
    const chat = find(apiServices(playground(), available(65536, [...sampling]), LIMITS, BASE), "chat")
    expect(chat.models[0]?.params).toEqual([
      expect.objectContaining({ name: "top_p", label: "Olasılık eşiği", range: "0,2 – 0,8", recommended: "0,5" }),
    ])
  })

  it("örnekler gerçek adla; gelişmiş hâl yalnızca destekleyen hizmette", () => {
    const services = apiServices(playground(), available(), LIMITS, BASE)
    const chat = find(services, "chat").models[0]
    expect(chat?.example(false).curl).toContain('"model": "hisar-qwen4"')
    expect(chat?.example(true).curl).toContain('"top_k": 20')
    expect(find(services, "speech").models[0]?.example(false).curl).toContain('"model": "hisar-voxcpm2"')
    expect(find(services, "embedding").models[0]?.example(false).curl).toContain("/embeddings")
    expect(services.filter((s) => s.models[0]?.advanced).map((s) => s.id)).toEqual([
      "chat",
      "embedding",
      "transcription",
      "speech",
    ])
  })
})
