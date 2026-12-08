import { Link } from "@tanstack/react-router"
import { Trans, useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
import { ASSISTANT_MODEL } from "@/lib/api-examples/chat"
import { PUBLIC_API_URL } from "@/lib/config"
import type { StartLink } from "../start-links"

/**
 * Başlangıç kılavuzu (AKB): API anahtarları tek başlangıç noktası. Adres, "her anahtar tüm hizmetlerde çalışır" ve
 * izinle süzülmüş yönlendirmeler; örnekler sahibi olan sayfada (Modeller, asistan, koleksiyon).
 */
export function Quickstart({ links }: { links: readonly StartLink[] }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="start-title" className="flex min-w-0 flex-col gap-4 rounded-lg border bg-card p-5">
      <div>
        <h2 id="start-title" className="text-card-title font-medium">
          {t("Başlangıç kılavuzu")}
        </h2>
        <p className="mt-1 text-muted-foreground">
          {t("API OpenAI uyumludur; mevcut SDK'nda yalnızca adresi ve anahtarı değiştir.")}
        </p>
        <p className="mt-1 text-muted-foreground">
          {t("Her anahtar tüm hizmetlerde çalışır; hizmet başına ayrı anahtar gerekmez.")}
        </p>
      </div>
      <CodeBlock code={PUBLIC_API_URL} label="base_url" />
      {links.length > 0 && (
        <div className="flex flex-col gap-2">
          <h3 id="start-where" className="text-sm font-semibold">
            {t("Nereden başlamalı?")}
          </h3>
          <ul aria-labelledby="start-where" className="grid gap-4 sm:grid-cols-3">
            {links.map((l) => (
              <li key={l.to} className="flex min-w-0 flex-col gap-1">
                <Link
                  to={l.to}
                  className="self-start font-medium text-primary underline-offset-4 hover:underline focus-visible:underline"
                >
                  {t(l.title)}
                </Link>
                <p className="text-label break-words text-muted-foreground">
                  <Trans
                    i18nKey={l.description}
                    values={{ model: ASSISTANT_MODEL }}
                    components={{ code: <span className="font-mono break-all" translate="no" /> }}
                  />
                </p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
