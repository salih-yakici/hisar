import { describe, expect, it } from "vitest"

import { advancedSpeech, defaultSpeech, speechExample, transcriptionExample } from "./audio"
import type { Snippets } from "./snippet"

const base = "https://api.ornek.com/v1"
const TTS = "hisar-voxcpm2"
const STT = "hisar-whisper-large-v3-turbo"

function expectSafe(ex: Snippets, model: string) {
  for (const code of Object.values(ex)) {
    expect(code).toContain(base)
    expect(code).toContain(model)
    expect(code).toContain("FABREON_API_KEY")
    expect(code).not.toContain("HISAR_API_KEY")
    expect(code).not.toMatch(/sk-[A-Za-z0-9]/)
    for (const role of ['"tts"', '"stt"', "=tts", "=stt"]) expect(code).not.toContain(role)
  }
  expect(ex.python.startsWith("import os\n")).toBe(true)
}

describe("speechExample", () => {
  it("varsayılan ayarlar yazılmaz, değişenler örneğe girer; anahtar yer tutucu", () => {
    const plain = speechExample(base, TTS, { input: "Merhaba", voice: "default", speed: 1, normalize: true })
    expect(plain.curl).toContain(`"voice": "default"`)
    expect(plain.curl).not.toContain("speed")
    expect(plain.curl).toContain("$FABREON_API_KEY")
    const tuned = speechExample(base, TTS, { input: "O'nun", voice: "default", speed: 1.2, normalize: false })
    expect(tuned.curl).toContain(`"speed": 1.2`)
    expect(tuned.curl).toContain(`'\\''`) // kesme işareti kabukta güvenli
    expect(tuned.python).toContain(`extra_body={"normalize": False}`)
    expect(tuned.typescript).toContain("const extra = { normalize: false }")
    expect(tuned.typescript).toContain("  ...extra,")
    expectSafe(plain, TTS)
    expectSafe(tuned, TTS)
  })

  it("gerçek model adı her dilde; TypeScript dosyaya yazar", () => {
    const ex = speechExample(base, TTS, defaultSpeech())
    expect(JSON.parse(ex.curl.slice(ex.curl.indexOf("-d '") + 4, ex.curl.lastIndexOf("'"))).model).toBe(TTS)
    expect(ex.python).toContain(`model="${TTS}"`)
    expect(ex.typescript).toContain(`model: "${TTS}"`)
    expect(ex.typescript).toContain('fs.writeFileSync("ses.wav"')
  })

  it("gelişmiş hâl: biçim, hız, üslup ve Türkçe okunuş açıkça; normalize Python'da extra_body'de", () => {
    const ex = speechExample(base, TTS, defaultSpeech(), advancedSpeech())
    for (const field of ["response_format", "speed", "instructions", "normalize"]) {
      for (const code of Object.values(ex)) expect(code).toContain(field)
    }
    expect(ex.python).toContain(`extra_body={"normalize": True}`)
    expect(ex.python).not.toMatch(/^ {4}normalize=/m)
    expect(ex.typescript).not.toContain("@ts-expect-error")
    expect(ex.curl).toContain("-o ses.mp3")
    // Gelişmiş değerler veriden: başka biçim ve üslup verilince örnek onları yazar
    const other = speechExample(base, TTS, defaultSpeech(), { format: "flac", instructions: "Hızlı ve net" })
    expect(other.curl).toContain('"response_format": "flac"')
    expect(other.python).toContain('instructions="Hızlı ve net"')
    expect(other.typescript).toContain('fs.writeFileSync("ses.flac"')
  })
})

describe("transcriptionExample", () => {
  it("dil ve ipucu verildiyse eklenir", () => {
    const ex = transcriptionExample(base, STT, { language: "tr", prompt: "KVKK, SGK", verbose: false })
    expect(ex.curl).toContain("-F language=tr")
    expect(ex.python).toContain(`prompt="KVKK, SGK"`)
    expect(transcriptionExample(base, STT, { language: "", prompt: "", verbose: false }).curl).toContain(
      "-F file=@kayit.wav"
    )
    expectSafe(ex, STT)
  })

  it("TypeScript dosyayı akışla okur; verbose_json bölüm zamanlarını ister", () => {
    const ex = transcriptionExample(base, STT, { language: "tr", prompt: "", verbose: true })
    expect(ex.typescript).toContain('fs.createReadStream("kayit.wav")')
    expect(ex.curl).toContain("-F response_format=verbose_json")
    expect(ex.python).toContain('timestamp_granularities=["segment"]')
    expect(ex.typescript).toContain('response_format: "verbose_json"')
  })
})
