import { k, translate } from "@/lib/i18n"

/** Ajan katmanının yakaladığı sorunlar (DG; koşu izindeki neden adı → Türkçe). Değerlendirme ve sağlık kartı ortak. */
const PROBLEMS: Record<string, string> = {
  empty: k("boş cevap"),
  invalid_args: k("geçersiz araç argümanı"),
  empty_final: k("tur sınırında boş cevap"),
  fabricated_file: k("üretilmemiş dosyaya bağlantı"),
  fabricated_approval: k("araç çağırmadan onay isteme"),
  fabricated_write: k("işlem yapılmadan yapıldı deme"),
  announced_action: k("yapacağını söyleyip yapmama"),
}

export function problemLabel(reason: string): string {
  return PROBLEMS[reason] ? translate(PROBLEMS[reason]) : reason
}
