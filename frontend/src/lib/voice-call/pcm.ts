/** Gelen PCM (16 bit little-endian, tek kanal) → çalınacak örnekler (-1…1). protobuf çözücüsü ses alanını gelen
 * mesajın içinden görünüm olarak verir; başlık uzunluğu (artan çerçeve numarası) değiştikçe görünüm tek sayılı bir
 * bayttan başlayabilir. `Int16Array` bu durumda hata verir ve ses hiç çalınmaz: DataView hizadan bağımsız okur. */
export function pcmToFloat(pcm: Uint8Array): Float32Array<ArrayBuffer> {
  const n = Math.floor(pcm.byteLength / 2)
  const view = new DataView(pcm.buffer, pcm.byteOffset, n * 2)
  const out = new Float32Array(n)
  for (let i = 0; i < n; i++) out[i] = view.getInt16(i * 2, true) / 0x8000
  return out
}
