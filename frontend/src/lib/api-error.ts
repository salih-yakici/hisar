/** API hatası — veri çekmez; bileşenler güvenle import edebilir (ANAYASA §4.1 kural 2). */
export class ApiError extends Error {
  readonly code: string
  readonly status: number
  readonly requestId: string | null
  readonly details: { field: string; issue: string }[]
  /** Sunucunun iletisi (HTTP gövdesi ya da akış hata olayı). Kullanıcıya gösterilmez; yalnızca `lib/errors.ts`
   * ayrıntıyla işaretlenmiş kodda (kurumun ret metni, KYR) okur. */
  readonly serverMessage: string | null

  constructor(
    status: number,
    code: string,
    requestId: string | null,
    details: ApiError["details"] = [],
    serverMessage: string | null = null
  ) {
    super(code)
    this.name = "ApiError"
    this.status = status
    this.code = code
    this.requestId = requestId
    this.details = details
    this.serverMessage = serverMessage
  }
}
