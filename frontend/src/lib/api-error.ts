/** API hatası — veri çekmez; bileşenler güvenle import edebilir (docs/14 › Frontend kural 2). */
export interface ApiErrorBody {
  error: { code: string; message: string; request_id: string; details?: { field: string; issue: string }[] }
}

export class ApiError extends Error {
  readonly code: string
  readonly status: number
  readonly requestId: string | null
  readonly details: { field: string; issue: string }[]

  constructor(status: number, code: string, requestId: string | null, details: ApiError["details"] = []) {
    super(code)
    this.name = "ApiError"
    this.status = status
    this.code = code
    this.requestId = requestId
    this.details = details
  }
}
