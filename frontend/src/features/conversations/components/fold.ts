/** Türkçe büyük / küçük harf ve aksan duyarsız karşılaştırma için (arama). */
export function fold(text: string): string {
  return text.toLocaleLowerCase("tr").normalize("NFD").replace(/\p{M}/gu, "").replace(/ı/g, "i")
}
