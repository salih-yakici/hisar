import { useId } from "react"

/** Fabreon işareti — "Katman-F": mavi karoda soldan hizalı, kısalan üç çubuk; hem F harfi hem üst üste katmanlar
 * (en üstteki iris: agent katmanı). Dekoratif; yanında her zaman "Fabreon" yazısı vardır. */
export function FabreonMark({ size = 36, className }: { size?: number; className?: string }) {
  const id = useId()
  const tile = `${id}-tile`
  const iris = `${id}-iris`
  return (
    <svg aria-hidden width={size} height={size} viewBox="0 0 64 64" className={className}>
      <defs>
        <linearGradient id={tile} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#105BFF" />
          <stop offset="1" stopColor="#3B7BFF" />
        </linearGradient>
        <linearGradient id={iris} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#5EEAD4" />
          <stop offset="1" stopColor="#8B5CF6" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="60" height="60" rx="16" fill={`url(#${tile})`} />
      <rect x="16" y="16" width="32" height="8" rx="4" fill={`url(#${iris})`} />
      <rect x="16" y="28" width="22" height="8" rx="4" fill="#fff" fillOpacity={0.92} />
      <rect x="16" y="40" width="10" height="8" rx="4" fill="#fff" fillOpacity={0.55} />
    </svg>
  )
}
