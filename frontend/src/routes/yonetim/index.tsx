import { createFileRoute, redirect } from "@tanstack/react-router"

import { opsMeQueryOptions } from "@/features/ops/api"
import { OPERATOR_ROLE } from "@/features/ops/hooks"

/** Konsolun girişi: operatör başvurulara, katalog editörü (SK) şablonlara. */
export const Route = createFileRoute("/yonetim/")({
  beforeLoad: async ({ context }) => {
    const me = await context.queryClient.ensureQueryData(opsMeQueryOptions)
    throw redirect({ to: me.roles?.includes(OPERATOR_ROLE) ? "/yonetim/basvurular" : "/yonetim/sablonlar" })
  },
})
