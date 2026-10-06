import { LogOutIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { useOpsLogout, useOpsMe } from "../hooks"

/** Operatör kimliği + çıkış (Keycloak oturumu da kapanır: id_token_hint). */
export function OpsUserMenu() {
  const { t } = useTranslation()
  const me = useOpsMe()
  const logout = useOpsLogout()
  return (
    <div className="flex items-center gap-2">
      <span className="hidden max-w-56 truncate text-sm text-muted-foreground sm:inline" translate="no">
        {me.data?.email}
      </span>
      <Button variant="ghost" size="sm" disabled={logout.isPending} onClick={() => logout.mutate()}>
        <LogOutIcon aria-hidden />
        {t("Çıkış")}
      </Button>
    </div>
  )
}
