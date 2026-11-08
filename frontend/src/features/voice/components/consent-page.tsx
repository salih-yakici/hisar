import { CheckCircle2Icon, MicIcon, SquareIcon } from "lucide-react"
import { useEffect, useId, useState } from "react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Stepper } from "@/components/shared/stepper"
import { Button } from "@/components/ui/button"
import { formatDateTime } from "@/lib/format"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import { useConsentView, useDeclineConsent, useSubmitSample, useVerifyPhrase } from "../hooks/use-consent"
import { useRecorder } from "../hooks/use-recorder"
import type { PhraseCheck } from "../types"
import { judgeLevel, recordingToWavWithQuality, type RecordingQuality } from "../wav"

// Örnek kayıtta okunacak metin: doğal tonlama, farklı sesler ve sayı içermeyen düz cümleler.
const SAMPLE_TEXT = k(
  "Sabah erkenden yola çıktık. Hava serin, gökyüzü açıktı. Yol boyunca tarlaların arasından geçtik, köprünün üstünde kısa bir mola verdik. Kasabaya vardığımızda çarşı yeni açılıyordu; fırından taze ekmek kokusu geliyordu. Bir çay içip haritaya baktık ve yolculuğun geri kalanını planladık."
)
const STEPS = [k("Rıza"), k("Doğrulama"), k("Örnek kayıt")]

/** Ses sahibinin rıza sayfası (girişsiz; SES S4a). Bağlantının sırrı adresin # kısmında, sunucuya başlıkla gider. */
export function ConsentPage({ token }: { token: string }) {
  const { t } = useTranslation()
  const view = useConsentView(token)
  const [agreed, setAgreed] = useState(false)
  const [step, setStep] = useState<number | null>(null)
  const [finished, setFinished] = useState<"done" | "declined" | null>(null)
  const decline = useDeclineConsent()
  const agreeId = useId()

  if (!token)
    return (
      <Frame>
        <InvalidLink />
      </Frame>
    )
  if (view.isPending)
    return (
      <Frame>
        <LoadingSkeleton rows={5} />
      </Frame>
    )
  if (view.isError)
    return (
      <Frame>
        {(view.error as { code?: string }).code === "consent_link_invalid" ? (
          <InvalidLink />
        ) : (
          <ErrorState error={view.error} onRetry={() => void view.refetch()} />
        )}
      </Frame>
    )
  if (finished)
    return (
      <Frame>
        <div role="status" className="flex flex-col items-start gap-3">
          <CheckCircle2Icon aria-hidden className="size-8 text-voice" />
          <h1 className="text-xl font-semibold text-balance">
            {finished === "done" ? t("Teşekkürler, rızan ve kaydın alındı.") : t("Rıza vermedin; kaydın alınmadı.")}
          </h1>
          <p className="text-muted-foreground">
            {finished === "done"
              ? t(
                  "Ses, kurumunda ikinci bir yöneticinin onayından sonra kullanıma açılır. Rızanı istediğin zaman kurumuna bildirerek geri çekebilirsin."
                )
              : t("Kurumuna bilgi verildi. Bu sayfayı kapatabilirsin.")}
          </p>
        </div>
      </Frame>
    )
  const v = view.data
  const current = step ?? (v.status === "verified" ? 2 : 0) // cümlesi doğrulanmış bağlantı örnekte açılır
  return (
    <Frame>
      <header className="flex flex-col gap-2">
        <p className="text-sm text-muted-foreground">{v.tenant_name}</p>
        <h1 className="text-2xl font-semibold text-balance">{t("Ses kaydı için rızan isteniyor")}</h1>
        <p className="text-muted-foreground">
          {t('Merhaba {{owner}}. {{tenant}}, "{{voice}}" adlı yapay ses için senin sesini kullanmak istiyor.', {
            owner: v.owner_name,
            tenant: v.tenant_name,
            voice: v.voice_name,
          })}
        </p>
      </header>
      <Stepper
        steps={STEPS.map((label, i) => ({ id: String(i), label: t(label) }))}
        current={current}
        reached={current}
        onSelect={(i) => setStep(i)}
      />
      {current === 0 && (
        <section className="flex flex-col gap-4" aria-labelledby={`${agreeId}-title`}>
          <h2 id={`${agreeId}-title`} className="text-base font-medium">
            {t("Rıza metni")}
          </h2>
          <p className="rounded-md border bg-muted/40 p-4 leading-relaxed">{v.consent_text}</p>
          <p className="text-xs text-muted-foreground">
            {t("Metin sürümü {{version}} · bağlantı {{date}} tarihine kadar geçerli", {
              version: v.consent_version,
              date: formatDateTime(v.expires_at),
            })}
          </p>
          <label htmlFor={agreeId} className="flex items-start gap-3">
            <input
              id={agreeId}
              type="checkbox"
              className="mt-1 size-4 accent-voice"
              checked={agreed}
              onChange={(e) => setAgreed(e.target.checked)}
            />
            <span>{t("Metni okudum; sesimin kopyalanmasına açık rıza veriyorum.")}</span>
          </label>
          <div>
            <Button
              className="bg-voice text-voice-foreground hover:bg-voice/90"
              disabled={!agreed}
              onClick={() => setStep(1)}
            >
              {t("Devam")}
            </Button>
          </div>
        </section>
      )}
      {current === 1 && (
        <PhraseStep token={token} phrase={v.phrase} attempts={v.attempts_left} onVerified={() => setStep(2)} />
      )}
      {current === 2 && (
        <SampleStep
          token={token}
          min={v.sample_min_seconds}
          max={v.sample_max_seconds}
          onDone={() => setFinished("done")}
        />
      )}
      <footer className="flex flex-wrap items-center gap-3 border-t pt-4">
        <Button
          variant="ghost"
          disabled={decline.isPending}
          onClick={() => decline.mutate(token, { onSuccess: () => setFinished("declined") })}
        >
          {t("Rıza vermiyorum")}
        </Button>
        {decline.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(decline.error)}
          </p>
        )}
      </footer>
    </Frame>
  )
}

