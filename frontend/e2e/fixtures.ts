/** E2E test dosyaları. Taranmış PDF: yalnızca resim, metin katmanı yok (backend testleriyle aynı yapı). */
import { crc32, deflateRawSync, deflateSync } from "node:zlib"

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

/** Zip bombası (güvenlik incelemesi 2026-10): ~300 KB docx, açılınca 300 MB. Sunucu açmadan reddetmeli. */
export function zipBombDocx(): Buffer {
  const entries = [
    { name: "[Content_Types].xml", data: Buffer.from("<Types/>") },
    { name: "word/document.xml", data: Buffer.alloc(300 * 1024 * 1024, 48) },
  ]
  const locals: Buffer[] = []
  const centrals: Buffer[] = []
  let offset = 0
  for (const { name, data } of entries) {
    const packed = deflateRawSync(data)
    const fname = Buffer.from(name)
    const fields = (h: Buffer, at: number) => {
      h.writeUInt16LE(8, at) // deflate
      h.writeUInt32LE(crc32(data), at + 6)
      h.writeUInt32LE(packed.length, at + 10)
      h.writeUInt32LE(data.length, at + 14)
      h.writeUInt16LE(fname.length, at + 18)
    }
    const local = Buffer.alloc(30)
    local.writeUInt32LE(0x04034b50, 0)
    local.writeUInt16LE(20, 4)
    fields(local, 8)
    const central = Buffer.alloc(46)
    central.writeUInt32LE(0x02014b50, 0)
    central.writeUInt16LE(20, 4)
    central.writeUInt16LE(20, 6)
    fields(central, 10)
    central.writeUInt32LE(offset, 42)
    locals.push(local, fname, packed)
    centrals.push(central, fname)
    offset += 30 + fname.length + packed.length
  }
  const dir = Buffer.concat(centrals)
  const end = Buffer.alloc(22)
  end.writeUInt32LE(0x06054b50, 0)
  end.writeUInt16LE(entries.length, 8)
  end.writeUInt16LE(entries.length, 10)
  end.writeUInt32LE(dir.length, 12)
  end.writeUInt32LE(offset, 16)
  return Buffer.concat([...locals, dir, end])
}
