/**
 * Görünmeyen ve yazı yönünü değiştiren karakterler görünür işaretle (KAY K12): araç girdisi ve sonucu dışarıdan gelir;
 * gizli metin ya da ters çevrilmiş ad düz metinde de yanıltır. Satır sonu, sekme ve emojiyi kuran birleştiriciler
 * (ZWJ, U+FE0F) olduğu gibi kalır.
 */
const KEPT =
  /[\n\t]|(?<=\p{Emoji})\u{FE0F}|(?<=[\p{Extended_Pictographic}\p{Emoji_Modifier}\u{FE0F}])\u{200D}(?=\p{Extended_Pictographic})/u
const HIDDEN = /[\p{Cc}\p{Cf}\p{Zl}\p{Zp}\p{Variation_Selector}\u{34F}\u{115F}\u{1160}\u{2800}\u{3164}\u{FFA0}]/u
const PATTERN = new RegExp(`(${KEPT.source})|${HIDDEN.source}`, "gu")

export const visibleText = (text: string): string =>
  text.replaceAll("\r\n", "\n").replace(PATTERN, (char: string, kept?: string) => kept ?? `[U+${hex(char)}]`)

const hex = (char: string) => (char.codePointAt(0) ?? 0).toString(16).toUpperCase().padStart(4, "0")
