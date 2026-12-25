import { useState } from "react"
import { Controller, useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { CollectionPicker } from "@/components/shared/collection-picker"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { applyServerError } from "@/lib/form-errors"
import { useCollectionChoices } from "@/lib/collections/hooks"
import { useCreateAssistant } from "../hooks/use-assistants"
import { forkSchema, type ForkValues } from "../schemas"
import type { Template } from "../types"
import {
  ReadinessList,
  useTemplateReadiness,
  type ReadinessEnv,
} from "@/features/assistants/components/template-readiness-parts"
import { InlineError } from "@/components/shared/inline-error"

/** "Kullan" → üç tık: ad, koleksiyonlar, oluştur (docs/10 › Katalog). Talimat sonra, düzenleme ekranında. */
export function ForkDialog({
  template,
  env,
  onOpenChange,
}: {
  template: Template | null
  env: ReadinessEnv
  onOpenChange: (o: boolean) => void
}) {
  return (
    <Dialog open={template !== null} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto">
        {template && <ForkForm template={template} env={env} onDone={() => onOpenChange(false)} />}
      </DialogContent>
    </Dialog>
  )
}

function ForkForm({ template, env, onDone }: { template: Template; env: ReadinessEnv; onDone: () => void }) {
  const { t } = useTranslation()
  const create = useCreateAssistant()
  // Koleksiyon seçicideki erişim grubu rozeti: API'den gelen istek bağlı koleksiyonun hepsinde arar; portal
  // kullanıcısı yalnızca kendi gruplarının gördüğünde.
  const collections = useCollectionChoices()
  const navigate = useNavigate()
  // Önce ihtiyaçlar: bağlı sistemler asistana eklenir (varsayılan hepsi), eksikler bağlantıyla tamamlanır
  const readiness = useTemplateReadiness(template, env)
  const [picked, setPicked] = useState<string[] | null>(null)
  const chosen = picked ?? readiness.usable.map((c) => c.slug)
  const form = useForm<ForkValues>({
    resolver: zodResolver(forkSchema),
    defaultValues: { name: template.name, collection_ids: [] },
    mode: "onSubmit",
  })
  const { errors } = form.formState

  const onSubmit = form.handleSubmit(async (values) => {
    if (create.isPending) return
    try {
      const mcp = readiness.usable.filter((c) => chosen.includes(c.slug))
      // Seçilen bağlantıda onaylı yazma aracı varsa yazma açık: her yazma yine kullanıcı onayı ister (ADR-040)
      const writable = mcp
        .filter((c) => template.definition.mcp_write || (c.write_tools?.length ?? 0) > 0)
        .map((c) => c.slug)
      const definition = mcp.length
        ? {
            ...template.definition,
            mcp: mcp.map((c) => c.slug),
            mcp_write: writable.length > 0,
            mcp_write_connections: writable,
          }
        : undefined
      const a = await create.mutateAsync({
        template_slug: template.slug,
        ...values,
        ...(definition ? { definition } : {}),
      })
      toast.success(t("“{{name}}” oluşturuldu.", { name: a.name }))
      onDone()
      await navigate({ to: "/assistants/$assistantId", params: { assistantId: a.id } })
    } catch (error) {
      applyServerError(form, error, { assistant_limit_reached: "name" }, ["name", "collection_ids"])
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{template.name}</DialogTitle>
        <DialogDescription>
          {t("Ad ver, dokümanlarının olduğu koleksiyonları seç. Talimatı sonra düzenleyebilirsin.")}
        </DialogDescription>
      </DialogHeader>
      <ReadinessList items={readiness.items} chosen={chosen} onChoose={setPicked} />
      <FormField id="fork-name" label={t("Asistanın adı")} error={errors.name?.message}>
        {(aria) => <Input id="fork-name" autoComplete="off" {...aria} {...form.register("name")} />}
      </FormField>
      <div className="flex flex-col gap-1.5">
        <span className="text-sm leading-none font-medium">{t("Bilgi tabanı (koleksiyonlar)")}</span>
        {collections.isPending ? (
          <LoadingSkeleton rows={2} />
        ) : (
          <Controller
            control={form.control}
            name="collection_ids"
            render={({ field }) => (
              <CollectionPicker collections={collections.data ?? []} value={field.value} onChange={field.onChange} />
            )}
          />
        )}
        {errors.collection_ids?.message && (
          <p className="text-xs text-destructive">{t(errors.collection_ids.message)}</p>
        )}
      </div>
      {errors.root && <InlineError>{errors.root.message}</InlineError>}
      <DialogFooter>
        <Button type="submit" disabled={create.isPending}>
          {create.isPending ? t("Oluşturuluyor…") : t("Asistanı oluştur")}
        </Button>
      </DialogFooter>
    </form>
  )
}
