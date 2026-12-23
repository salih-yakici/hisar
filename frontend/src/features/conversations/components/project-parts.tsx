/** Proje sayfasının parçaları (KPA maketi): başlık, talimat kartı, projenin sohbetleri, proje çipi ve 404 / 403
 * ekranları. Veri çekmez; değerler `ProjectView`'dan. */
import type { ReactNode } from "react"
import {
  BuildingIcon,
  FolderIcon,
  LockIcon,
  LogOutIcon,
  MessageSquareIcon,
  PencilIcon,
  Trash2Icon,
  UserPlusIcon,
  UsersIcon,
} from "lucide-react"
import { useTranslation } from "react-i18next"

import { messageLength } from "@/components/shared/chat/chat-composer"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import type { Conversation } from "@/lib/chat/api"
import { messageForCode } from "@/lib/errors"
import { formatDate, formatNumber } from "@/lib/format"
import type { Project } from "../api"
import { rightsOf, seenByOthers, whoSees } from "../project-access"
import { InstructionsReader, isLongInstructions } from "./instructions-reader"

/** Ad, kimler görüyor ve yetkine göre düğmeler: sahip paylaşır, düzenler ve siler; düzenleyen düzenler; doğrudan eklenen kişi
 * ayrılır (yalnızca departmanla ya da kurumla gelen ayrılamaz, `can_leave`). */
export function ProjectHeader({
  project,
  onShare,
  onEdit,
  onDelete,
  onLeave,
}: {
  project: Project
  /** Kurumda paylaşım kapalıysa yok */
  onShare?: () => void
  onEdit: () => void
  onDelete: () => void
  onLeave: () => void
}) {
  const { t } = useTranslation()
  const rights = rightsOf(project)
  const seen = whoSees(t, project.sharing, rights.owner)
  const SeenIcon = project.sharing?.everyone ? BuildingIcon : seenByOthers(project) ? UsersIcon : LockIcon
  return (
    <div className="flex flex-wrap items-center gap-3">
      <div className="flex min-w-0 flex-[1_1_20rem] flex-col gap-1.5">
        <h2 className="text-2xl font-semibold tracking-tight break-words">{project.name}</h2>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-label text-muted-foreground">
          {rights.badge && <Badge variant="secondary">{t(rights.badge)}</Badge>}
          {!rights.owner && project.owner_email && (
            <span className="min-w-0 break-all">{t("Sahibi: {{name}}", { name: project.owner_email })}</span>
          )}
          {seen &&
            (rights.owner && onShare ? (
              <Button variant="link" size="sm" className="h-auto min-h-6 px-0 max-md:h-auto" onClick={onShare}>
                <SeenIcon aria-hidden /> {seen}
              </Button>
            ) : (
              <span className="flex items-center gap-1.5">
                <SeenIcon aria-hidden className="size-3.5 shrink-0" />
                {seen}
              </span>
            ))}
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        {rights.owner && onShare && (
          <Button variant="outline" onClick={onShare}>
            <UserPlusIcon aria-hidden /> {t("Paylaş")}
          </Button>
        )}
        {rights.edit && (
          <Button variant="outline" onClick={onEdit}>
            <PencilIcon aria-hidden /> {t("Düzenle")}
          </Button>
        )}
        {rights.owner && (
          <Button variant="outline" className="text-destructive hover:text-destructive" onClick={onDelete}>
            <Trash2Icon aria-hidden /> {t("Sil")}
          </Button>
        )}
        {project.can_leave && (
          <Button variant="outline" onClick={onLeave}>
            <LogOutIcon aria-hidden /> {t("Projeden ayrıl")}
          </Button>
        )}
      </div>
    </div>
  )
}

/** Talimat kartı: saklanan metin (maskelendiyse maskeli hâli), uzunluğu ve kurumun sınırı; uzunsa "Tümünü oku" (PPY). */
export function InstructionsCard({ project, max, onEdit }: { project: Project; max: number; onEdit: () => void }) {
  const { t } = useTranslation()
  const text = project.instructions
  return (
    <aside
      aria-labelledby="project-instructions-title"
      className="flex min-w-0 flex-col gap-2.5 rounded-xl border bg-card p-4"
    >
      <div className="flex items-center gap-2">
        <h3 id="project-instructions-title" className="flex-1 text-card-title font-semibold">
          {t("Proje talimatı")}
        </h3>
        {rightsOf(project).edit && (
          <Button variant="outline" size="sm" onClick={onEdit}>
            {text ? t("Düzenle") : t("Talimat ekle")}
          </Button>
        )}
      </div>
      {text ? (
        <>
          <p className="line-clamp-[10] text-label break-words whitespace-pre-line">{text}</p>
          <div className="flex flex-wrap items-center gap-x-3">
            <span className="flex-1 text-xs whitespace-nowrap text-muted-foreground tabular-nums">
              {t("{{n}} / {{max}} karakter", { n: formatNumber(messageLength(text)), max: formatNumber(max) })}
            </span>
            {isLongInstructions(text) && <InstructionsReader text={text} />}
          </div>
        </>
      ) : (
        <p className="text-label text-muted-foreground">
          {rightsOf(project).edit
            ? t(
                "Talimat yok. Bu projedeki her sohbette uyulmasını istediğin kuralları yaz: dil, biçim, bağlam, kaçınılacaklar."
              )
            : t("Bu projede talimat yok. Eklemeyi projeyi düzenleyebilenler yapar.")}
        </p>
      )}
      <p className="border-t pt-2.5 text-xs text-muted-foreground">
        {t("Talimat bu projedeki herkesin sohbetine eklenir. Kurumunun kuralları ve talimatı her zaman önce gelir.")}
      </p>
    </aside>
  )
}

