import type { ComponentProps } from "react"
import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { GENERAL_ASSISTANT, DOCUMENT_ASSISTANT } from "@/lib/builtin-assistants"
import { useOpenConversation } from "@/lib/chat/hooks"
import { chatImages } from "@/lib/chat/images"
import { useGeneralIdentity, useProjectsEnabled } from "@/lib/tenant-limits/hooks"
import { lostProject } from "@/features/conversations/project-access"
import { parseTarget } from "@/features/conversations/target"
import type { ChatSettings } from "@/features/conversations/types"
import { ReasoningPicker } from "./reasoning-picker"
import { TargetChat } from "./target-chat"

/** Ekrana göre değişen parçalar: boş sohbetin düzeni ve yazma alanının çevresi */
type ChatSlots = Pick<
  ComponentProps<typeof TargetChat>,
  | "conversationId"
  | "asked"
  | "onActive"
  | "onMissing"
  | "intro"
  | "examples"
  | "welcome"
  | "tools"
  | "afterComposer"
  | "onSend"
  | "prompts"
  | "composerRef"
>

/**
 * Hedefin sohbeti, kurumun ve kişinin ayarlarıyla: düşünme seçimi, ek, ham yükleme, resim, konuşan, ses, saklama notları ve kapalı
 * ya da erişilemeyen projenin şeridi tek yerde; Sohbet ekranı ve proje sayfası aynı bileşeni kurar. Hedef değişince çağıran `key` ile
 * yeniden kurar.
 */
export function ChatSurface({
  value,
  projectId,
  generalEnabled,
  general,
  assistants,
  notice,
  attachmentMax,
  startVoice,
  startGeneralVoice,
  dictation,
  voiceRetentionDays,
  imageInput,
  tools,
  ...slots
}: ChatSettings &
  ChatSlots & {
    /** Hedefin adresteki değeri (`target.ts`) */
    value: string
    /** Kişisel projenin sohbeti (KPA); yalnızca genel hedefle */
    projectId?: string
  }) {
  const { t } = useTranslation()
  const projectsOn = useProjectsEnabled()
  const identity = useGeneralIdentity()
  const target = parseTarget(value)
  const current = target.kind === "assistant" ? assistants.find((a) => a.id === target.id) : undefined
  const speakerName =
    target.kind === "general"
      ? identity.name
      : target.kind === "collection"
        ? t("Doküman asistanı")
        : (current?.name ?? t("Asistan"))
  const speakerAvatar = (size: "sm" | "md" | "xl") => (
    <AssistantAvatar
      avatar={target.kind === "general" ? identity.avatar : current?.avatar}
      seed={
        target.kind === "general"
          ? GENERAL_ASSISTANT
          : target.kind === "collection"
            ? DOCUMENT_ASSISTANT
            : (current?.slug ?? value)
      }
      name={speakerName}
      assistantId={current?.id}
      size={size}
    />
  )
  const startCall =
    target.kind === "general"
      ? startGeneralVoice
      : current?.voice && startVoice
        ? () => startVoice(current.id)
        : undefined
  const voice = startCall && {
    start: startCall,
    orb: speakerAvatar("xl"),
    title:
      target.kind === "general" && !identity.given
        ? t("Genel asistanla sesli görüşme")
        : t("{{name}} ile sesli görüşme", { name: speakerName }),
    note:
      target.kind === "general"
        ? t(
            "Genel sohbetin sesli görüşmesi belge araması ve öteki yetenekler olmadan çalışır ve bu sohbete yazılmaz; yazısı denetim için {{days}} gün saklanır ve kurumunda görüşme kayıtlarını görme yetkisi olanlar okuyabilir, ses saklanmaz.",
            { days: voiceRetentionDays }
          )
        : t(
            "Sesli görüşme yayındaki sürümle yapılır ve bu sohbete yazılmaz; yazısı denetim için {{days}} gün saklanır, ses saklanmaz.",
            { days: voiceRetentionDays }
          ),
    // Yazdırma mikrofonunun yanında ayırt edilsin: dalga simgesi, "Sesli görüşme başlat"
    call: true,
  }
  // Görüşme düğmesine basmadan önce görünür: yazının saklandığı ve kimin okuyabildiği (security şart 10)
  const generalVoiceNotice = startGeneralVoice
    ? t(
        "Sesli görüşmenin yazısı denetim için {{days}} gün saklanır; kurumunda görüşme kayıtlarını görme yetkisi olanlar okuyabilir.",
        { days: voiceRetentionDays }
      )
    : undefined
  const open = useOpenConversation(slots.conversationId)
  // Kurum projeleri kapattıysa eski proje sohbeti talimatsız sürer (devamda yalnızca conversation_id gider)
  // Yalnızca kısıt 0 nedeniyle (genel sohbet kapalıysa neden o; projeyle ilgili şerit yok)
  const orphan = generalEnabled && !projectsOn && !!open?.project_id
  // Projesine artık erişemediği sohbet de sürer (PPY); proje adı yazılmaz, yeniden paylaşılınca not kalkar
  const lost = generalEnabled && lostProject(open, projectId)
  return (
    <TargetChat
      {...slots}
      tools={
        <>
          {tools}
          {/* Yalnız genel hedefte; kurumun ayarı okunamadıysa yok (yanlış kurum seviyesi yazılmaz, GDS) */}
          {target.kind === "general" && general && <ReasoningPicker orgEffort={general.reasoning_effort} />}
        </>
      }
      target={projectId ? { kind: "general", projectId } : target}
      notice={target.kind === "general" ? generalVoiceNotice : notice}
      attachmentMax={attachmentMax}
      // Genel hedefte ek ve ham dosya kurum anahtarından: dosya ekleme kapalıysa ek düğmesi yok (GY kabul 1)
      attach={target.kind !== "general" || !!general?.file_upload}
      rawUpload={target.kind === "general" ? !!(general?.code_exec && general.file_upload) : !!current?.code_exec}
      images={chatImages(target.kind === "general" ? general?.image_input : current?.image_input, imageInput)}
      speaker={{ name: speakerName, avatar: speakerAvatar("sm") }}
      banner={
        (orphan || lost) && (
          <p role="status" className="rounded-md bg-warning/10 px-2.5 py-1.5 text-label text-foreground">
            {lost
              ? t(
                  "Bu sohbetin açıldığı projeye artık erişimin yok. Sohbetin sende kalır ve devam edebilirsin; yeni cevaplara proje talimatı eklenmez."
                )
              : t(
                  "Bu sohbet bir projede açılmıştı; kurumun projeleri kapattığı için proje talimatı artık cevaplara eklenmiyor. Sohbete devam edebilirsin."
                )}
          </p>
        )
      }
      voice={voice}
      dictation={dictation}
    />
  )
}
