import { Link } from "@tanstack/react-router"
import { BookOpenIcon, FileUpIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { dateFormat } from "@/lib/format"

/** Panel karşılaması: kurum adı, tarih, en sık iki eylem; mavi ışıma (DNA: degrade yalnızca vurgu ışımasında). */
export function WelcomeBanner({ tenantName, canManage }: { tenantName: string; canManage: boolean }) {
  const { t } = useTranslation()
  return (
    <section className="relative overflow-hidden rounded-2xl border bg-card p-6 shadow-sm sm:p-8">
      <div
        aria-hidden
        className="pointer-events-none absolute -top-24 -right-16 size-72 rounded-full bg-primary/25 blur-3xl"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute -bottom-28 left-1/3 size-64 rounded-full bg-chart-2/20 blur-3xl"
      />
      <div className="relative flex flex-wrap items-end justify-between gap-6">
        <div className="flex max-w-2xl flex-col gap-2">
          <span className="font-mono text-[11px] font-medium tracking-widest text-primary uppercase">
            {dateFormat({ weekday: "long", day: "numeric", month: "long" }).format(new Date())}
          </span>
          <h1 className="text-2xl leading-tight font-semibold tracking-tight text-balance sm:text-3xl">
            {t("Hoş geldin, {{name}}", { name: tenantName })}
          </h1>
          <p className="text-muted-foreground">
            {t("Asistanların, dokümanların ve kullanımın tek bakışta. Verin bu veri merkezinden çıkmaz.")}
          </p>
        </div>
        {canManage && (
          <div className="flex flex-wrap gap-2">
            <Button asChild>
              <Link to="/asistanlar/katalog">
                <BookOpenIcon aria-hidden /> {t("Asistan oluştur")}
              </Link>
            </Button>
            <Button asChild variant="outline">
              <Link to="/koleksiyonlar">
                <FileUpIcon aria-hidden /> {t("Doküman yükle")}
              </Link>
            </Button>
          </div>
        )}
      </div>
    </section>
  )
}
