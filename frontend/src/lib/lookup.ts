/**
 * Sunucudan gelen anahtarla etiket / ton haritası araması (S9): harita `as const` ve anahtar kümesi tipli kalır;
 * bilinmeyen anahtar (yeni sunucu değeri) `undefined` döner, çağıran yedeğe düşer.
 */
export function lookup<M extends object>(map: M, key: string | null | undefined): M[keyof M] | undefined {
  return key != null && Object.hasOwn(map, key) ? map[key as keyof M] : undefined
}
