/** Bağlı sistemden dönüş (ADR-072): sonucu bildirir ve sorguyu temizler (yenilemede tekrar görünmesin). */
import { useEffect } from "react"
import { toast } from "sonner"
import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { translate } from "@/lib/i18n"
import { currentPath } from "./api"

export function useAccountLinkResult() {
  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const result = params.get("account")
    if (!result) return
    if (result === "connected") toast.success(translate("Hesabın bağlandı. İsteğini yineleyebilirsin."))
    else toast.error(errorMessage(new ApiError(400, params.get("code") ?? "mcp_oauth_exchange_failed", null)))
    window.history.replaceState(window.history.state, "", currentPath())
  }, [])
}
