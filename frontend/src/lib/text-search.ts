/** Arama: Türkçe büyük / küçük harf ve aksan duyarsız; sorgunun her sözcüğü metinde geçmeli. */
export function fold(text: string): string {
  return text.toLocaleLowerCase("tr").normalize("NFD").replace(/\p{M}/gu, "").replace(/ı/g, "i")
}

export function matches(query: string, ...fields: (string | null | undefined)[]): boolean {
  const words = fold(query).split(/\s+/).filter(Boolean)
  if (!words.length) return true
  const hay = fold(fields.filter(Boolean).join(" "))
  return words.every((w) => hay.includes(w))
}
