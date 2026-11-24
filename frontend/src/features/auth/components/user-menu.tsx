import { Link } from "@tanstack/react-router"
import { LinkIcon, LogOutIcon, UserIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { roleValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { useLogout } from "../hooks/use-logout"
import { useMe } from "../hooks/use-me"

const ROLE_LABEL = enumMap(roleValues)<string>({ owner: k("Sahip"), admin: k("Yönetici"), member: k("Üye") })

export function UserMenu() {
  const me = useMe()
  const logout = useLogout()
  const { t } = useTranslation()
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" aria-label={t("Hesap")} className="size-11 md:size-9">
          <UserIcon aria-hidden />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-56">
        <DropdownMenuLabel className="flex flex-col gap-0.5 font-normal">
          <span className="truncate" translate="no">
            {me.email}
          </span>
          {me.tenant && (
            <span className="text-xs text-muted-foreground">
              {me.tenant.name}
              {me.role && ` · ${t(ROLE_LABEL[me.role])}`}
            </span>
          )}
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        {me.tenant && (
          <DropdownMenuItem asChild>
            <Link to="/accounts">
              <LinkIcon aria-hidden /> {t("Bağlı hesaplarım")}
            </Link>
          </DropdownMenuItem>
        )}
        <DropdownMenuItem disabled={logout.isPending} onSelect={() => logout.mutate()}>
          <LogOutIcon aria-hidden /> {t("Çıkış yap")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
