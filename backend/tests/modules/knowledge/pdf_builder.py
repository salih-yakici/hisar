"""Testler için en küçük PDF üreticisi (bağımlılık yok). Metin: Helvetica (yalnızca ASCII)."""
from __future__ import annotations

import zlib


def _pdf(objects: list[bytes]) -> bytes:
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def _stream(data: bytes, extra: str = "") -> bytes:
    return f"<< /Length {len(data)} {extra}>>\nstream\n".encode() + data + b"\nendstream"


def text_pdf(pages: list[list[tuple]]) -> bytes:
    """pages: her sayfa için satırlar, yukarıdan aşağı. Satır: (punto, metin) | (punto, metin, x) |
    (punto, [(punto, parça), …], x) — aynı satırda farklı punto (ör. dipnot üst simgesi) |
    (punto, metin, x, y) — sabit konum (ör. sayfa altındaki numara)."""
    n = len(pages)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(n))
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode(),
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]

    def esc(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    for i, lines in enumerate(pages):
        y, ops = 780, []
        for item in lines:
            size, text = item[0], item[1]
            x = item[2] if len(item) > 2 else 50
            at = item[3] if len(item) > 3 else y
            segments = text if isinstance(text, list) else [(size, text)]
            cursor = x
            for seg_size, seg in segments:
                ops.append(f"BT /F1 {seg_size} Tf {cursor} {at} Td ({esc(seg)}) Tj ET")
                cursor += len(seg) * seg_size * 0.5 + 1
            if len(item) <= 3:
                y -= size + 10
        content = "\n".join(ops).encode()
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Contents {5 + 2 * i} 0 R "
                       f"/Resources << /Font << /F1 3 0 R >> >> >>".encode())
        objects.append(_stream(content))
    return _pdf(objects)


def scanned_pdf() -> bytes:
    """Yalnızca resim içeren sayfa (taranmış belge benzeri), metin katmanı yok."""
    pixels = zlib.compress(bytes([128]) * 64 * 64)
    image = _stream(pixels, "/Type /XObject /Subtype /Image /Width 64 /Height 64 /ColorSpace /DeviceGray "
                            "/BitsPerComponent 8 /Filter /FlateDecode ")
    content = b"q 500 0 0 700 50 80 cm /Im1 Do Q"
    return _pdf([b"<< /Type /Catalog /Pages 2 0 R >>",
                 b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                 b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Contents 4 0 R "
                 b"/Resources << /XObject << /Im1 5 0 R >> >> >>",
                 _stream(content), image])
