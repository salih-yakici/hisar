/** Asistanlar listesinin anahtarları: asistan, analitik, değerlendirme ve kurum ayarı geçersiz kılmaları aynı kökten. */
export const assistantsKeys = {
  all: ["assistants"] as const,
  usage: ["assistants", "usage"] as const,
  usageOf: (slug: string, start: string, end: string) => ["assistants", "usage", slug, start, end] as const,
}
