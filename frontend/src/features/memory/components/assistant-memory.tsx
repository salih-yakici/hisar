import { useTranslation } from "react-i18next"

import { MemoryNotes } from "./memory-notes"

/** Asistan belleği (AM5): bu asistanı kullanan herkes için geçerli notlar; yönetici düzeltir, siler. */
export function AssistantMemory({ assistantId }: { assistantId: string }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="assistant-memory-title" className="flex flex-col gap-3">
      <div>
        <h2 id="assistant-memory-title" className="text-base font-semibold">
          {t("Asistan belleği")}
        </h2>
        <p className="max-w-3xl text-sm text-muted-foreground">
          {t("Bu asistanı kullanan herkes için geçerli notlar. Yeni not sohbette onay kartıyla eklenir.")}
        </p>
      </div>
      <MemoryNotes
        assistantId={assistantId}
        emptyText={t("Sohbette bu asistana özgü bir bilgi söylediğinde onay kartıyla eklenir.")}
      />
    </section>
  )
}
