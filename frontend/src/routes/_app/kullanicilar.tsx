import { createFileRoute } from "@tanstack/react-router"

import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { UsersPanel } from "@/features/users/components/users-panel"

export const Route = createFileRoute("/_app/kullanicilar")({
  component: UsersPage,
})

function UsersPage() {
  const me = useMe()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Kullanıcılar" description="Kurumundaki kişiler, rolleri ve grupları." />
      <UsersPanel actorRole={me.role} actorEmail={me.email} />
    </div>
  )
}
