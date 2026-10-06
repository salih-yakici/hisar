/** Operatör konsolu yalnızca ops ana makinesinde (ADR-029): ops.localhost, ops.<alan adı>. Aynı SPA derlemesi;
 * /api orada ops-api'ye gider. Müşteri portalında /yonetim yolu bulunamaz. */
export const isOpsHost = (host: string = window.location.hostname) => host.startsWith("ops.")
