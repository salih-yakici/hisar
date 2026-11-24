/**
 * Üretilen değer kümesine anahtarlı harita (S18; ADR-094 ek 8). Eksik satır derleme hatasıdır. Kümede olmayan
 * (bekleyen) satır derlenir ama dönen haritaya girmez; sıra satırların yazıldığı sıradır.
 * `values`: üretilen `<ad>Values` dizisi (openapi-typescript `--enum-values`), elle liste değil.
 */
export function enumMap<A extends string>(values: ReadonlyArray<A>) {
  const known = new Set<string>(values)
  return <V, E extends A = A>(rows: Record<E, V> & Record<string, V>): Record<E, V> =>
    // Tek tip dönüşümü: rows E'nin bütün anahtarlarını içerir (derleyici denetledi); süzgeç yalnızca fazlayı atar
    Object.fromEntries(Object.entries(rows).filter(([key]) => known.has(key))) as Record<E, V>
}
