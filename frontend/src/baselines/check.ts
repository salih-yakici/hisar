/**
 * Taban listesi karşılaştırıcısı (ANAYASA §15, ADR-094) — backend `tests/baseline.py`'nin karşılığı.
 *
 * Taban `src/baselines/<kural>.json`: `{"dosya": {"öğe": sayı}}`, anahtarlar sıralı. Bulunan küme tabanla tam
 * eşit olmalı: yeni ihlal de, giderilmiş ama tabandan silinmemiş ihlal de farktır (cırcır). Taban yalnızca küçülür;
 * boşalınca dosya silinir ve kural tam yasak olur.
 */
export interface Hit {
  file: string
  item: string
}

export type Baseline = Record<string, Record<string, number>>

const stored = import.meta.glob<Baseline>("./*.json", { eager: true, import: "default" })

/** İhlalleri dosya → öğe → sayı biçiminde, sıralı toplar. */
export function tally(hits: readonly Hit[]): Baseline {
  const out: Baseline = {}
  for (const { file, item } of [...hits].sort((a, b) => (a.file + a.item).localeCompare(b.file + b.item, "en"))) {
    out[file] ??= {}
    out[file][item] = (out[file][item] ?? 0) + 1
  }
  return out
}

/** Kayıtlı taban; dosyası yoksa boş (kural tam yasak). */
export function baselineOf(name: string): Baseline {
  return stored[`./${name}.json`] ?? {}
}

/**
 * Bulunan ihlallerle taban arasındaki fark; boş dizi = tam eşit.
 * "yeni" satırı yeni ihlaldir (düzelt); "eskimiş" satırı giderilmiş ihlaldir (tabandan sil).
 */
export function baselineDiff(name: string, hits: readonly Hit[]): string[] {
  const found = tally(hits)
  const base = baselineOf(name)
  const diff: string[] = []
  for (const file of new Set([...Object.keys(found), ...Object.keys(base)])) {
    for (const item of new Set([...Object.keys(found[file] ?? {}), ...Object.keys(base[file] ?? {})])) {
      const now = found[file]?.[item] ?? 0
      const was = base[file]?.[item] ?? 0
      if (now > was) diff.push(`yeni: ${file} › ${item} (${was} → ${now})`)
      if (now < was) diff.push(`eskimiş, tabandan sil: ${file} › ${item} (${was} → ${now})`)
    }
  }
  return diff.sort()
}
