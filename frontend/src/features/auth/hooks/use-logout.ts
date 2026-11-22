import { useMutation } from "@tanstack/react-query"

import { clearAllSessions } from "@/lib/session-state"
import { logout } from "../api"

/** Portal oturumu silinir, sekmedeki oturum taslakları silinir (DZ3 B6), Keycloak çıkışına tam sayfa gidilir
 * (id_token_hint ile, docs/03). */
export function useLogout() {
  return useMutation({
    mutationFn: logout,
    onSuccess: ({ logout_url }) => {
      clearAllSessions()
      window.location.assign(logout_url)
    },
  })
}
