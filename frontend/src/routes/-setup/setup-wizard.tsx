import { useEffect, useRef, useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { useSetUpGeneralAssistant } from "@/features/tenant/hooks/use-tenant"
import { useTenantLogo } from "@/features/tenant/hooks/use-tenant-logo"
import type { GeneralAssistant } from "@/features/tenant/types"
import { ApiError } from "@/lib/api-error"
import { applyServerError } from "@/lib/form-errors"
import { clearSession, readSession, useSessionOwner, writeSession } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"
import {
  instructionsOf,
  parseDraft,
  REVIEW,
  setupSchema,
  suggestIdentity,
  type SetupDraft,
  type SetupValues,
} from "./draft"
import { useSetupDocuments } from "./hooks/use-setup-documents"
import { SetupNodes } from "./setup-nodes"
import { StepDocuments } from "./step-documents"
import { StepIdentity } from "./step-identity"
import { StepLook } from "./step-look"
import { StepReview } from "./step-review"
import { StepStyle } from "./step-style"

/**
 * Dört adım ve son bakış (IKK). Ad ve kimlik zorunlu, ötekiler geçilebilir. Yazılanlar sekmede taslak olarak durur; logo ve
 * belgeler seçilince yüklenir. Üslup kutusu kurumun bugünkü talimatıyla açılır; kaydedilen metin ekranda görünendir.
 */
export function SetupWizard({
  org,
  general,
  onDone,
  onAlreadyDone,
}: {
  org: string
  general: GeneralAssistant
  onDone: (name: string) => void
  onAlreadyDone: () => void
}) {
  const { t } = useTranslation()
  const owner = useSessionOwner()
  const root = useRef<HTMLFormElement>(null)
  const initial: SetupValues = {
    name: general.name ?? "",
    identity: suggestIdentity(org, general.name ?? ""),
    style: general.instructions,
    avatar: general.avatar ?? null,
  }
  const [draft] = useState<SetupDraft>(() => {
    const base = { ...initial, step: 0, done: [] }
    return readSession(STORAGE_KEYS.setupDraft, base, owner, (raw) => parseDraft(base, raw))
  })
  const { step: firstStep, done: firstDone, ...values } = draft
  const [step, setStep] = useState(firstStep)
  const [done, setDone] = useState(firstDone)
  const [waiting, setWaiting] = useState(false)
  const form = useForm<SetupValues>({
    resolver: zodResolver(setupSchema),
    defaultValues: values,
    mode: "onChange", // adımlar göndermeden denetlenir; hata yazdıkça kalkar
  })
  const current = useWatch({ control: form.control, compute: (v) => v })
  const documents = useSetupDocuments()
  const logo = useTenantLogo()
  const setUp = useSetUpGeneralAssistant()

  useEffect(() => {
    if (form.formState.isDirty || step > 0) writeSession(STORAGE_KEYS.setupDraft, { ...current, step, done }, owner)
  }, [current, step, done, owner, form.formState.isDirty])
  useEffect(() => {
    root.current?.querySelector<HTMLElement>(step === 0 ? "input" : "h1")?.focus({ preventScroll: true })
    document.querySelector(".setup-stage")?.scrollTo?.({ top: 0 })
  }, [step])

  const mark = (n: number, finished: boolean) =>
    setDone((list) => (finished ? [...new Set([...list, n])] : list.filter((x) => x !== n)))
  async function next() {
    if (step === 0 && !(await form.trigger(["name", "identity"], { shouldFocus: true }))) return
    if (step === 1 && !(await form.trigger("style", { shouldFocus: true }))) return
    mark(step, true)
    setStep(step + 1)
  }
  /** Geçilen adım bir şey değiştirmez: üslup kurumun bugünkü metnine, simge kayıtlı hâline döner */
  function skip() {
    if (step === 1) form.resetField("style", { defaultValue: initial.style })
    if (step === 2) form.setValue("avatar", initial.avatar)
    mark(step, false)
    setStep(step + 1)
  }

  const finish = form.handleSubmit(
    async (v) => {
      setWaiting(true)
      const failed = await documents.settled()
      setWaiting(false)
      setUp.mutate(
        { name: v.name, instructions: instructionsOf(v), avatar: v.avatar },
        {
          onSuccess: () => {
            clearSession(STORAGE_KEYS.setupDraft, owner)
            if (failed > 0)
              toast.error(t("{{count}} belge yüklenemedi. Koleksiyonlar'dan yeniden yükle.", { count: failed }))
            onDone(v.name)
          },
          onError: (error) => {
            if (error instanceof ApiError && error.code === "general_setup_done") {
              clearSession(STORAGE_KEYS.setupDraft, owner)
              return onAlreadyDone()
            }
            applyServerError(form, error, {}, ["name", "avatar"])
            if (form.getFieldState("name").error) setStep(0)
            else if (form.getFieldState("avatar").error) setStep(2)
          },
        }
      )
    },
    (errors) => setStep(errors.name || errors.identity ? 0 : 1)
  )

  const flow = { form, org, onBack: () => setStep(step - 1), onSkip: skip }
  return (
    <>
      <SetupNodes step={step} done={done} locked={waiting || setUp.isPending} onStep={setStep} />
      <main id="content" className="setup-panel">
        <form
          ref={root}
          key={step}
          className="setup-step"
          noValidate
          onSubmit={(e) => {
            e.preventDefault()
            void (step === REVIEW ? finish() : next())
          }}
        >
          {step === 0 && <StepIdentity {...flow} />}
          {step === 1 && <StepStyle {...flow} />}
          {step === 2 && <StepLook {...flow} logo={logo} />}
          {step === 3 && <StepDocuments {...flow} documents={documents} />}
          {step === REVIEW && (
            <StepReview
              {...flow}
              values={current}
              initialStyle={initial.style}
              hasLogo={logo.url !== undefined}
              documentCount={documents.documents.length + documents.uploads.filter((u) => u.state !== "error").length}
              pending={waiting ? "documents" : setUp.isPending ? "saving" : null}
              onEdit={setStep}
            />
          )}
        </form>
      </main>
    </>
  )
}
