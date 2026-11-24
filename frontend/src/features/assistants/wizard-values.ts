/** Sihirbaz değerleri: boş / şablondan / asistandan form değerleri ve tanıma çevirme (saf). */
import { VOICE_OFF, checklistItems, wizardSchema } from "@/features/assistants/schemas"
import type { WizardValues } from "@/features/assistants/schemas"
import type { Assistant, Definition, Template } from "@/features/assistants/types"
import { DEFAULT_RETRIEVAL_MODE, RETRIEVAL_TOOL } from "@/features/assistants/retrieval"

export const FIELD_NAMES = Object.keys(wizardSchema.shape) as (keyof WizardValues)[]
/** Boş asistan (şablonsuz): araçsız, genel bir talimatla başlar; hepsi sonraki adımlarda değişir. */
export const BLANK: Partial<WizardValues> = {
  template_slug: "",
  tools: [],
  skills: [],
  stream: true,
  model: "strong",
  temperature: 0.2,
  max_tool_calls: 8,
  output_format: "markdown",
  system_prompt:
    "Sen kurumun asistanısın. Sorulara kısa, doğru ve Türkçe cevap ver. Bilmediğin ya da araçlardan gelmeyen bilgiyi uydurma.",
}
export function fromTemplate(t: Template): Partial<WizardValues> {
  const d = t.definition
  return {
    template_slug: t.slug,
    tools: d.tools,
    skills: d.skills ?? [],
    mcp: [],
    mcp_write: false,
    stream: d.stream ?? true,
    model: d.model,
    temperature: d.temperature ?? 0.2,
    max_tool_calls: d.max_tool_calls ?? 8,
    output_format: d.output_format ?? "markdown",
    retrieval_mode: d.retrieval_mode ?? DEFAULT_RETRIEVAL_MODE,
    system_prompt: d.system_prompt,
  }
}
export function fromAssistant(a: Assistant): WizardValues {
  const d = a.definition
  return {
    template_slug: a.template_slug ?? "",
    name: a.name,
    description: a.description ?? "",
    collection_ids: a.collection_ids,
    tools: d.tools,
    skills: d.skills ?? [],
    mcp: d.mcp ?? [],
    mcp_write: d.mcp_write ?? false,
    code_exec: d.code_exec ?? false,
    code_network: d.code_network ?? false,
    planning: d.planning ?? false,
    subtasks: d.subtasks ?? false,
    user_memory: d.user_memory ?? false,
    assistant_memory: d.assistant_memory ?? false,
    plan_approval: d.plan_approval ?? false,
    task_memory: d.task_memory ?? false,
    browser: d.browser ?? false,
    browser_read_only: d.browser_read_only ?? false,
    retrieval_mode: d.retrieval_mode ?? DEFAULT_RETRIEVAL_MODE,
    voice: d.voice
      ? {
          ...d.voice,
          enabled: true,
          filler: d.voice.filler ?? true,
          filler_after_s: d.voice.filler_after_s ?? 2,
          silence_check: d.voice.silence_check ?? true,
          checklist: (d.voice.checklist ?? []).join("\n"),
        }
      : VOICE_OFF,
    api_write: d.api_write ?? "off",
    api_auto_tools: d.api_auto_tools ?? [],
    delegates: d.delegates ?? [],
    stream: d.stream ?? true,
    model: d.model,
    temperature: d.temperature ?? 0.2,
    max_tool_calls: d.max_tool_calls ?? 8,
    output_format: d.output_format ?? "markdown",
    system_prompt: d.system_prompt,
  }
}
export function definitionOf(v: WizardValues): Definition {
  return {
    max_tool_calls: v.max_tool_calls,
    model: v.model,
    system_prompt: v.system_prompt.trim(),
    tools: v.tools,
    skills: v.skills,
    mcp: v.mcp,
    mcp_write: v.mcp.length > 0 && v.mcp_write,
    code_exec: v.code_exec,
    code_network: v.code_exec && v.code_network,
    planning: v.planning,
    subtasks: v.subtasks,
    user_memory: v.user_memory,
    assistant_memory: v.assistant_memory,
    plan_approval: v.plan_approval,
    task_memory: v.task_memory,
    browser: v.browser,
    browser_read_only: v.browser_read_only,
    // Doküman araması yokken kip anlamsız: varsayılan gider (backend de varsayılana indirir)
    retrieval_mode: v.tools.includes(RETRIEVAL_TOOL) ? v.retrieval_mode : DEFAULT_RETRIEVAL_MODE,
    voice: v.voice.enabled
      ? {
          voice: v.voice.voice,
          greeting: v.voice.greeting.trim(),
          interruptions: v.voice.interruptions,
          silence_s: v.voice.silence_s,
          max_minutes: v.voice.max_minutes,
          handoff: v.voice.handoff.trim(),
          filler: v.voice.filler,
          filler_after_s: v.voice.filler_after_s,
          silence_check: v.voice.silence_check,
          checklist: checklistItems(v.voice.checklist),
        }
      : null,
    api_write: v.mcp.length > 0 && v.mcp_write ? v.api_write : "off",
    api_auto_tools: v.mcp.length > 0 && v.mcp_write && v.api_write === "auto" ? v.api_auto_tools : [],
    delegates: v.delegates,
    stream: v.stream,
    temperature: v.temperature,
    output_format: v.output_format,
  }
}