function Frame({ children }: { children: React.ReactNode }) {
  return (
    <main className="min-h-dvh bg-background px-4 py-8 sm:py-14">
      <div className="mx-auto flex w-full max-w-2xl flex-col gap-6 rounded-xl border border-t-4 border-t-voice bg-card p-5 sm:p-8">
        {children}
      </div>
    </main>
  )
}

function InvalidLink() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-2">
      <h1 className="text-xl font-semibold">{t("Bağlantı geçersiz")}</h1>
      <p className="text-muted-foreground">
        {t(
          "Bağlantının süresi dolmuş, kullanılmış ya da hatalı kopyalanmış olabilir. Kurumundan yeni bir bağlantı iste."
        )}
      </p>
    </div>
  )
}

function RecordButton({
  recording,
  seconds,
  disabled,
  onStart,
  onStop,
  label,
}: {
  recording: boolean
  seconds: number
  disabled?: boolean
  onStart: () => void
  onStop: () => void
  label: string
}) {
  const { t } = useTranslation()
  return recording ? (
    <Button variant="destructive" onClick={onStop}>
      <SquareIcon aria-hidden />
      <span aria-live="polite">{t("Durdur ({{seconds}} sn)", { seconds })}</span>
    </Button>
  ) : (
    <Button className="bg-voice text-voice-foreground hover:bg-voice/90" disabled={disabled} onClick={onStart}>
      <MicIcon aria-hidden />
      {label}
    </Button>
  )
}

function MicProblem({ state }: { state: string }) {
  const { t } = useTranslation()
  if (state === "denied")
    return (
      <p role="alert" className="text-sm text-destructive">
        {t("Mikrofon izni verilmedi. Tarayıcının adres çubuğundan mikrofona izin verip tekrar dene.")}
      </p>
    )
  if (state === "unsupported")
    return (
      <p role="alert" className="text-sm text-destructive">
        {t("Bu tarayıcı ses kaydını desteklemiyor. Güncel bir tarayıcıyla aç.")}
      </p>
    )
  return null
}

