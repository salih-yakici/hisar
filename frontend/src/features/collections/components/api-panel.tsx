import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
import { CopyButton } from "@/components/shared/copy-button"
import { Button } from "@/components/ui/button"
import { PUBLIC_API_URL } from "@/lib/config"
import { ragExamples } from "@/lib/api-examples/knowledge"
import type { Collection } from "../types"

/** Koleksiyonun API'den kullanımı (docs/03 › Genel RAG API'si): kimlik, erişim durumu, ara / yükle / durum örnekleri.
 * API anahtarı yalnızca API erişimi açık ve erişim grubu olmayan koleksiyonu görür. */
export function ApiPanel({ collection, onEdit }: { collection: Collection; onEdit: () => void }) {
  const { t } = useTranslation()
  const grouped = collection.allowed_groups.length > 0
  const open = collection.api_access && !grouped
  const examples = ragExamples(PUBLIC_API_URL, collection.id)
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-1.5">
        <span className="text-label font-medium">{t("Koleksiyon kimliği")}</span>
        <div className="flex min-w-0 items-center gap-1 rounded-md border bg-secondary py-1 pr-1 pl-3">
          <code className="min-w-0 flex-1 truncate font-mono text-label" translate="no">
            {collection.id}
          </code>
          <CopyButton value={collection.id} />
        </div>
      </div>

      {!open ? (
        <div className="flex flex-col items-start gap-3 rounded-lg border bg-card p-4">
          <p className="text-label">
            {grouped && collection.api_access
              ? t(
                  "Bu koleksiyonun erişim grupları var; API anahtarları gruplu koleksiyonu göremez. API için grupları boşalt."
                )
              : t(
                  "API erişimi kapalı. Açınca kurumunun API anahtarları bu koleksiyonu listeler, doküman yükler ve arar."
                )}
          </p>
          <Button variant="outline" onClick={onEdit}>
            {grouped && collection.api_access ? t("Erişimi düzenle") : t("API erişimini aç")}
          </Button>
        </div>
      ) : (
        <p className="text-label text-muted-foreground">
          {t("API erişimi açık. İsteklerde kurumunun bir API anahtarını kullan;")}{" "}
          <Link to="/api-keys" className="text-foreground underline underline-offset-4">
            {t("anahtar oluştur")}
          </Link>
          .
        </p>
      )}

      <section aria-labelledby="api-search" className="flex flex-col gap-2">
        <h3 id="api-search" className="text-label font-medium">
          {t("Ara")}
        </h3>
        <CodeBlock code={examples.search} label={t("Terminal")} />
      </section>
      <section aria-labelledby="api-upload" className="flex flex-col gap-2">
        <h3 id="api-upload" className="text-label font-medium">
          {t("Doküman yükle")}
        </h3>
        <CodeBlock code={examples.upload} label={t("Terminal")} />
      </section>
      <section aria-labelledby="api-status" className="flex flex-col gap-2">
        <h3 id="api-status" className="text-label font-medium">
          {t("İşlenme durumunu izle")}
        </h3>
        <CodeBlock code={examples.status} label={t("Terminal")} />
      </section>
      <p className="text-xs text-muted-foreground">
        {t("Kurallar portaldakiyle aynı: dosya türü ve boyut sınırları, saatlik yükleme ve dakikalık arama sınırları.")}
      </p>
    </div>
  )
}
