/** E2E test dosyaları. Taranmış PDF: yalnızca resim, metin katmanı yok (backend testleriyle aynı yapı). */
import { deflateSync } from "node:zlib"

function pdf(objects: Buffer[]): Buffer {
  const parts: Buffer[] = [Buffer.from("%PDF-1.4\n")]
  const offsets: number[] = []
  let length = parts[0].length
  objects.forEach((body, i) => {
    offsets.push(length)
    const chunk = Buffer.concat([Buffer.from(`${i + 1} 0 obj\n`), body, Buffer.from("\nendobj\n")])
    parts.push(chunk)
    length += chunk.length
  })
  const xref = length
  const table = offsets.map((o) => `${String(o).padStart(10, "0")} 00000 n \n`).join("")
  parts.push(
    Buffer.from(
      `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${table}` +
        `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`
    )
  )
  return Buffer.concat(parts)
}

const stream = (data: Buffer, extra = "") =>
  Buffer.concat([Buffer.from(`<< /Length ${data.length} ${extra}>>\nstream\n`), data, Buffer.from("\nendstream")])

export function scannedPdfBytes(): Buffer {
  const pixels = deflateSync(Buffer.alloc(64 * 64, 128))
  return pdf([
    Buffer.from("<< /Type /Catalog /Pages 2 0 R >>"),
    Buffer.from("<< /Type /Pages /Kids [3 0 R] /Count 1 >>"),
    Buffer.from(
      "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Contents 4 0 R /Resources << /XObject << /Im1 5 0 R >> >> >>"
    ),
    stream(Buffer.from("q 500 0 0 700 50 80 cm /Im1 Do Q")),
    stream(
      pixels,
      "/Type /XObject /Subtype /Image /Width 64 /Height 64 /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode "
    ),
  ])
}
