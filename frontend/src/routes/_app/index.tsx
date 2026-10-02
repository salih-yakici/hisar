import { createFileRoute } from "@tanstack/react-router"

import { PageHeader } from "@/components/shared/page-header"

export const Route = createFileRoute("/_app/")({
  component: () => <PageHeader title="Genel bakış" description="Kurumunun durumu ve kısıtları." />,
})