function PhraseStep({
  token,
  phrase,
  attempts,
  onVerified,
}: {
  token: string
  phrase: string
  attempts: number
  onVerified: () => void
}) {
  const { t } = useTranslation()
  const recorder = useRecorder(30)
  const [result, setResult] = useState<PhraseCheck | null>(null)
  const verify = useVerifyPhrase()
  const left = result?.attempts_left ?? attempts
  return (
    <section className="flex flex-col gap-4">
      <h2 className="text-base font-medium">{t("Bu cümleyi sesli oku")}</h2>
      <p className="rounded-md bg-voice-soft/60 p-4 text-lg leading-relaxed font-medium">{phrase}</p>
      <p className="text-sm text-muted-foreground">
        {t("Sessiz bir ortamda, normal konuşma tonunda oku. Kayıt bitince otomatik kontrol edilir.")}
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <RecordButton
          recording={recorder.state === "recording"}
          seconds={recorder.seconds}
          disabled={verify.isPending || left === 0 || result?.passed === true}
          label={verify.isPending ? t("Kontrol ediliyor…") : result ? t("Yeniden kaydet") : t("Kaydı başlat")}
          onStart={() =>
            void recorder.start(async (blob) => {
              const { file } = await recordingToWavWithQuality(blob, "cumle.wav")
              verify.mutate(
                { token, file },
                {
                  onSuccess: (r) => {
                    setResult(r)
                    if (r.passed) window.setTimeout(onVerified, 1200)
                  },
                }
              )
            })
          }
          onStop={recorder.stop}
        />
        <span className="text-sm text-muted-foreground tabular-nums">
          {t("Kalan deneme: {{count}}", { count: left })}
        </span>
      </div>
      <MicProblem state={recorder.state} />
      {result && (
        <div role="status" className="flex flex-col gap-1 text-sm">
          <p className={result.passed ? "text-success" : "text-destructive"}>
            {result.passed ? t("Doğrulandı.") : t("Cümle tam anlaşılamadı; yavaş ve net okuyarak tekrar dene.")}
          </p>
          {result.heard && (
            <p className="text-muted-foreground">{t('Duyulan: "{{heard}}"', { heard: result.heard })}</p>
          )}
        </div>
      )}
      {verify.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(verify.error)}
        </p>
      )}
    </section>
  )
}

const LEVEL: Record<ReturnType<typeof judgeLevel>, string> = {
  good: k("Ses seviyesi iyi."),
  quiet: k("Kayıt çok sessiz; mikrofona biraz yaklaş."),
  clipped: k("Ses bozuluyor; mikrofondan biraz uzaklaş ya da daha alçak sesle oku."),
}

function SampleStep({ token, min, max, onDone }: { token: string; min: number; max: number; onDone: () => void }) {
  const { t } = useTranslation()
  const recorder = useRecorder(max)
  const [take, setTake] = useState<{ file: File; quality: RecordingQuality; url: string } | null>(null)
  const submit = useSubmitSample()
  useEffect(() => () => (take ? URL.revokeObjectURL(take.url) : undefined), [take])
  const level = take ? judgeLevel(take.quality) : null
  const short = take ? take.quality.seconds < min : false
  return (
    <section className="flex flex-col gap-4">
      <h2 className="text-base font-medium">{t("Örnek kayıt")}</h2>
      <p className="text-sm text-muted-foreground">
        {t("Aşağıdaki metni doğal sesinle, acele etmeden oku. Kayıt {{min}}–{{max}} saniye olmalı.", { min, max })}
      </p>
      <p className="rounded-md border bg-muted/40 p-4 leading-relaxed">{t(SAMPLE_TEXT)}</p>
      <div className="flex flex-wrap items-center gap-3">
        <RecordButton
          recording={recorder.state === "recording"}
          seconds={recorder.seconds}
          disabled={submit.isPending}
          label={take ? t("Yeniden kaydet") : t("Kaydı başlat")}
          onStart={() =>
            void recorder.start(async (blob) => {
              const result = await recordingToWavWithQuality(blob, "ornek.wav")
              setTake({ ...result, url: URL.createObjectURL(result.file) })
            })
          }
          onStop={recorder.stop}
        />
        {recorder.state === "recording" && (
          <span className="text-sm text-muted-foreground tabular-nums">
            {recorder.seconds < min
              ? t("En az {{count}} sn daha", { count: min - recorder.seconds })
              : t("Yeterli; istediğinde durdur")}
          </span>
        )}
      </div>
      <MicProblem state={recorder.state} />
      {take && (
        <div className="flex flex-col gap-3 rounded-md bg-voice-soft/50 p-4">
          <audio controls src={take.url} className="w-full" aria-label={t("Örnek kaydını dinle")} />
          <p role="status" className={level === "good" && !short ? "text-sm text-success" : "text-sm text-warning"}>
            {short
              ? t("Kayıt {{seconds}} sn; en az {{min}} sn olmalı.", { seconds: Math.round(take.quality.seconds), min })
              : t(LEVEL[level ?? "good"])}
          </p>
          <div>
            <Button
              className="bg-voice text-voice-foreground hover:bg-voice/90"
              disabled={short || submit.isPending}
              onClick={() => submit.mutate({ token, file: take.file }, { onSuccess: onDone })}
            >
              {submit.isPending ? t("Gönderiliyor…") : t("Rızamı ver ve kaydı gönder")}
            </Button>
          </div>
        </div>
      )}
      {submit.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(submit.error)}
        </p>
      )}
    </section>
  )
}
