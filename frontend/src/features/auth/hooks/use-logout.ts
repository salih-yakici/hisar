import { useMutation } from "@tanstack/react-query"

import { logout } from "../api"

/** Portal oturumu silinir, Keycloak çıkışına tam sayfa gidilir (id_token_hint ile, docs/03). */
export function useLogout() {
  return useMutation({
    mutationFn: logout,
    onSuccess: ({ logout_url }) => window.location.assign(logout_url),
  })
}
