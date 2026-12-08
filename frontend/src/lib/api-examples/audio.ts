/** Ses örnekleri (MH): Ses stüdyosunun "Kodu göster" penceresi ve Modeller aynı üreticiden. Model: sunucunun verdiği
 * API adı (ses API'si alanı yok sayar, kullanılan model yanıtın X-Hisar-Model başlığında; docs/03). */
import { translate } from "@/lib/i18n"

import { curlAuth, curlJson, pyClient, type Snippets, shellQuote, str, tsClient } from "./snippet"

/** Stüdyonun seslendirme ayarları (genel API'deki /v1/audio/speech gövdesiyle aynı alanlar). */
export interface SpeechSettings {
  input: string
  voice: string
  speed: number
  normalize: boolean
}

/** Modeller'deki seslendirme örneğinin ayarları (stüdyonun varsayılanları). */
export const defaultSpeech = (): SpeechSettings => ({
  input: translate("Merhaba, size nasıl yardımcı olabilirim?"),
  voice: "default",
  speed: 1,
  normalize: true,
})

/** Seslendirmenin gelişmiş hâli: biçim ve üslup açıkça (hız ve Türkçe okunuş da yazılır). */
interface SpeechExtras {
  format: string
  instructions: string
}

/** Modeller'deki gelişmiş seslendirme örneğinin değerleri. */
export const advancedSpeech = (): SpeechExtras => ({
  format: "mp3",
  instructions: translate("Sakin ve sıcak bir tonla"),
})

const DEFAULT_FORMAT = "wav"
const AUDIO_FILE = "kayit.wav"
const pyBool = (v: boolean) => (v ? "True" : "False")
const tsImports = (base: string) => `import fs from "node:fs"\n\n${tsClient(base)}`

/** Seslendirme. Varsayılan ayarlar yazılmaz; `extras` verilirse biçim, hız, üslup ve Türkçe okunuş açıkça yazılır. */
export function speechExample(base: string, model: string, s: SpeechSettings, extras?: SpeechExtras): Snippets {
  const input = s.input || translate("Merhaba")
  const withSpeed = extras !== undefined || s.speed !== 1
  const withNormalize = extras !== undefined || !s.normalize
  const ext = extras?.format ?? DEFAULT_FORMAT
  const body: Record<string, unknown> = { model, input, voice: s.voice }
  if (extras) Object.assign(body, { response_format: extras.format, instructions: extras.instructions })
  if (withSpeed) body.speed = s.speed
  if (withNormalize) body.normalize = s.normalize
  const normalizeNote = translate("Türkçe okunuş (OpenAI dışı parametre)")
  return {
    curl: curlJson(base, "/audio/speech", body, ` \\\n  -o ses.${ext}`),
    python: [
      pyClient(base),
      "ses = client.audio.speech.create(",
      `    model=${str(model)},`,
      `    voice=${str(s.voice)},`,
      `    input=${str(input)},`,
      ...(extras
        ? [`    response_format=${str(extras.format)},`, `    instructions=${str(extras.instructions)},`]
        : []),
      ...(withSpeed ? [`    speed=${s.speed},`] : []),
      ...(withNormalize ? [`    extra_body={"normalize": ${pyBool(s.normalize)}},  # ${normalizeNote}`] : []),
      ")",
      `ses.write_to_file("ses.${ext}")`,
    ].join("\n"),
    typescript: [
      tsImports(base),
      ...(withNormalize ? [`// ${normalizeNote}`, `const extra = { normalize: ${s.normalize} }`, ""] : []),
      "const ses = await client.audio.speech.create({",
      `  model: ${str(model)},`,
      `  voice: ${str(s.voice)},`,
      `  input: ${str(input)},`,
      ...(extras ? [`  response_format: ${str(extras.format)},`, `  instructions: ${str(extras.instructions)},`] : []),
      ...(withSpeed ? [`  speed: ${s.speed},`] : []),
      ...(withNormalize ? ["  ...extra,"] : []),
      "})",
      `fs.writeFileSync("ses.${ext}", Buffer.from(await ses.arrayBuffer()))`,
    ].join("\n"),
  }
}

interface TranscriptionOptions {
  /** Dil kodu (ISO 639-1); boşsa model kendisi bulur. */
  language: string
  /** Yazım ipucu (özel adlar); boşsa yazılmaz. */
  prompt: string
  /** verbose_json: bölüm bölüm zaman damgalı çıktı. */
  verbose: boolean
}

/** Ses tanıma. */
export function transcriptionExample(
  base: string,
  model: string,
  { language, prompt, verbose }: TranscriptionOptions
): Snippets {
  const fields = [
    `-F model=${shellQuote(model)}`,
    ...(language ? [`-F language=${language}`] : []),
    ...(prompt ? [`-F prompt=${shellQuote(prompt)}`] : []),
    ...(verbose ? ["-F response_format=verbose_json", `-F "timestamp_granularities[]=segment"`] : []),
  ]
  return {
    curl: [
      `curl ${base}/audio/transcriptions \\`,
      `  ${curlAuth} \\`,
      `  -F file=@${AUDIO_FILE} \\`,
      ...fields.map((f, i) => `  ${f}${i < fields.length - 1 ? " \\" : ""}`),
    ].join("\n"),
    python: [
      pyClient(base),
      "sonuc = client.audio.transcriptions.create(",
      `    model=${str(model)},`,
      `    file=open("${AUDIO_FILE}", "rb"),`,
      ...(language ? [`    language=${str(language)},`] : []),
      ...(prompt ? [`    prompt=${str(prompt)},`] : []),
      ...(verbose ? [`    response_format="verbose_json",`, `    timestamp_granularities=["segment"],`] : []),
      ")",
      verbose
        ? 'for s in sonuc.segments or []:\n    print(f"{s.start:.1f}–{s.end:.1f}: {s.text}")'
        : "print(sonuc.text)",
    ].join("\n"),
    typescript: [
      tsImports(base),
      "const sonuc = await client.audio.transcriptions.create({",
      `  model: ${str(model)},`,
      `  file: fs.createReadStream("${AUDIO_FILE}"),`,
      ...(language ? [`  language: ${str(language)},`] : []),
      ...(prompt ? [`  prompt: ${str(prompt)},`] : []),
      ...(verbose ? [`  response_format: "verbose_json",`, `  timestamp_granularities: ["segment"],`] : []),
      "})",
      verbose
        ? "for (const s of sonuc.segments ?? []) console.log(`${s.start.toFixed(1)}–${s.end.toFixed(1)}: ${s.text}`)"
        : "console.log(sonuc.text)",
    ].join("\n"),
  }
}
