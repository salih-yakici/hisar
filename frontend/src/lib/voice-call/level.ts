/** Ses seviyesi (sesli görüşme animasyonu): örneklerin RMS'i desibele, -60…-10 dB aralığı 0…1'e. Konuşma tipik
 * olarak -35…-15 dB; sessizlik ve uğultu 0'a yakın kalır. */
const FLOOR_DB = -60
const CEIL_DB = -10

export function levelOf(samples: ArrayLike<number>, scale = 1): number {
  const n = samples.length
  if (!n) return 0
  let sum = 0
  for (let i = 0; i < n; i++) {
    const v = samples[i] / scale
    sum += v * v
  }
  const rms = Math.sqrt(sum / n)
  if (rms <= 0) return 0
  const db = 20 * Math.log10(rms)
  return Math.min(1, Math.max(0, (db - FLOOR_DB) / (CEIL_DB - FLOOR_DB)))
}

/** Animasyonda yumuşatma: yükselişte hızlı, düşüşte yavaş (titremesin). */
export function smoothLevel(prev: number, next: number): number {
  return next > prev ? prev + (next - prev) * 0.6 : prev + (next - prev) * 0.15
}
