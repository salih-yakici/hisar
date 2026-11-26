import { useId } from "react"

/** Fabreon işareti — "Katman-F" (ADR-090 Ek 5): gece laciverti karoda, turkuaz kenarlı, soldan hizalı kısalan üç çubuk;
 * hem F harfi hem üst üste katmanlar. Çubuklar üstten alta lime, turkuaz, magenta. Dekoratif; yanında her zaman
 * "Fabreon" yazısı vardır. */
export function FabreonMark({ size = 36, className }: { size?: number; className?: string }) {
  const tile = `${useId()}-tile`
  return (
    <svg aria-hidden width={size} height={size} viewBox="0 0 64 64" className={className}>
      <defs>
        <linearGradient id={tile} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#0B3A4A" />
          <stop offset="1" stopColor="#062634" />
        </linearGradient>
      </defs>
      <rect
        x="2"
        y="2"
        width="60"
        height="60"
        rx="16"
        fill={`url(#${tile})`}
        stroke="#08D1D1"
        strokeOpacity={0.6}
        strokeWidth={1.5}
      />
      <rect x="16" y="16" width="32" height="8" rx="4" fill="#C6FF3A" />
      <rect x="16" y="28" width="22" height="8" rx="4" fill="#08D1D1" />
      <rect x="16" y="40" width="10" height="8" rx="4" fill="#C91268" />
    </svg>
  )
}
