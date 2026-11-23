/** Tarayıcıda dosya indirme ve nesne adresi (S6: `createObjectURL` yalnızca burada). Bağımlılık yok (§6). */

/** Bellekteki içeriği dosya olarak indirir. */
export function downloadBlob(name: string, blob: Blob) {
  const url = URL.createObjectURL(blob)
  const a = Object.assign(document.createElement("a"), { href: url, download: name })
  a.click()
  URL.revokeObjectURL(url)
}

/** Önizleme ya da çalma için nesne adresi; işi bitince çağıran `URL.revokeObjectURL` ile bırakır. */
export const blobUrl = (blob: Blob) => URL.createObjectURL(blob)
