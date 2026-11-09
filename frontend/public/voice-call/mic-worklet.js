/**
 * Sesli dene (SES S6, ADR-089 eki): mikrofon AudioWorklet'i. Bağlamın örnekleme hızındaki sesi 16 kHz'e indirir
 * (doğrusal ara değer), 20 ms'lik (320 örnek) 16 bit PCM parçalar hâlinde ana iş parçacığına verir.
 * Portalın kendi kökeninden yüklenir (CSP script-src 'self'; blob: gerekmez).
 */
const TARGET_RATE = 16000
const CHUNK = 320

class MicProcessor extends AudioWorkletProcessor {
  constructor() {
    super()
    this.step = sampleRate / TARGET_RATE
    this.pos = 0
    this.prev = 0
    this.out = new Int16Array(CHUNK)
    this.filled = 0
  }

  process(inputs) {
    const input = inputs[0] && inputs[0][0]
    if (!input) return true
    // pos: bir önceki bloğun son örneğine göre konum (-1 ile 0 arası önceki örnek, 0.. bu blok)
    while (this.pos < input.length) {
      const i = Math.floor(this.pos)
      const frac = this.pos - i
      const a = i < 0 ? this.prev : input[i]
      const b = i + 1 < input.length ? input[i + 1] : input[input.length - 1]
      const v = Math.max(-1, Math.min(1, a + (b - a) * frac))
      this.out[this.filled++] = v < 0 ? v * 0x8000 : v * 0x7fff
      if (this.filled === CHUNK) {
        const chunk = this.out.buffer.slice(0)
        this.port.postMessage(chunk, [chunk])
        this.filled = 0
      }
      this.pos += this.step
    }
    this.pos -= input.length
    this.prev = input[input.length - 1]
    return true
  }
}

registerProcessor("hisar-mic", MicProcessor)
