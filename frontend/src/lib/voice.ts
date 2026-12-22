/** Ses sabitleri (portal ve sesli görüşme aynı değeri kullanır). */

/** Kurumun varsayılan ses kimliği (sunucudaki `DEFAULT_VOICE` ile aynı). Örneksizdir: model her istekte başka
 * konuşmacı üretir; görüşmede kullanılmaz (GSS), yalnızca ses stüdyosu ve dış ses API'sinde kalır. */
export const DEFAULT_VOICE = "default"

/** Görüşme sesi (sunucudaki `CALL_VOICE` ile aynı, GSS): genel sohbetin ve yeni ses kanalının varsayılanı. */
export const CALL_VOICE = "duru"

/** Konuşma tanıma ve mikrofon akışının örnekleme hızı (Hz). */
export const SPEECH_SAMPLE_RATE = 16_000
