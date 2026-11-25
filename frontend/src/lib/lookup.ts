/**
 * Sunucudan ya da tarayıcıdan gelen değerin tipli denetimi (S9; ADR-094 ek 10): `as` yerine tip yüklemi.
 */

/**
 * Sunucudan gelen anahtarla etiket / ton haritası araması: harita `as const` ve anahtar kümesi tipli kalır;
 * bilinmeyen anahtar (yeni sunucu değeri) `undefined` döner, çağıran yedeğe düşer.
 */
export function lookup<V>(map: Readonly<Record<string, V>>, key: string | null | undefined): V | undefined {
  return key != null && Object.hasOwn(map, key) ? map[key] : undefined
}

/** Değer, verilen değer kümesinin bir üyesi mi (seçim / giriş değeri → birleşim tipi). */
export function oneOf<A extends string>(values: readonly A[], value: string | null | undefined): value is A {
  return values.some((v) => v === value)
}

/** Düz nesne mi (dizi ve null değil): bilinmeyen JSON'da alan okumadan önce. */
export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
}

/** Tipli haritanın (`enumMap` ya da `as const`) anahtarları, yazıldığı sırayla: anahtar kümesi haritanın tipidir. */
export function keysOf<K extends string>(map: Readonly<Record<K, unknown>>): K[] {
  return Object.keys(map).filter((key): key is K => Object.hasOwn(map, key))
}
