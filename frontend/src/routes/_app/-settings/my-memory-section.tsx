import { MyMemory } from "@/features/memory/components/my-memory"
import { useGeneralAssistant } from "@/features/tenant/hooks/use-tenant"
import { generalCapabilities } from "@/features/tenant/schemas"

/** Belleğim bölümü (AM5, GY): kurum genel asistanı ve genel sohbet belleğini açmışsa "Genel sohbette hatırla" anahtarı
 * da görünür. Kurum ayarı okunamazsa ya da yüklenmediyse anahtar yok (özellikler birbirini içe aktarmaz; birleşim burada). */
export function MyMemorySection() {
  const general = useGeneralAssistant()
  const allowed = general.data ? general.data.enabled && generalCapabilities(general.data).user_memory : false
  return <MyMemory generalChatAllowed={allowed} />
}
