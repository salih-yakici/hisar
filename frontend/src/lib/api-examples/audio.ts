/** Stüdyonun seslendirme ayarları (genel API'deki /v1/audio/speech gövdesiyle aynı alanlar). */
export interface SpeechSettings {
  input: string
  voice: string
  speed: number
  normalize: boolean
}

/** "Kodu göster": stüdyodaki ayarların genel ses API'sindeki karşılığı (OpenAI uyumlu; anahtar yer tutucu). */
export function speechExamples(base: string, s: SpeechSettings) {
  const body: Record<string, unknown> = { input: s.input || "Merhaba", voice: s.voice }
  if (s.speed !== 1) body.speed = s.speed
  if (!s.normalize) body.normalize = false
  const json = JSON.stringify(body, null, 2)
  const extra = [
    ...(s.speed !== 1 ? [`    speed=${s.speed},`] : []),
    ...(!s.normalize ? [`    extra_body={"normalize": False},`] : []),
  ]
  return {
    curl: [
      `curl ${base}/audio/speech \\`,
      `  -H "Authorization: Bearer $HISAR_API_KEY" \\`,
      `  -H "Content-Type: application/json" \\`,
      `  -d '${json.replaceAll("'", "'\\''")}' \\`,
      `  -o ses.wav`,
    ].join("\n"),
    python: [
      "from openai import OpenAI",
      "",
      `client = OpenAI(base_url="${base}", api_key=HISAR_API_KEY)`,
      "audio = client.audio.speech.create(",
      `    model="tts",`,
      `    voice=${JSON.stringify(s.voice)},`,
      `    input=${JSON.stringify(s.input || "Merhaba")},`,
      ...extra,
      ")",
      `audio.write_to_file("ses.wav")`,
    ].join("\n"),
  }
}

export function transcriptionExamples(base: string, language: string, prompt: string) {
  const fields = [
    ...(language ? [`-F language=${language}`] : []),
    ...(prompt ? [`-F prompt=${JSON.stringify(prompt)}`] : []),
  ]
  const args = [
    ...(language ? [`    language=${JSON.stringify(language)},`] : []),
    ...(prompt ? [`    prompt=${JSON.stringify(prompt)},`] : []),
  ]
  return {
    curl: [
      `curl ${base}/audio/transcriptions \\`,
      `  -H "Authorization: Bearer $HISAR_API_KEY" \\`,
      `  -F file=@kayit.wav${fields.length ? " \\" : ""}`,
      ...fields.map((f, i) => `  ${f}${i < fields.length - 1 ? " \\" : ""}`),
    ].join("\n"),
    python: [
      "from openai import OpenAI",
      "",
      `client = OpenAI(base_url="${base}", api_key=HISAR_API_KEY)`,
      "result = client.audio.transcriptions.create(",
      `    model="stt",`,
      `    file=open("kayit.wav", "rb"),`,
      ...args,
      `    response_format="verbose_json",`,
      ")",
      "print(result.text)",
    ].join("\n"),
  }
}
