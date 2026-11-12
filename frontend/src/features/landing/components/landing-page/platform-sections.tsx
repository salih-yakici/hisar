/** Karşılama: üç söz, "parça değil platform" karşılaştırması ve altı katmanlı platform yığını. */
import { CheckIcon, MinusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { BulutparkLogo } from "@/components/shared/bulutpark-logo"

import { LAYERS, MARKET, PROMISES, VALUES } from "./content"
import { SectionHead } from "./section-head"

export function PromisesSection() {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="quote-title" className="border-t">
      <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 lg:py-20">
        <SectionHead
          eyebrow={t("Vizyon")}
          id="quote-title"
          title={t(
            "Türkiye'deki her kurum, verisini dışarı çıkarmadan kendi yapay zekâsını kurabilsin ve otonom agent'larla işletebilsin."
          )}
          body={t("Bunun için kurumlara üç söz veriyoruz.")}
        />
        <ol className="grid gap-4 md:grid-cols-3">
          {PROMISES.map((p, i) => (
            <li key={p.title} className="flex flex-col gap-3 rounded-xl border bg-card p-6 shadow-xs">
              <span className="font-mono text-3xl font-semibold text-primary tabular-nums">{`0${i + 1}`}</span>
              <h3 className="text-base font-semibold">{t(p.title)}</h3>
              <p className="text-sm text-muted-foreground">{t(p.body)}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

export function PlatformSection() {
  const { t } = useTranslation()
  return (
    <section id="platform" aria-labelledby="platform-title" className="scroll-mt-20 border-t bg-secondary/30">
      <div className="mx-auto flex max-w-6xl flex-col gap-12 px-4 py-16 sm:px-6 lg:py-20">
        <SectionHead
          eyebrow={t("Ayırt edici değer")}
          id="platform-title"
          title={t("Parça değil, uçtan uca AI native platform")}
          body={t("Kurum yalnızca ihtiyacı olan servisleri seçer ve günler içinde kullanmaya başlar.")}
        />
        <div className="grid gap-4 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
          <div className="flex flex-col gap-4 rounded-xl border bg-card p-6 shadow-xs">
            <h3 className="text-sm font-medium text-muted-foreground">{t("Piyasada genelde")}</h3>
            <ul className="flex flex-col gap-2.5">
              {MARKET.map((m) => (
                <li key={m} className="flex items-center gap-2 text-[15px]">
                  <MinusIcon aria-hidden className="size-4 text-muted-foreground" /> {t(m)}
                </li>
              ))}
            </ul>
            <p className="mt-auto text-sm text-muted-foreground">
              {t("Parça satılır. Veri, agent, güvenlik ve entegrasyonu kurum kendisi kurar; aylar sürer.")}
            </p>
          </div>
          <div className="flex flex-col gap-5 rounded-xl border border-primary/30 bg-primary/5 p-6 shadow-xs">
            <h3 className="text-base font-semibold">{t("Fabreon: GPU'dan agent'a hepsi hazır, hepsi bir arada")}</h3>
            <ul className="grid gap-4 sm:grid-cols-2">
              {VALUES.map((v) => (
                <li key={v.title} className="flex gap-3">
                  <CheckIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
                  <span className="flex flex-col gap-0.5">
                    <span className="text-[15px] font-semibold">{t(v.title)}</span>
                    <span className="text-sm text-muted-foreground">{t(v.body)}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="grid gap-8 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:items-center">
          <div className="flex flex-col gap-3">
            <h3 className="text-xl font-semibold text-balance">
              {t("Tuğla tuğla: silikonun üstüne kurulan platform")}
            </h3>
            <p className="text-[15px] leading-relaxed text-muted-foreground">
              {t(
                "Her katman bir öncekinin üstüne oturur. Kurum en üstten API, sohbet ya da agent'larla bağlanır; veri platformun içinde kalır."
              )}
            </p>
          </div>
          <ol className="flex flex-col gap-2" aria-label={t("Platform katmanları")}>
            {LAYERS.map((l) => (
              <li
                key={l.n}
                className="grid grid-cols-[2rem_minmax(0,1fr)] items-center gap-3 rounded-lg border bg-card px-4 py-3 shadow-xs sm:grid-cols-[2rem_9rem_minmax(0,1fr)]"
              >
                <span className="flex size-7 items-center justify-center rounded-md bg-primary/10 font-mono text-xs font-semibold text-primary tabular-nums">
                  {l.n}
                </span>
                <span className="text-sm font-semibold">{t(l.title)}</span>
                <span className="col-span-2 flex flex-wrap gap-1.5 sm:col-span-1">
                  {l.parts.map((p) => (
                    <span key={p} className="rounded-md bg-secondary px-2 py-0.5 text-xs text-muted-foreground">
                      {t(p)}
                    </span>
                  ))}
                </span>
              </li>
            ))}
            <li className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-primary/30 bg-primary/10 px-4 py-3.5 text-foreground shadow-md">
              <span className="font-mono text-[11px] tracking-widest text-muted-foreground uppercase">
                {t("Temel katman")}
              </span>
              <BulutparkLogo className="h-3.5 w-auto" />
              <span className="text-sm font-semibold">{t("veri merkezi")}</span>
              <span className="text-xs text-muted-foreground sm:ml-auto">{t("Türkiye · GPU, depolama, ağ")}</span>
            </li>
          </ol>
        </div>
      </div>
    </section>
  )
}
