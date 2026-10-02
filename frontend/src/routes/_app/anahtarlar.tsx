import { createFileRoute } from "@tanstack/react-router"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"

export const Route = createFileRoute("/_app/anahtarlar")({
  component: () => (
    <>
      <PageHeader title="API anahtarları" description="Uygulamanı platforma bağlayan anahtarlar." />
      <EmptyState
        description="Uygulamandan model çağırmak için bir anahtar gerekir. Anahtar oluşturulduğunda yalnızca bir kez gösterilir."
        action={<Button>İlk anahtarını oluştur</Button>}
      />
    </>
  ),
})
