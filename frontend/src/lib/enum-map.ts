/**
 * Üretilen değer kümesine anahtarlı harita (S18; ADR-094 ek 8). Eksik satır derleme hatasıdır. Kümede olmayan
 * (bekleyen) satır derlenir ama dönen haritaya girmez; sıra satırların yazıldığı sıradır.
 * `values`: üretilen `<ad>Values` dizisi (openapi-typescript `--enum-values`), elle liste değil. Satır içi `(…) | null`
 * alanlarının `*AnyOf0Values` dizisinde null eşleme anahtarı sayılmaz (K9): harita null satırı istemez, null ile
 * indekslenemez; boş durum kullanım yerinde denetlenir.
 */
export function enumMap<A extends string>(values: ReadonlyArray<A | null>) {
  const known = new Set<string>(nonNullValues(values))
  return <V, E extends A = A>(rows: Record<E, V> & Record<string, V>): Record<E, V> =>
    // Tek tip dönüşümü: rows E'nin bütün anahtarlarını içerir (derleyici denetledi); süzgeç yalnızca fazlayı atar
    // eslint-disable-next-line @typescript-eslint/no-unsafe-type-assertion -- izin (ADR-094 ek 10): satırları derleyici denetledi, süzgeç yalnızca fazlayı atar
    Object.fromEntries(Object.entries(rows).filter(([key]) => known.has(key))) as Record<E, V>
}

/** Üretilen dizideki null üyeyi atar (satır içi `(…) | null` alanlarının `*AnyOf0Values` dizisi); `as` yok. */
export function nonNullValues<A extends string>(values: ReadonlyArray<A | null>): A[] {
  return values.filter((v): v is A => v !== null)
}
