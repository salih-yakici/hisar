/** Kırmızı örnek: kural geçici dizinde ihlalli bir ağaçla da ölçülür (ADR-094); depo ağacına dosya yazılmaz. */
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { dirname, join } from "node:path"

/** `files` (src köküne göre yol → içerik) ile geçici bir kök kurar, `fn`'i çalıştırır ve dizini siler. */
export function inSample<T>(files: Record<string, string>, fn: (root: string) => T): T {
  const root = mkdtempSync(join(tmpdir(), "hisar-rule-"))
  try {
    for (const [rel, text] of Object.entries(files)) {
      mkdirSync(dirname(join(root, rel)), { recursive: true })
      writeFileSync(join(root, rel), text)
    }
    return fn(root)
  } finally {
    rmSync(root, { recursive: true, force: true })
  }
}
