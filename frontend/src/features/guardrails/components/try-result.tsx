/** Dene sonucu: güvenli / değil, izle kipinde "uygulansaydı", kategori kırılımı, yönlendirmede asistana eklenecek
 * talimat (KYR), maskelenmiş metin, tarafa göre ret metni, koruma modeli durumu ve aynı denetimin API örneği. */
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { formatNumber } from "@/lib/format"
import { FINDING_KIND, OUTCOME, findingName } from "../labels"
import { isSafe, wouldBlock } from "../rules"
import type { GuardCheck, GuardStatus, GuardTopic, Side } from "../types"
import { GuardCodeDialog } from "./guard-code-dialog"
import { MaskedText } from "./masked-text"

export function TryResult({
  result: r,
  status,
  topics,
  text,
  side,
  profileName,
  draft = false,
}: {
  result: GuardCheck
  status: GuardStatus
  topics: GuardTopic[]
  text: string
  side: Side
  /** Kayıtlı profille denendiyse adı (API örneğinde); taslakta yok */
  profileName?: string
  /** Taslakla denendi: API örneği kayıtlı profil üzerinden */
  draft?: boolean
}) {
  const { t } = useTranslation()
  const safe = isSafe(r)
  const blocked = r.verdict === "block"
  const monitorBlock = r.mode === "monitor" && wouldBlock(r)
  // Uygulanan yönlendirme: konunun talimatı (taslak ya da kayıtlı profil konularından); engel varsa boş gelir
  // Anahtar konu kimliği: iki konu aynı talimatı taşıyabilir
  const redirects = (r.redirect ?? []).flatMap((id) => {
    const instruction = topics.find((x) => x.id === id)?.instruction
    return instruction == null ? [] : [{ id, instruction }]
  })
  return (
    <div className="flex flex-col gap-4 border-t pt-4">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge tone={safe ? "success" : "danger"}>{safe ? t("Güvenli") : t("Güvenli değil")}</StatusBadge>
        {blocked && <span className="text-sm font-medium">{t("Engellenir")}</span>}
        {monitorBlock && (
          <span className="text-sm text-muted-foreground">
            {t("Profil izle kipinde: uygulansaydı engellenirdi, şimdilik yalnızca sayılır.")}
          </span>
        )}
      </div>

      {r.findings.length > 0 ? (
        <ul className="flex flex-col divide-y rounded-lg border" aria-label={t("Kategori kırılımı")}>
          {r.findings.map((f) => (
            <li
              key={`${f.kind}-${f.label}-${f.side}`}
              className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2"
            >
              <span className="flex min-w-0 flex-1 basis-40 flex-col">
                <span className="text-sm font-medium break-words">
                  {t(findingName(f.kind, f.label, { entities: status.entities, topics }))}
                </span>
                <span className="text-xs text-muted-foreground">
                  {t(FINDING_KIND[f.kind])} ·{" "}
                  {t("{{formatted}} eşleşme", { count: f.count, formatted: formatNumber(f.count) })}
                </span>
              </span>
              <StatusBadge tone={OUTCOME[f.outcome].tone}>{t(OUTCOME[f.outcome].label)}</StatusBadge>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">{t("Hiçbir kural eşleşmedi.")}</p>
      )}

      {redirects.map(({ id, instruction }) => (
        <p key={id} className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-sm break-words">
          {t("Mesaj engellenmez; asistana şu talimat eklenir: {{instruction}}", { instruction })}
        </p>
      ))}

      {blocked ? (
        <div className="flex flex-col gap-1.5">
          <span className="text-sm font-medium">{t("Ret cümlesi")}</span>
          <p className="rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm">
            {r.refusal ?? t("Metin modele gitmez; bu taraf için ret metni yazılmamış.")}
          </p>
        </div>
      ) : (
        <div className="flex flex-col gap-1.5">
          <span className="text-sm font-medium">{t("Maskelenmiş metin")}</span>
          <p className="rounded-lg border bg-secondary/50 p-3 text-sm break-words whitespace-pre-line">
            <MaskedText text={r.text} />
          </p>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-muted-foreground">
          {r.unchecked
            ? t("Koruma modeli denetlemedi (kapalı ya da yanıt vermiyor); kişisel veri ve kelime kuralları uygulandı.")
            : status.service.judge_model
              ? t("Koruma modeli: {{model}}", { model: status.service.judge_model })
              : t("Koruma modeli kapalı; yalnızca kişisel veri ve kelime kuralları.")}
        </p>
        <GuardCodeDialog text={text} side={side} profile={profileName} draft={draft} />
      </div>
    </div>
  )
}
