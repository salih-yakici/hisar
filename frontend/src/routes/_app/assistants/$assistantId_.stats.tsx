import { createFileRoute, redirect } from "@tanstack/react-router"

import { assistantQueryOptions } from "@/features/assistants/api"

/** Eski asistan istatistiği adresi: Analitik'in asistan görünümüne taşındı (tek yer). */
export const Route = createFileRoute("/_app/assistants/$assistantId_/stats")({
  beforeLoad: async ({ context, params }) => {
    const assistant = await context.queryClient.ensureQueryData(assistantQueryOptions(params.assistantId))
    throw redirect({ to: "/analytics", search: { assistant: assistant.slug }, replace: true })
  },
})
