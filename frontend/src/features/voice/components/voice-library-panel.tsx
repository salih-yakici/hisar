import { PlusIcon, SparklesIcon, Volume2Icon } from "lucide-react"
import { useEffect, useId, useRef, useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { CopyButton } from "@/components/shared/copy-button"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { formatDateTime } from "@/lib/format"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import { consentUrl } from "../api"
import {
  useCreateVoice,
  useDeleteVoice,
  useInviteVoiceOwner,
  useLibrary,
  usePreviewVoice,
  useUpdateVoice,
  useVoiceAction,
} from "../hooks/use-library"
import type { ConsentLink, VoiceAction, VoiceProfile, VoiceStatus } from "../types"
import { VoiceDesignPanel } from "./voice-design-panel"
import { VoiceProfileFormView } from "./voice-profile-form"
import { VoiceUsage } from "./voice-usage"

const STATUS: Record<VoiceStatus, [string, "success" | "warning" | "danger" | "neutral"]> = {
  draft: [k("Taslak"), "neutral"],
  consent_pending: [k("Rıza bekliyor"), "warning"],
  approval_pending: [k("Onay bekliyor"), "warning"],
  approved: [k("Onaylı"), "success"],
  suspended: [k("Askıda"), "neutral"],
  revoked: [k("Geri çekildi"), "danger"],
}

/** Kurum sesleri (SES S4a): ses sahibinin rızası, ikinci yönetici onayı, askı ve geri çekme. */
export function VoiceLibraryPanel({ canManage }: { canManage: boolean }) {
  const { t } = useTranslation()
  const library = useLibrary()
  const create = useCreateVoice()
  const [mode, setMode] = useState<"clone" | "design" | null>(null)
  const [link, setLink] = useState<{ name: string; link: ConsentLink } | null>(null)
  const invite = useInviteVoiceOwner()

  const sendLink = (voice: VoiceProfile) =>
    invite.mutate(voice.id, {
      onSuccess: (created) => setLink({ name: voice.name, link: created }),
      onError: (err) => toast.error(errorMessage(err)),
    })

  if (library.isPending) return <LoadingSkeleton rows={4} />
  if (library.isError) return <ErrorState error={library.error} onRetry={() => void library.refetch()} />
  const voices = library.data
  return (
    <div className="flex flex-col gap-5">
      <p className="max-w-prose text-muted-foreground">
        {t(
          "Kurum sesi iki yoldan eklenir: bir kişinin sesi (sahibinin açık rızasıyla; bağlantıyı kendi cihazında açar, doğrulama cümlesini okur, örnek kaydını verir) ya da modelin ürettiği yapay ses. İkisi de ikinci bir yöneticinin onayıyla kullanıma açılır; geri çekilen ses her yerde anında kapanır."
        )}
      </p>
      {canManage && mode === "design" && <VoiceDesignPanel onDone={() => setMode(null)} />}
      {canManage &&
        mode !== "design" &&
        (mode === "clone" ? (
          <section
            aria-label={t("Yeni ses")}
            className="rounded-xl border border-t-4 border-t-voice bg-card p-5 sm:p-6"
          >
            <h2 className="mb-4 text-base font-medium">{t("Yeni ses")}</h2>
            <VoiceProfileFormView
              submitLabel={create.isPending ? t("Oluşturuluyor…") : t("Oluştur ve bağlantı al")}
              pending={create.isPending || invite.isPending}
              error={create.error}
              onSubmit={async (body) => {
                const voice = await create.mutateAsync(body)
                setMode(null)
                sendLink(voice)
              }}
              onCancel={() => setMode(null)}
            />
          </section>
        ) : (
          <div className="flex flex-wrap gap-2">
            <Button className="bg-voice text-voice-foreground hover:bg-voice/90" onClick={() => setMode("design")}>
              <SparklesIcon aria-hidden />
              {t("Ses tasarla")}
            </Button>
            <Button variant="outline" onClick={() => setMode("clone")}>
              <PlusIcon aria-hidden />
              {t("Kişinin sesini ekle")}
            </Button>
          </div>
        ))}
      {voices.length === 0 ? (
        <EmptyState
          description={
            canManage
              ? t("İlk kurum sesini ekle: yapay bir ses tasarla ya da bir kişinin sesini rızasıyla ekle.")
              : t(
                  "Kurumun henüz kendi sesi yok; yöneticin ekleyebilir. Hazır sesleri Ses Stüdyosu'nda kullanabilirsin."
                )
          }
        />
      ) : (
        <ul className="flex flex-col gap-3">
          {voices.map((v) => (
            <VoiceRow key={v.id} voice={v} canManage={canManage} onInvite={() => sendLink(v)} />
          ))}
        </ul>
      )}
      <LinkDialog value={link} onClose={() => setLink(null)} />
    </div>
  )
}

function VoiceRow({
  voice: v,
  canManage,
  onInvite,
}: {
  voice: VoiceProfile
  canManage: boolean
  onInvite: () => void
}) {
  const { t } = useTranslation()
  const [editing, setEditing] = useState(false)
  const [confirm, setConfirm] = useState<"revoke" | "delete" | null>(null)
  const update = useUpdateVoice()
  const act = useVoiceAction()
  const remove = useDeleteVoice()
  const status = v.status as VoiceStatus
  const [label, tone] = STATUS[status] ?? [v.status, "neutral"]
  const run = (action: VoiceAction, done: string) =>
    act.mutate(
      { id: v.id, action },
      { onSuccess: () => toast.success(t(done, { name: v.name })), onError: (err) => toast.error(errorMessage(err)) }
    )

  if (editing)
    return (
      <li className="rounded-xl border bg-card p-5">
        <VoiceProfileFormView
          initial={{ name: v.name, ownerName: v.owner_name, description: v.description, allowedKeys: v.allowed_keys }}
          submitLabel={update.isPending ? t("Kaydediliyor…") : t("Kaydet")}
          pending={update.isPending}
          error={update.error}
          onSubmit={async (body) => {
            await update.mutateAsync({ id: v.id, body })
            setEditing(false)
          }}
          onCancel={() => setEditing(false)}
        />
      </li>
    )
  return (
    <li className="flex flex-col gap-3 rounded-xl border bg-card p-4 sm:p-5">
      <div className="flex flex-wrap items-start gap-x-3 gap-y-1">
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <p className="flex flex-wrap items-center gap-2">
            <span className="font-medium break-words">{v.name}</span>
            <StatusBadge tone={tone}>{t(label)}</StatusBadge>
          </p>
          <p className="text-sm break-words text-muted-foreground">
            {[
              v.kind === "designed"
                ? t("Tasarlanmış ses · {{gender}}", { gender: v.gender === "erkek" ? t("Erkek") : t("Kadın") })
                : t("Ses sahibi: {{name}}", { name: v.owner_name }),
              v.description,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
      </div>
      <StatusLine voice={v} />
      {v.allowed_keys.length > 0 && (
        <p className="text-xs text-muted-foreground">
          {t("API anahtarları: {{keys}}", { keys: v.allowed_keys.join(", ") })}
        </p>
      )}
      {status === "approval_pending" && canManage && <PreviewBox voiceId={v.id} />}
      {canManage && (
        <div className="flex flex-wrap items-center gap-2">
          {status === "draft" && (
            <Button size="sm" className="bg-voice text-voice-foreground hover:bg-voice/90" onClick={onInvite}>
              {t("Rıza bağlantısı oluştur")}
            </Button>
          )}
          {status === "consent_pending" && (
            <Button size="sm" variant="outline" onClick={onInvite}>
              {t("Yeni bağlantı oluştur")}
            </Button>
          )}
          {status === "approval_pending" &&
            (v.requested_by_me ? (
              <span className="text-sm text-muted-foreground">
                {t("Sesi sen oluşturdun; başka bir yönetici onaylamalı.")}
              </span>
            ) : (
              <Button
                size="sm"
                className="bg-voice text-voice-foreground hover:bg-voice/90"
                disabled={act.isPending}
                onClick={() => run("approve", k("{{name}} onaylandı ve kullanıma açıldı."))}
              >
                {t("Onayla")}
              </Button>
            ))}
          {status === "approved" && (
            <Button
              size="sm"
              variant="outline"
              disabled={act.isPending}
              onClick={() => run("suspend", k("{{name}} askıya alındı."))}
            >
              {t("Askıya al")}
            </Button>
          )}
          {status === "suspended" && (
            <Button
              size="sm"
              variant="outline"
              disabled={act.isPending}
              onClick={() => run("resume", k("{{name}} yeniden kullanımda."))}
            >
              {t("Sürdür")}
            </Button>
          )}
          {status !== "revoked" && (
            <Button size="sm" variant="ghost" onClick={() => setEditing(true)}>
              {t("Düzenle")}
            </Button>
          )}
          {["approval_pending", "approved", "suspended"].includes(status) && (
            <Button size="sm" variant="ghost" className="text-destructive" onClick={() => setConfirm("revoke")}>
              {t("Geri çek")}
            </Button>
          )}
          {["draft", "consent_pending", "revoked"].includes(status) && (
            <Button size="sm" variant="ghost" className="text-destructive" onClick={() => setConfirm("delete")}>
              {t("Sil")}
            </Button>
          )}
        </div>
      )}
      {canManage && ["approval_pending", "approved", "suspended", "revoked"].includes(status) && (
        <VoiceUsage voiceId={v.id} />
      )}
      {confirm && (
        <div
          role="group"
          aria-label={t("Onay")}
          className="flex flex-wrap items-center gap-2 rounded-md bg-muted p-3 text-sm"
        >
          <span className="flex-1">
            {confirm === "revoke"
              ? t("Ses her yerde hemen kapanır ve örnek kaydı silinir. Geri alınamaz.")
              : t("Ses kaydı silinsin mi?")}
          </span>
          <Button
            size="sm"
            variant="destructive"
            disabled={act.isPending || remove.isPending}
            onClick={() =>
              confirm === "revoke"
                ? act.mutate(
                    { id: v.id, action: "revoke" },
                    {
                      onSuccess: () => {
                        setConfirm(null)
                        toast.success(t("{{name}} geri çekildi.", { name: v.name }))
                      },
                      onError: (err) => toast.error(errorMessage(err)),
                    }
                  )
                : remove.mutate(v.id, { onError: (err) => toast.error(errorMessage(err)) })
            }
          >
            {confirm === "revoke" ? t("Geri çek") : t("Sil")}
          </Button>
          <Button size="sm" variant="ghost" autoFocus onClick={() => setConfirm(null)}>
            {t("Vazgeç")}
          </Button>
        </div>
      )}
    </li>
  )
}

function StatusLine({ voice: v }: { voice: VoiceProfile }) {
  const { t } = useTranslation()
  const c = v.consent
  let text: string | null = null
  if (v.status === "consent_pending" && c)
    text = t("Ses sahibinden rıza bekleniyor; bağlantı {{date}} tarihine kadar geçerli.", {
      date: formatDateTime(c.expires_at),
    })
  else if (v.status === "draft" && c?.status === "declined") text = t("Ses sahibi rıza vermedi.")
  else if (v.status === "draft" && c?.status === "expired") text = t("Bağlantının süresi doldu; yeni bağlantı oluştur.")
  else if (v.status === "approval_pending" && v.kind === "designed") text = t("Tasarlanmış ses; dinleyip onayla.")
  else if (v.status === "approval_pending")
    text = t("Ses sahibi rıza verdi ve {{seconds}} sn örnek kaydetti. Dinleyip onayla.", {
      seconds: Math.round(v.sample_seconds ?? 0),
    })
  else if (v.status === "approved" && v.approved_at)
    text = t("{{date}} tarihinde onaylandı.", { date: formatDateTime(v.approved_at) })
  else if (v.status === "revoked" && v.revoked_at)
    text = t("{{date}} tarihinde geri çekildi; örnek kaydı silindi.", { date: formatDateTime(v.revoked_at) })
  return text ? <p className="text-sm">{text}</p> : null
}

/** Onaydan önce dinle: onay bekleyen ses yalnızca portalda, yöneticiye seslendirilir. */
function PreviewBox({ voiceId }: { voiceId: string }) {
  const { t } = useTranslation()
  const id = useId()
  const [text, setText] = useState(() => t("Merhaba, size nasıl yardımcı olabilirim?"))
  const preview = usePreviewVoice()
  const audio = useRef<HTMLAudioElement | null>(null)
  useEffect(() => () => audio.current?.pause(), [])
  const listen = () =>
    preview.mutate(
      { id: voiceId, input: text },
      {
        onSuccess: (blob) => {
          audio.current?.pause()
          const url = URL.createObjectURL(blob)
          audio.current = new Audio(url)
          audio.current.onended = () => URL.revokeObjectURL(url)
          void audio.current.play()
        },
        onError: (err) => toast.error(errorMessage(err)),
      }
    )
  return (
    <div className="flex flex-col gap-2 rounded-md bg-voice-soft/50 p-3 sm:flex-row sm:items-end">
      <div className="flex flex-1 flex-col gap-1.5">
        <Label htmlFor={id}>{t("Deneme cümlesi")}</Label>
        <Input id={id} value={text} maxLength={400} onChange={(e) => setText(e.target.value)} />
      </div>
      <Button variant="outline" disabled={preview.isPending || !text.trim()} onClick={listen}>
        <Volume2Icon aria-hidden />
        {preview.isPending ? t("Hazırlanıyor…") : t("Dinle")}
      </Button>
    </div>
  )
}

function LinkDialog({ value, onClose }: { value: { name: string; link: ConsentLink } | null; onClose: () => void }) {
  const { t } = useTranslation()
  const url = value ? consentUrl(value.link.token) : ""
  return (
    <Dialog open={value !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("Rıza bağlantısı: {{name}}", { name: value?.name ?? "" })}</DialogTitle>
          <DialogDescription>
            {t(
              "Bağlantıyı ses sahibine kendin ilet (e-posta, kurum içi mesaj). Bir kez gösterilir; kaybolursa yeni bağlantı oluştur, eskisi geçersiz olur."
            )}
          </DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-2">
          <Input readOnly value={url} aria-label={t("Bağlantı")} translate="no" onFocus={(e) => e.target.select()} />
          {value && (
            <p className="text-xs text-muted-foreground">
              {t("{{date}} tarihine kadar geçerli, tek kullanımlık.", { date: formatDateTime(value.link.expires_at) })}
            </p>
          )}
        </div>
        <DialogFooter>
          <CopyButton value={url} label={t("Bağlantıyı kopyala")} />
          <Button variant="ghost" onClick={onClose}>
            {t("Kapat")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
