/** Operatör konsolu yalnızca ops ana makinesinde (ADR-029). Aynı SPA derlemesi; /api orada ops-api'ye gider. Müşteri
 * portalında /yonetim yolu bulunamaz. Ad derlemede .env'deki OPS_HOST'tan gelir (üretim: hisarops.bulutpark.cloud);
 * verilmezse yerel kural `ops.` öneki (ops.localhost). DP 2026-10-16: üretim adı `ops.` ile başlamıyordu. */
const OPS_HOST: string = (import.meta.env.VITE_OPS_HOST ?? "").toLowerCase()

export const isOpsHost = (host: string = window.location.hostname, opsHost: string = OPS_HOST) =>
  opsHost ? host.toLowerCase() === opsHost : host.startsWith("ops.")
