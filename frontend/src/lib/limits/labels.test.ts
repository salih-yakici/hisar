import { describe, expect, it } from "vitest"

import { customerLimits, formatLimit, limitLabel } from "./labels"

describe("kısıt etiketi ve biçimi", () => {
  it("birimler seçili dilde; 0 sınırsız; bayt formatBytes", () => {
    expect(formatLimit("request_output_tokens", 100000)).toBe("100.000 token")
    expect(formatLimit("document_max_bytes", 52428800)).toBe("50 MB")
    expect(formatLimit("search_per_minute", 30)).toBe("30 / dakika")
    expect(formatLimit("users_per_tenant", 0)).toBe("sınırsız")
    expect(formatLimit("bilinmeyen", 7)).toBe("7")
  })

  it("müşteriye platform iç kısıtları gösterilmez, bilinmeyen anahtar atlanır", () => {
    const rows = customerLimits({
      request_output_tokens: 8000,
      login_per_minute_per_ip: 10,
      embed_batch_size: 32,
      yeni: 1,
    })
    expect(rows.map((r) => r.key)).toEqual(["request_output_tokens"])
  })

  it("sohbet iletisi sınırının etiketi ve biçimi (GSA K4)", () => {
    expect(limitLabel("chat_message_max_chars")).toBe("Sohbette bir iletinin uzunluğu (karakter)")
    expect(formatLimit("chat_message_max_chars", 60000)).toBe("60.000")
  })

  it("saklanan adım sınırı: 0 sınırsız değil kapalı (KAY)", () => {
    expect(limitLabel("conversation_steps_chars")).toBe("Cevabın saklanan araç adımları (karakter, 0 = saklanmaz)")
    expect(formatLimit("conversation_steps_chars", 60000)).toBe("60.000")
    expect(formatLimit("conversation_steps_chars", 0)).toBe("kapalı")
  })

  it("arama sınırının etiketi kapsamını söyler (MH S5)", () => {
    expect(limitLabel("search_per_minute")).toBe("Dakikada arama (kurum geneli; portal ve API birlikte)")
  })

  it("customerLimits: anahtar listesi verilmezse kurum ayarlarındaki satırlar, verilirse yalnızca onlar (MH)", () => {
    const limits = { request_output_tokens: 8000, team_rpm: 600, search_per_minute: 60, agent_calls_per_minute: 30 }
    expect(customerLimits(limits).map((r) => r.key)).toEqual([
      "request_output_tokens",
      "agent_calls_per_minute",
      "search_per_minute",
    ])
    expect(customerLimits(limits, ["team_rpm"])).toEqual([
      { key: "team_rpm", label: "Dakikada istek (kurum)", value: "600" },
    ])
    expect(customerLimits(limits, ["team_tpm"])).toEqual([])
  })

  it("kod çalıştırma sırasının kısıtları okunur adla (CAK)", () => {
    expect(limitLabel("sandbox_active_per_tenant")).toBe("Aynı anda çalışan kod (kurum)")
    expect(limitLabel("sandbox_active_total")).toBe("Aynı anda çalışan kod (platform)")
    expect(limitLabel("sandbox_queue_wait_s")).toBe("Sırada bekleme (kod çalıştırma)")
    expect(formatLimit("sandbox_queue_wait_s", 120)).toBe("120 sn")
  })

  // DZ4 adım 6d kısıtları ve tarayıcı sonucu (teslim şartı 5)
  it("araç sonucu ve bütçe kısıtlarının panel adı ve birimi var", () => {
    for (const key of [
      "browser_result_chars",
      "document_result_chars",
      "code_output_chars",
      "attachment_tool_reserve_tokens",
      "mcp_schema_budget_pct",
      "search_tools_results",
    ])
      expect(limitLabel(key), key).not.toBe(key)
    expect(limitLabel("search_tools_results")).toBe("Araç aramasının açtığı en çok araç")
    expect(formatLimit("attachment_tool_reserve_tokens", 4000)).toBe("4.000 token")
    expect(formatLimit("document_result_chars", 8000)).toBe("8.000")
  })

  it("konuşmacı doğrulama kısıtlarının panel adı var (KV)", () => {
    for (const key of [
      "voice_speaker_check",
      "voice_speaker_threshold_pct",
      "voice_speaker_enroll_ms",
      "voice_speaker_window_ms",
      "voice_speaker_min_ms",
      "voice_speaker_reject_streak",
    ])
      expect(limitLabel(key), key).not.toBe(key)
    expect(limitLabel("voice_speaker_check")).toBe("Konuşmacı doğrulama (1 açık, 0 kapalı)")
    expect(formatLimit("voice_speaker_window_ms", 800)).toBe("800")
  })

  it("özetten sonra kalan kısmın panel adı ve birimi var; eski anahtarın etiketi yok (BGD)", () => {
    expect(limitLabel("context_summary_keep_pct")).toBe("Özetten sonra aynen kalan kısım: özet eşiğinin yüzdesi")
    expect(formatLimit("context_summary_keep_pct", 40)).toBe("40")
    expect(limitLabel("context_summary_keep")).toBe("context_summary_keep")
  })

  it("sunum kısıtlarının panel adı ve birimi var (SM)", () => {
    for (const key of [
      "presentation_template_max_bytes",
      "presentation_template_unpacked_max_bytes",
      "presentation_templates_per_tenant",
      "presentation_logo_max_bytes",
      "presentation_slides_max",
      "presentation_render_timeout_s",
    ])
      expect(limitLabel(key), key).not.toBe(key)
    expect(formatLimit("presentation_template_max_bytes", 20971520)).toBe("20\u00a0MB")
    expect(formatLimit("presentation_templates_per_tenant", 10)).toBe("10")
  })

  it("web araması kısıtları: bayrak açık / kapalı, aylık sınırda 0 sınırsız; ikisi de kurum ayarlarında (WA)", () => {
    expect(limitLabel("web_search_allowed")).toBe("Asistanlar internette arayabilir")
    expect(formatLimit("web_search_allowed", 1)).toBe("açık")
    expect(formatLimit("web_search_allowed", 0)).toBe("kapalı")
    expect(formatLimit("web_searches_per_month", 300)).toBe("300")
    expect(formatLimit("web_searches_per_month", 0)).toBe("sınırsız")
    expect(customerLimits({ web_search_allowed: 0, web_searches_per_month: 300 })).toEqual([
      { key: "web_search_allowed", label: "Asistanlar internette arayabilir", value: "kapalı" },
      { key: "web_searches_per_month", label: "Aylık web araması (kurum geneli)", value: "300" },
    ])
  })

  it("kurumda sunum hazırlama: bayrak açık / kapalı, kurum ayarlarında (GY 9c)", () => {
    expect(limitLabel("presentations_allowed")).toBe("Asistanlar sunum hazırlayabilir")
    expect(formatLimit("presentations_allowed", 1)).toBe("açık")
    expect(formatLimit("presentations_allowed", 0)).toBe("kapalı")
    expect(customerLimits({ presentations_allowed: 0, presentation_slides_max: 30 })).toEqual([
      { key: "presentations_allowed", label: "Asistanlar sunum hazırlayabilir", value: "kapalı" },
    ])
  })

  it("sohbette resim: bayrak açık / kapalı, kurum ayarlarında (GR, K4)", () => {
    expect(limitLabel("image_input_allowed")).toBe("Sohbette resim açık")
    expect(formatLimit("image_input_allowed", 1)).toBe("açık")
    expect(formatLimit("image_input_allowed", 0)).toBe("kapalı")
    expect(customerLimits({ image_input_allowed: 0 })).toEqual([
      { key: "image_input_allowed", label: "Sohbette resim açık", value: "kapalı" },
    ])
  })

  it("proje kısıtlarının panel adı ve birimi var; kullanıcı başına projede 0 kapalı (KPA)", () => {
    expect(limitLabel("projects_per_user")).toBe("Kullanıcı başına proje (0 = kurumda kapalı)")
    expect(limitLabel("project_instructions_chars")).toBe("Proje talimatı (karakter; 0 = talimat yazılamaz)")
    expect(formatLimit("projects_per_user", 20)).toBe("20")
    expect(formatLimit("projects_per_user", 0)).toBe("kapalı")
    expect(formatLimit("project_instructions_chars", 4000)).toBe("4.000")
    // Sunucuda 0 talimat yazılamaz demek; panel "sınırsız" göstermez
    expect(formatLimit("project_instructions_chars", 0)).toBe("kapalı")
  })

  it("hazır prompt kısıtının panel adı ve birimi var; 0 eklenemez demek, sınırsız değil (PPY)", () => {
    expect(limitLabel("project_prompts_max")).toBe("Proje başına hazır prompt (0 = eklenemez)")
    expect(formatLimit("project_prompts_max", 20)).toBe("20")
    expect(formatLimit("project_prompts_max", 0)).toBe("kapalı")
  })

  it("proje paylaşımı kısıtlarının panel adı ve birimi var; 0 paylaşım kapalı (PPY)", () => {
    expect(limitLabel("project_shares_max")).toBe("Proje başına paylaşım: kişi ve grup (0 = paylaşım kapalı)")
    expect(formatLimit("project_shares_max", 50)).toBe("50")
    expect(formatLimit("project_shares_max", 0)).toBe("kapalı")
    expect(limitLabel("project_share_search_per_minute")).toBe("Proje paylaşımında kişi araması: kişi başına dakikada")
    expect(formatLimit("project_share_search_per_minute", 60)).toBe("60\u00a0/\u00a0dakika")
  })

  it("plan kısıtlarının panel adı ve birimi var; plana geçişte 0 kapalı (PY)", () => {
    for (const key of ["plan_steps_per_run", "plan_timeout_s", "plan_token_budget", "plan_escalate_after_calls"])
      expect(limitLabel(key), key).not.toBe(key)
    expect(formatLimit("plan_timeout_s", 600)).toBe("600 sn")
    expect(formatLimit("plan_token_budget", 200000)).toBe("200.000\u00a0token")
    expect(formatLimit("plan_steps_per_run", 8)).toBe("8")
    expect(formatLimit("plan_escalate_after_calls", 3)).toBe("3")
    expect(formatLimit("plan_escalate_after_calls", 0)).toBe("kapalı")
  })

  it("koşu ayrıntısı kaydı: bayrak, saklama ve uzunluk; kurum ayarları özetine kaynak gelmeden girmez (KAY)", () => {
    expect(limitLabel("run_detail_allowed")).toBe("Koşu ayrıntısı kaydı açık")
    expect(formatLimit("run_detail_allowed", 1)).toBe("açık")
    expect(formatLimit("run_detail_allowed", 0)).toBe("kapalı")
    expect(limitLabel("run_detail_retention_days")).toBe("Koşu ayrıntısı saklama")
    expect(formatLimit("run_detail_retention_days", 30)).toBe("30 gün")
    expect(limitLabel("run_detail_text_chars")).toBe("Koşu ayrıntısında bir metnin uzunluğu (karakter)")
    expect(formatLimit("run_detail_text_chars", 2000)).toBe("2.000")
    expect(limitLabel("run_detail_run_chars")).toBe("Koşu başına saklanan ayrıntı (karakter)")
    expect(formatLimit("run_detail_run_chars", 60000)).toBe("60.000")
    expect(customerLimits({ run_detail_allowed: 1, run_detail_retention_days: 30 })).toEqual([])
  })

  it("bağlantı sağlığı kısıtlarının panel adı ve birimi var; aralık 0 = kapalı (ARC)", () => {
    for (const key of [
      "connection_health_interval_min",
      "connection_slow_ms",
      "connection_check_timeout_s",
      "connection_checks_per_hour",
    ])
      expect(limitLabel(key), key).not.toBe(key)
    expect(formatLimit("connection_health_interval_min", 0)).toBe("kapalı")
    expect(formatLimit("connection_health_interval_min", 10)).toBe("10")
    expect(formatLimit("connection_slow_ms", 3000)).toBe("3.000")
    expect(formatLimit("connection_check_timeout_s", 10)).toBe(formatLimit("tool_call_timeout_s", 10))
    expect(formatLimit("connection_checks_per_hour", 60)).toBe("60\u00a0/\u00a0saat")
  })
})
