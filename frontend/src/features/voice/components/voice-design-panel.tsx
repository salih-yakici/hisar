import { RefreshCwIcon, SparklesIcon } from "lucide-react"
import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "cn"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import { designCandidateUrl } from "../api"
import type { components } from "@/lib/api-types.gen"
import { useCreateDesignedVoice, useDesignCandidates } from "../hooks/use-library"

/** Ses adının üst sınırı (backend ile aynı). */
const NAME_MAX = 60
// DZ6 (SON F1): İngilizce değer satırları eski değerlerin yanında; eski satırlar F3'te silinir
type DesignGender = components["schemas"]["DesignIn"]["gender"]
/** Tasarlanan sesin tını seçenekleri: sunucunun kabul ettiği değerler (DZ6). */
const GENDER_CHOICES = ["female", "male"] as const satisfies readonly DesignGender[]
const GENDER_LABEL = { kadin: k("Kadın"), erkek: k("Erkek"), female: k("Kadın"), male: k("Erkek") } as const

/** Ses tasarla: model rastgele yapay sesler üretir; dinle, birini seç, ad ve tını ver → kurum sesi (başka bir
 * yönetici onaylar). Tarif kutusu yok: model tarifle ses seçemiyor; adaylar her üretimde farklı. */
export function VoiceDesignPanel({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation()
  const ids = { name: useId(), description: useId(), prompt: useId(), promptHelp: useId() }
  const [prompt, setPrompt] = useState("")
  const generate = useDesignCandidates()
  const create = useCreateDesignedVoice()
  const [picked, setPicked] = useState<string | null>(null)
  const [name, setName] = useState("")
  const [gender, setGender] = useState<DesignGender | null>(null)
  const [description, setDescription] = useState("")
  const candidates = generate.data ?? []
  const nameError = name.trim().length > NAME_MAX ? t("Ad en fazla {{max}} karakter.", { max: NAME_MAX }) : null
  const ready = picked && name.trim() && !nameError && gender

  const save = () => {
    if (!picked || !gender) return
    create.mutate(
      { candidate_id: picked, name: name.trim(), gender, description: description.trim() },
      {
        onSuccess: (voice) => {
          toast.success(t("{{name}} kaydedildi; başka bir yönetici dinleyip onaylayınca kullanıma açılır.", voice))
          onDone()
        },
        onError: (err) => toast.error(errorMessage(err)),
      }
    )
  }

  return (
    <section
      aria-label={t("Ses tasarla")}
      className="flex flex-col gap-4 rounded-xl border border-t-4 border-t-voice bg-card p-5 sm:p-6"
    >
      <div className="flex flex-col gap-1">
        <h2 className="text-base font-medium">{t("Ses tasarla")}</h2>
        <p className="text-sm text-muted-foreground">
          {t(
            "Model her seferinde farklı, yapay sesler üretir; kimsenin sesi olmadığı için rıza gerekmez. Dinle, beğendiğini seç, ad ve tını ver."
          )}
        </p>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={ids.prompt}>{t("Nasıl bir ses? (isteğe bağlı, deneysel)")}</Label>
        <Textarea
          id={ids.prompt}
          rows={2}
          maxLength={300}
          value={prompt}
          aria-describedby={ids.promptHelp}
          placeholder={t("ör. Otuzlu yaşlarda, sıcak ve sakin, güven veren bir kadın sesi")}
          onChange={(e) => setPrompt(e.target.value)}
        />
        <p id={ids.promptHelp} className="text-xs text-muted-foreground">
          {t("Model tarife şu an her zaman uymuyor; adayları dinleyerek seç, tınıyı kendin işaretle.")}
        </p>
      </div>
      <Button
        variant={candidates.length ? "outline" : "default"}
        className={cn("self-start", !candidates.length && "bg-voice text-voice-foreground hover:bg-voice/90")}
        disabled={generate.isPending}
        onClick={() => {
          setPicked(null)
          generate.mutate({ count: 3, prompt }, { onError: (err) => toast.error(errorMessage(err)) })
        }}
      >
        {candidates.length ? <RefreshCwIcon aria-hidden /> : <SparklesIcon aria-hidden />}
        {generate.isPending ? t("Üretiliyor…") : candidates.length ? t("Yeni adaylar üret") : t("Aday üret")}
      </Button>

      {candidates.length > 0 && (
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-1 text-sm font-medium">{t("Adaylar")}</legend>
          {candidates.map((c, n) => (
            <label
              key={c.id}
              className={cn(
                "flex flex-wrap items-center gap-3 rounded-md border p-3",
                picked === c.id && "border-voice bg-voice/5"
              )}
            >
              <input
                type="radio"
                name="design-candidate"
                className="size-4 accent-voice"
                checked={picked === c.id}
                onChange={() => setPicked(c.id)}
              />
              <span className="text-sm font-medium">{t("Aday {{n}}", { n: n + 1 })}</span>
              <audio controls preload="none" src={designCandidateUrl(c.id)} className="h-9 max-w-full flex-1" />
            </label>
          ))}
        </fieldset>
      )}

      {picked && (
        <div className="flex flex-col gap-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={ids.name}>{t("Sesin adı")}</Label>
              <Input
                id={ids.name}
                value={name}
                autoComplete="off"
                aria-invalid={!!nameError}
                placeholder={t("ör. Selin")}
                onChange={(e) => setName(e.target.value)}
              />
              {nameError && <p className="text-sm text-destructive">{nameError}</p>}
            </div>
            <fieldset className="flex flex-col gap-1.5">
              <legend className="text-sm font-medium">{t("Tını")}</legend>
              <div className="flex min-h-9 items-center gap-4">
                {GENDER_CHOICES.map((g) => (
                  <label key={g} className="flex items-center gap-2 text-sm">
                    <input
                      type="radio"
                      name="design-gender"
                      className="size-4 accent-voice"
                      checked={gender === g}
                      onChange={() => setGender(g)}
                    />
                    {t(GENDER_LABEL[g])}
                  </label>
                ))}
              </div>
            </fieldset>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={ids.description}>{t("Açıklama (isteğe bağlı)")}</Label>
            <Input
              id={ids.description}
              value={description}
              maxLength={200}
              placeholder={t("Nerede kullanılacak, ör. çağrı merkezi karşılama")}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        <Button
          disabled={!ready || create.isPending}
          className="bg-voice text-voice-foreground hover:bg-voice/90"
          onClick={save}
        >
          {create.isPending ? t("Kaydediliyor…") : t("Kaydet ve onaya gönder")}
        </Button>
        <Button variant="ghost" onClick={onDone}>
          {t("Vazgeç")}
        </Button>
      </div>
    </section>
  )
}