/** "Bu projedeki sohbetlerin": yalnızca kişinin kendi sohbetleri, dört durum; boşken ne yapılacağını söyler. */
export function ProjectChats({
  own,
  conversations,
  loading,
  error,
  onRetry,
  onOpen,
}: {
  /** Kendi projesi: gizlilik cümlesi sahibine göre */
  own: boolean
  conversations: Conversation[] | undefined
  loading: boolean
  error: unknown
  onRetry: () => void
  onOpen: (c: Conversation) => void
}) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="project-chats-title" className="flex w-full flex-col gap-2 text-left">
      <h3 id="project-chats-title" className="text-card-title font-semibold">
        {t("Bu projedeki sohbetlerin")}
      </h3>
      <p className="text-label text-muted-foreground">
        {own
          ? t("Projeyi paylaştığın kişiler sohbetlerini görmez; sen de onlarınkini görmezsin.")
          : t("Proje sahibi ve paylaşılan kişiler sohbetlerini görmez.")}
      </p>
      {loading ? (
        <LoadingSkeleton rows={2} />
      ) : error ? (
        <ErrorState error={error} onRetry={onRetry} />
      ) : !conversations?.length ? (
        <p className="rounded-lg border border-dashed bg-card p-4 text-muted-foreground">
          {t(
            "Bu projede henüz sohbetin yok. Yukarıya ilk sorunu yaz; sohbet proje talimatıyla cevaplanır ve burada listelenir."
          )}
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {conversations.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                onClick={() => onOpen(c)}
                className="flex min-h-12 w-full items-center gap-3 rounded-lg border bg-card px-4 py-2 text-left outline-none hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                <MessageSquareIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                <span className="min-w-0 flex-1 truncate text-sm">{c.title}</span>
                <span className="shrink-0 text-xs text-muted-foreground">{formatDate(c.updated_at)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

/** Yazma alanının alt çubuğunda asistan seçicinin yerinde: proje sohbeti yalnızca genel asistanla. */
export function ProjectChip({ name }: { /** Projeye erişim kalktıysa `null`: ad yazılmaz */ name: string | null }) {
  const { t } = useTranslation()
  return (
    <span className="flex min-h-11 max-w-64 min-w-0 items-center gap-1.5 rounded-full bg-muted px-3 text-sm text-muted-foreground sm:min-h-9">
      <FolderIcon aria-hidden className="size-4 shrink-0" />
      <span className="truncate">{name === null ? t("Projesiz sohbet") : t("Proje: {{name}}", { name })}</span>
    </span>
  )
}

/** Proje sohbetinin üstünde: hangi projede ve talimatla cevaplandığı. */
export function ProjectTag({ name }: { name: string }) {
  const { t } = useTranslation()
  return (
    <span className="mx-auto flex w-full max-w-3xl">
      <span className="flex max-w-full items-center gap-1.5 rounded-full bg-muted px-2.5 py-1 text-xs text-muted-foreground">
        <FolderIcon aria-hidden className="size-3 shrink-0" />
        <span className="truncate">{t("{{name}} projesinde · proje talimatıyla", { name })}</span>
      </span>
    </span>
  )
}

/** 404 / 403 ekranı: kart, açıklama ve tek dönüş düğmesi. */
function NoticeScreen({ title, text, action }: { title: string; text: string; action?: ReactNode }) {
  return (
    <div className="flex flex-1 items-center justify-center py-8">
      <div className="flex max-w-md flex-col items-start gap-2.5 rounded-xl border bg-card p-6">
        <h2 className="text-xl font-semibold">{title}</h2>
        <p className="text-muted-foreground">{text}</p>
        {action}
      </div>
    </div>
  )
}

/** Proje yok ya da seninle paylaşılmıyor (kurum yöneticisi dahil): varlığı ele vermez. */
export function ProjectNotFound({ onBack }: { onBack: () => void }) {
  const { t } = useTranslation()
  return (
    <NoticeScreen
      title={t("Proje bulunamadı")}
      text={messageForCode("project_not_found")}
      action={<Button onClick={onBack}>{t("Projelerime dön")}</Button>}
    />
  )
}

/** Kurumda projeler kapalı (`projects_per_user = 0`, 403 `projects_disabled`). */
export function ProjectsOff({ onBack }: { onBack: () => void }) {
  const { t } = useTranslation()
  return (
    <NoticeScreen
      title={t("Projeler kurumunda kapalı")}
      text={messageForCode("projects_disabled")}
      action={<Button onClick={onBack}>{t("Genel sohbete dön")}</Button>}
    />
  )
}

/** Kurumda genel sohbet kapalı: projeler genel sohbetin içinde, bu yüzden açılamaz (kısıt değil, genel asistan anahtarı).
 * `onBack` yoksa (kurumda kullanılabilir asistan da yok) dönüş düğmesi yok: gidilecek açık sohbet yok. */
export function GeneralOff({ onBack }: { onBack?: () => void }) {
  const { t } = useTranslation()
  return (
    <NoticeScreen
      title={t("Genel sohbet kurumunda kapalı")}
      text={t(
        "Projeler genel sohbetin içinde çalışır; kurum yöneticin genel sohbeti kapattığı için şu an açılamaz. Projelerin silinmedi; genel sohbet yeniden açıldığında burada görünür."
      )}
      action={onBack && <Button onClick={onBack}>{t("Sohbete dön")}</Button>}
    />
  )
}
