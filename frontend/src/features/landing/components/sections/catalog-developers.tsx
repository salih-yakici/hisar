// YAMA(TL izni: docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md): S12 izin listesi (ADR-094 ek 2, §15.34) — dosya
// birden çok bileşen dışa aktarır; DZ5 adım 11 kaynak ad kalıbına böler, en geç 2027-01-31.
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
import { PUBLIC_API_URL } from "@/lib/config"
import { CATALOG } from "../landing-page/content"
import { Eyebrow, Reveal, Section, SectionHead } from "./kit"

/** Araç kataloğu: her kademe bir kayan şerit (karşılıklı yönlerde); fiyat notu altta. Şeridin ikinci yarısı döngü
 * kopyası, ekran okuyucudan gizli. */
export function CatalogSection() {
  const { t } = useTranslation()
  const lanes = CATALOG.map((tier) => tier.groups.flatMap((g) => g.tools.split(" · ").map((n) => ({ n, g: g.title }))))
  return (
    <section aria-labelledby="catalog-title" className="relative py-20 lg:pt-28 lg:pb-20">
      <div className="mx-auto max-w-[1240px] px-4 sm:px-8 lg:px-14">
        <SectionHead
          eyebrow={t("Araç kataloğu")}
          id="catalog-title"
          title={t("Hazır açık kaynak araçlar, Fabreon'un modelleriyle")}
          lead={t(
            "Her araç Fabreon'un modellerine, kotasına ve faturasına bağlı gelir; kataloğa lisans onayından geçerek girer."
          )}
        />
      </div>
      <div className="lp-mask-x mt-12 flex flex-col gap-3.5">
        {lanes.map((items, n) => (
          <div key={CATALOG[n].tier} className="overflow-hidden">
            <ul
              aria-label={t(CATALOG[n].tier)}
              className={cn("lp-marquee gap-3", n % 2 === 1 && "rev")}
              style={{ animationDuration: `${36 + n * 8}s` }}
            >
              {[...items, ...items].map((i, k) => (
                <li
                  key={`${i.n}-${k}`}
                  aria-hidden={k >= items.length || undefined}
                  className="inline-flex h-[52px] items-center gap-2.5 rounded-2xl border border-white/10 bg-white/[0.035] px-[22px] whitespace-nowrap"
                >
                  <span className="text-[15.5px] font-medium">{i.n}</span>
                  <span className="text-xs text-[var(--iris)]">{t(i.g)}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <ul className="mx-auto mt-6 flex max-w-[1240px] flex-wrap gap-x-8 gap-y-2.5 px-4 text-[13.5px] text-[#9ea2b4] sm:px-8 lg:px-14">
        {CATALOG.map((c) => (
          <li key={c.tier}>
            <b className="font-medium text-[#e3e5ec]">{t(c.tier)}</b> · {t(c.note)}
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Örnekteki API adresi: yerel kurulumda localhost yerine üretim adresi gösterilir. */
const API_URL = /localhost/.test(PUBLIC_API_URL) ? "https://hisarapi.bulutpark.cloud/v1" : PUBLIC_API_URL

/** Geliştiriciler: kod penceresi ve yanında süzülen, kaynak numaralı akan cevap balonu. */
export function DevelopersSection() {
  const { t } = useTranslation()
  const snippet = `import os

from openai import OpenAI

client = OpenAI(base_url="${API_URL}", api_key=os.environ["FABREON_API_KEY"])

reply = client.chat.completions.create(
    model="assistant:ik-asistani",
    messages=[{"role": "user", "content": ${JSON.stringify(t("Yıllık izin kaç gün?"))}}],
    stream=True,
)`
  return (
    <Section labelledBy="code-title" className="lg:pt-16">
      <div className="flex flex-wrap items-center gap-12">
        <div className="min-w-0 flex-[1_1_360px]">
          <SectionHead
            eyebrow={t("Geliştiriciler için")}
            id="code-title"
            title={t("Mevcut kodun değişmeden çalışır")}
            lead={t(
              "OpenAI SDK'n olduğu gibi kalır; adresi ve anahtarı değiştir, model adına asistanını yaz. Cevap yazıldıkça akar, son parçada kaynaklar gelir."
            )}
          />
        </div>
        <Reveal className="relative min-w-0 flex-[1.4_1_560px]" delay={0.1}>
          <div className="lp-gb">
            <div className="in overflow-hidden p-2 [&_pre]:bg-transparent">
              <CodeBlock code={snippet} label="Python" />
            </div>
          </div>
          <div
            aria-hidden
            className="lp-float absolute -right-4 -bottom-9 hidden w-[300px] flex-col gap-2 rounded-[18px] border border-[rgb(124_242_222/0.35)] bg-[rgb(37_40_54/0.92)] px-[18px] py-4 shadow-[0_20px_50px_-20px_rgb(0_0_0/0.7),0_0_40px_-14px_rgb(94_234_212/0.5)] backdrop-blur-md lg:flex"
          >
            <Eyebrow className="text-[11px]">{t("Akan cevap")}</Eyebrow>
            <span className="text-sm leading-normal">
              {t("Yıllık izin, kıdeme göre 14 gündür")}{" "}
              <span className="rounded-[5px] bg-[var(--iris)] px-1.5 font-mono text-[11px] font-semibold text-[#14161f]">
                1
              </span>
              <span className="lp-caret ml-0.5 inline-block h-[15px] w-[7px] bg-white align-[-2px]" />
            </span>
            <span className="text-xs text-[#8d91a3]">{t("[1] İzin Yönetmeliği, md. 4")}</span>
          </div>
        </Reveal>
      </div>
    </Section>
  )
}
