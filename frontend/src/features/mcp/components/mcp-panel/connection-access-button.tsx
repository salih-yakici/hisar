import { useState } from "react"
import { UsersIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { UseGroupsDialog } from "@/components/shared/access-levels-parts"
import { Button } from "@/components/ui/button"
import { useUpdateConnectionAccess } from "@/features/mcp/hooks/use-mcp"
import type { McpConnection } from "@/features/mcp/types"

/** Bağlantının "Kullananlar"ı (YT3 K9): grubu dışındaki kişinin sohbet, görev ve sesli görüşmesinde araçlar yok. */
export function ConnectionAccessButton({ connection }: { connection: McpConnection }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const save = useUpdateConnectionAccess()
  return (
    <>
      <Button
        size="sm"
        variant="ghost"
        onClick={() => setOpen(true)}
        aria-label={t("{{name}} bağlantısını kullananlar", { name: connection.name })}
      >
        <UsersIcon aria-hidden /> {t("Kullananlar")}
      </Button>
      <UseGroupsDialog
        open={open}
        onOpenChange={setOpen}
        title={t("“{{name}}” bağlantısını kullananlar", { name: connection.name })}
        description={t(
          "Seçtiğin grupların dışındaki kişilerin sohbetinde, görevinde ve sesli görüşmesinde bu bağlantının araçları asistana verilmez. Gruba açık bağlantı API anahtarıyla kullanılmaz."
        )}
        initial={connection.allowed_groups ?? []}
        pending={save.isPending}
        onSave={async (groups) => {
          await save.mutateAsync({ id: connection.id, groups })
          toast.success(t("“{{name}}” erişimi kaydedildi.", { name: connection.name }))
        }}
      />
    </>
  )
}
