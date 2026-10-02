import { createFileRoute } from "@tanstack/react-router"

import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"

export const Route = createFileRoute("/_app/kullanicilar")({
  component: () => (
    <>
      <PageHeader title="Kullanıcılar" description="Kurumundaki kişiler, rolleri ve grupları." />
      <LoadingSkeleton />
    </>
  ),
})
