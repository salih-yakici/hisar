import { useState } from "react"
import { RadioIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { StepItems } from "@/components/shared/chat/step-parts"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useRecordEvalCase } from "../hooks/use-evaluations"
import type { EvalCase, EvalRecord } from "../types"
import { InlineError } from "@/components/shared/inline-error"
import { WarningNote } from "@/components/shared/warning-note"

/**
 * Kayıttan senaryo (ADR-047): soru kayıtlı taslakla bir kez çalışır — bağlı sistem okumaları gerçek, yazma kuru.
 * Çağrılan araçlar beklenen araç, okunan yanıtlar kayıtlı yanıt olarak düzenleyiciye eklenir (kaydetmeden).
 * Sonraki değerlendirmeler bağlı sisteme gitmez; sonuç tekrarlanabilir.
 */
export function RecordPanel({
  assistantId,
  onAdd,
  initialQuestion = "",
  browser = false,
}: {
  assistantId: string
  onAdd: (c: EvalCase) => void
  /** Sohbet adayından gelen soru (DG): doldurulur, kayıt yöneticinin "Kaydet"iyle başlar */
  initialQuestion?: string
  /** Asistan tarayıcı kullanıyor: kayıtta tarayıcı açılmaz (DAK), yanıtı kişi yazar */
  browser?: boolean
}) {
  const { t } = useTranslation()
  const [question, setQuestion] = useState(initialQuestion)
  const [last, setLast] = useState<EvalRecord | null>(null)
  const record = useRecordEvalCase()

  function run() {
    record.mutate(
      { assistantId, question },
      {
        onSuccess: (r) => {
          setLast(r)
          onAdd(r.case)
          setQuestion("")
        },
      }
    )
  }

  return (
    <section aria-labelledby="record-title" className="flex flex-col gap-2 rounded-lg border bg-card p-4">
      <h4 id="record-title" className="text-sm font-medium">
        {t("Bağlı sistemden kaydet")}
      </h4>
      <p className="text-label text-muted-foreground">
        {t(
          "Soruyu asistana bir kez sor: bağlı sistemlerden okunan yanıtlar kaydedilir ve senaryoya eklenir. Değerlendirme bundan sonra gerçek sisteme gitmeden aynı yanıtlarla koşar. Yazma işlemleri gerçek sisteme gitmez."
        )}
      </p>
      <WarningNote>{t("Okuma işlemleri gerçek sistemde çalışır.")}</WarningNote>
      {browser && <WarningNote>{t("Tarayıcı kullanan soruların yanıtını elle yazman gerekir.")}</WarningNote>}
      <form
        className="flex flex-col gap-2 sm:flex-row"
        onSubmit={(e) => {
          e.preventDefault()
          if (question.trim()) void run()
        }}
      >
        <label htmlFor="record-question" className="sr-only">
          {t("Kaydedilecek soru")}
        </label>
        <Input
          id="record-question"
          value={question}
          maxLength={2000}
          placeholder={t("ör. SCRUM projesinde açık kayıtlar neler?")}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <Button type="submit" variant="outline" disabled={!question.trim() || record.isPending}>
          <RadioIcon aria-hidden /> {record.isPending ? t("Çalışıyor…") : t("Çalıştır ve kaydet")}
        </Button>
      </form>
      {record.isError && <InlineError error={record.error} />}
      {last && (
        <div role="status" className="flex flex-col gap-1 text-label">
          <span>
            {t("Senaryo eklendi: {{tools}} beklenen araç, {{mocks}} kayıtlı yanıt. Gözden geçirip kaydet.", {
              tools: last.case.expect_tools?.length ?? 0,
              mocks: last.case.mocks?.length ?? 0,
            })}
          </span>
          {last.truncated && (
            <span className="text-warning">{t("Bir yanıt kayıt sınırına sığmadı ve kısaltıldı.")}</span>
          )}
          {last.steps.length > 0 && (
            <div className="text-muted-foreground">
              <StepItems steps={last.steps} />
            </div>
          )}
        </div>
      )}
    </section>
  )
}
