/* Gömülü asistan iframe'i (ADR-020). Belirteç adres çubuğundan hemen silinir, yalnızca bellekte durur.
 * Süresi dolunca üst sayfaya "hisar:token-expired" gönderilir; SDK getToken ile yenisini yollar.
 * Üst sayfa mesajları yalnızca oturumun izinli adreslerinden kabul edilir. */
(function () {
  "use strict"
  var params = new URLSearchParams(location.search)
  var token = params.get("t") || ""
  var keep = new URLSearchParams()
  ;["theme", "lang"].forEach(function (k) { if (params.get(k)) keep.set(k, params.get(k)) })
  history.replaceState(null, "", location.pathname + (keep.toString() ? "?" + keep : ""))

  /* Metinler (ADR-023): dil sunucunun yazdığı <html lang>'dan; bilinmeyen dil Türkçe. */
  var EN = document.documentElement.lang === "en"
  var T = EN ? {
    sources: "Sources", page: "p.", typing: "The assistant is typing…",
    queued: "Busy right now; you are number {n} in line. It starts automatically.", tool: "Using a tool…",
    skill: "Reading instructions…", approval: "Your approval is needed: {tool}", approve: "Approve", reject: "Cancel",
    via: "Sub-assistant {name} wants to do this",
    unknown: ["This action may have already been done.", " The previous attempt timed out and the system did not respond."],
    wrote: { done: "The action was done, but something went wrong afterwards. Don't request the same action again.",
      no_reply: "The system did not respond; the action may have been done. Don't request it again right away." },
    approved: "Approved", rejected: "Cancelled", files: "Files", download: "Download",
    renewing: "Renewing the session…", generic: "Something went wrong; try again.",
    dry: "DRY RUN: {tools} was not sent to the real system (preview).",
    steps: { search_documents: "Searching the documents…", get_document: "Reading the document…",
      list_documents: "Looking at the document list…", calculate: "Calculating…", current_time: "Checking the time…" },
    messages: {
      embed_session_invalid: "The session has expired. Refresh the page.",
      embed_disabled: "This assistant is currently unavailable.",
      content_blocked: "The message was blocked by security rules. Change the content and try again. The organization providing this assistant sets these rules.",
      content_blocked_input: "Your message was blocked by security rules and wasn't sent to the assistant. Edit your message and send it again. The organization providing this assistant sets these rules.",
      content_blocked_output: "The assistant's answer was blocked by security rules and wasn't shown. Try rephrasing your question. The organization providing this assistant sets these rules.",
      rate_limited: "You're asking too fast; wait a moment and try again.",
      agent_busy: "The assistant is busy right now; try again shortly.",
    },
    after_write: { rate_limited: "You're asking too fast.", content_blocked: "The message was blocked by security rules. The organization providing this assistant sets these rules.",
      content_blocked_input: "Your message was blocked by security rules. The organization providing this assistant sets these rules.",
      content_blocked_output: "The assistant's answer was blocked by security rules and wasn't shown. The organization providing this assistant sets these rules." },
  } : {
    sources: "Kaynaklar", page: "s.", typing: "Asistan yazıyor…",
    queued: "Şu an yoğun; sıradasın ({n}. sıra). Sıran gelince kendiliğinden başlar.", tool: "Araç kullanıyor…",
    skill: "Yönerge okuyor…", approval: "Onayın gerekiyor: {tool}", approve: "Onayla", reject: "Vazgeç",
    via: "Alt asistan {name} bunu yapmak istiyor",
    unknown: ["Bu işlem daha önce yapılmış olabilir.", " Önceki deneme zaman aşımına uğradı, sistemden cevap gelmedi."],
    wrote: { done: "İşlem yapıldı, sonrasında bir sorun oluştu. Aynı işlemi yeniden isteme.",
      no_reply: "Sistemden cevap gelmedi, işlem yapılmış olabilir. Aynı işlemi hemen yeniden isteme." },
    approved: "Onaylandı", rejected: "Vazgeçildi", files: "Dosyalar", download: "İndir",
    renewing: "Oturum yenileniyor…", generic: "Bir sorun oluştu; tekrar dene.",
    dry: "KURU ÇALIŞTIRMA: {tools} gerçek sisteme gönderilmedi (önizleme).",
    steps: { search_documents: "Dokümanlarda arıyor…", get_document: "Dokümanı okuyor…",
      list_documents: "Doküman listesine bakıyor…", calculate: "Hesaplıyor…", current_time: "Saate bakıyor…" },
    messages: {
      embed_session_invalid: "Oturumun süresi doldu. Sayfayı yenile.",
      embed_disabled: "Bu asistan şu an kullanıma kapalı.",
      content_blocked: "İleti güvenlik kurallarına takıldı. İçeriği değiştirip yeniden deneyebilirsin. Bu kuralları asistanı sunan kurum belirler.",
      content_blocked_input: "Mesajın güvenlik kurallarına takıldı ve asistana gönderilmedi. Mesajını düzenleyip yeniden gönderebilirsin. Bu kuralları asistanı sunan kurum belirler.",
      content_blocked_output: "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Sorunu farklı biçimde sormayı deneyebilirsin. Bu kuralları asistanı sunan kurum belirler.",
      rate_limited: "Çok hızlı soruyorsun; biraz bekleyip tekrar dene.",
      agent_busy: "Asistan şu an yoğun; biraz sonra tekrar dene.",
    },
    after_write: { rate_limited: "Çok hızlı soruyorsun.", content_blocked: "İleti güvenlik kurallarına takıldı. Bu kuralları asistanı sunan kurum belirler.",
      content_blocked_input: "Mesajın güvenlik kurallarına takıldı. Bu kuralları asistanı sunan kurum belirler.",
      content_blocked_output: "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Bu kuralları asistanı sunan kurum belirler." },
  }

  var log = document.getElementById("log")
  var form = document.getElementById("form")
  var input = document.getElementById("q")
  var send = document.getElementById("send")
  var statusEl = document.getElementById("status")
  var intro = document.getElementById("intro")
  var turns = []
  var origins = []
  var waiting = null                 // belirteci dolduğu için reddedilen istek: {resend, timer}

  function setStatus(text) {
    statusEl.textContent = text || ""
    statusEl.hidden = !text
  }

  /* Sunucu hatası → Error {code, detail, side, tenant}. Taraf (KSD2 K2) yalnızca `details` içindeki {field: "side"}
   * satırından: input = ziyaretçinin iletisi, output = asistanın cevabı; yoksa bilinmiyor. Kurumun ret metni (KYR)
   * yalnızca {field: "message", issue: "tenant"} işareti varken `message`'tan; işaretsiz ileti gösterilmez. */
  function failure(err) {
    err = err || {}
    var e = new Error(err.code || "error")
    e.code = err.code || "error"
    e.detail = err.message
    var details = Array.isArray(err.details) ? err.details : []
    var side = details.filter(function (d) {
      return d && d.field === "side" && (d.issue === "input" || d.issue === "output")
    })[0]
    e.side = side ? side.issue : null
    var write = details.filter(function (d) { return d && d.field === "write" })[0]
    e.write = write ? T.wrote[write.issue] : null          // yazmadan sonraki hata (CY2)
    var tenant = details.some(function (d) { return d && d.field === "message" && d.issue === "tenant" })
    e.tenant = tenant && typeof err.message === "string" && err.message.trim() ? err.message : null
    return e
  }

  function api(path, body) {
    return fetch(path, {
      method: body ? "POST" : "GET",
      headers: Object.assign({ Authorization: "Bearer " + token }, body ? { "Content-Type": "application/json" } : {}),
      body: body ? JSON.stringify(body) : undefined,
      credentials: "omit",
    }).then(function (r) {
      return r.json().catch(function () { return {} }).then(function (data) {
        if (!r.ok) throw failure(data.error)
        return data
      })
    })
  }

  /* Akışlı sohbet (SSE, ADR-022): delta metni balona eklenir, step durum satırını günceller.
   * Akış başlamadan gelen hata normal HTTP yanıtıdır (api ile aynı biçim). */
  function stream(path, body, onEvent) {
    return fetch(path, {
      method: "POST",
      headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
      body: JSON.stringify(body),
      credentials: "omit",
    }).then(function (r) {
      if (!r.ok || !r.body) {
        return r.json().catch(function () { return {} }).then(function (data) { throw failure(data.error) })
      }
      var reader = r.body.getReader()
      var decoder = new TextDecoder()
      var buffer = ""
      var done = null
      function pump() {
        return reader.read().then(function (chunk) {
          buffer += decoder.decode(chunk.value || new Uint8Array(), { stream: !chunk.done })
          var blocks = buffer.split("\n\n")
          buffer = chunk.done ? "" : blocks.pop()
          blocks.forEach(function (block) {
            if (block.indexOf("data: ") !== 0) return
            var event = JSON.parse(block.slice(6))
            if (event.type === "error") throw failure(event)
            if (event.type === "done") done = event
            else onEvent(event)
          })
          if (chunk.done) {
            if (!done) { var e = new Error("error"); e.code = "error"; throw e }
            return done
          }
          return pump()
        })
      }
      return pump()
    })
  }

  function originAllowed(origin) {
    return origins.some(function (o) {
      if (o.indexOf("://*.") === -1) return o === origin
      var scheme = o.split("://")[0]
      var suffix = o.split("://*")[1]
      return origin.indexOf(scheme + "://") === 0 && origin.slice(-suffix.length) === suffix
    })
  }

  function bubble(kind, text) {
    if (intro) { intro.remove(); intro = null }
    var el = line(log, "div", "msg " + kind, text)
    log.scrollTop = log.scrollHeight
    return el
  }

  function sourceLabel(s) {
    return [s.filename, (s.heading_path || []).join(" › "), s.page_from != null ? T.page + s.page_from : ""]
      .filter(Boolean).join(" · ")
  }

  /* Grafik bloğu (`hisar-chart`, SM) pencerede çizilmez, gizlenir: kapanmamış blok ve akışta yarım açılış çiti de
   * görünmez. Konuşma geçmişine cevap olduğu gibi gider. */
  var CHART = /```hisar-chart[\s\S]*?(```|$)/g
  var CHART_OPEN = "```hisar-chart"

  function shown(text) {
    var s = text.replace(CHART, "")
    var i = s.lastIndexOf("\n") + 1
    var outside = s.slice(0, i).split("```").length % 2 === 1                // son satır başka bloğun kapanışı değil
    if (outside && i < s.length && CHART_OPEN.indexOf(s.slice(i)) === 0) s = s.slice(0, i)
    return s.replace(/\n{3,}/g, "\n\n").trim()
  }

  function answer(data, el) {
    var text = shown(data.answer)
    if (!text) { if (el) el.remove(); return }             // boş cevap (dosya, onay kartı): balon yok
    if (el) el.textContent = text
    else el = bubble("bot", text)
    var cited = {}
    ;(text.match(/\[(\d+)\]/g) || []).forEach(function (m) { cited[m.slice(1, -1)] = true })
    var used = (data.sources || []).filter(function (s) { return cited[String(s.n)] })
    if (used.length) {
      var ol = line(el, "ol", "sources", "")
      ol.setAttribute("aria-label", T.sources)
      used.forEach(function (s) {
        line(ol, "li", "", "[" + s.n + "] " + sourceLabel(s))
      })
    }
  }

  var MESSAGES = T.messages

  function line(parent, tag, className, text) {
    var el = document.createElement(tag)
    el.className = className
    el.textContent = text
    parent.appendChild(el)
    return el
  }

  /* Onay kartı (ADR-046): ziyaretçi kendi oturumunda önerilen yazma işlemini onaylar ya da vazgeçer. Karar
   * aynı soruyla gider; ajan kaldığı yerden sürer. Alan değerleri metin olarak gösterilir (HTML değil). */
  function approvalCard(action) {
    var card = line(log, "div", "approval", "")
    card.setAttribute("role", "group")
    line(card, "p", "approval-title",
      T.approval.replace("{tool}", (action.connection ? action.connection + " › " : "") + action.tool))
    // alt asistanın önerisi (ADR-054)
    if (action.via && action.via.length) line(card, "p", "approval-via", T.via.replace("{name}", action.via.join(" › ")))
    if (action.outcome_unknown_before === true) {    // önceki denemeye cevap gelmedi (CY2)
      var warning = line(card, "p", "approval-warning", "")
      line(warning, "strong", "", T.unknown[0])
      line(warning, "span", "", T.unknown[1])
    }
    var dl = line(card, "dl", "", "")
    Object.keys(action.arguments || {}).forEach(function (k) {
      var v = action.arguments[k]
      line(dl, "dt", "", k)
      line(dl, "dd", "", typeof v === "string" ? v : JSON.stringify(v))
    })
    var buttons = line(card, "div", "approval-actions", "")
    function lock(on) { buttons.querySelectorAll("button").forEach(function (x) { x.disabled = on }) }
    ;[["approve", T.approve], ["reject", T.reject]].forEach(function (pair) {
      var b = line(buttons, "button", pair[0] === "approve" ? "primary" : "secondary", pair[1])
      b.type = "button"
      b.addEventListener("click", function () {
        if (send.disabled) return                          // süren ya da yeni belirteç bekleyen istek var
        lock(true)
        if (warning) warning.remove()
        var done = line(card, "p", "approval-done", pair[0] === "approve" ? T.approved : T.rejected)
        ask({ id: action.id, decision: pair[0] }, function () {      // karar işlenmedi: kart uyarısıyla geri gelir
          done.remove()
          if (warning) card.insertBefore(warning, dl)
          lock(false)
        })
      })
    })
    log.scrollTop = log.scrollHeight
  }

  /* Üretilen dosyalar (ADR-046): belirteçle indirilir (bağlantı başlık taşıyamaz → fetch + blob). */
  function fileList(files) {
    var ul = line(log, "ul", "files", "")
    ul.setAttribute("aria-label", T.files)
    files.forEach(function (f) {
      var b = line(line(ul, "li", "", ""), "button", "", T.download + ": " + f.name)
      b.type = "button"
      b.addEventListener("click", function () {
        fetch("/embed/v1/files/" + encodeURIComponent(f.id), {
          headers: { Authorization: "Bearer " + token }, credentials: "omit",
        }).then(function (r) {
          if (!r.ok) throw new Error("download")
          return r.blob()
        }).then(function (blob) {
          var a = document.createElement("a")
          a.href = URL.createObjectURL(blob)
          a.download = f.name
          document.body.appendChild(a)
          a.click()
          setTimeout(function () { URL.revokeObjectURL(a.href); a.remove() }, 1000)
        }).catch(function () { bubble("err", T.generic) })
      })
    })
  }

  function busy(on) {
    send.disabled = on
    input.disabled = on
    if (!on) input.focus()
  }

  /* Belirteci dolan istek işlenmemiştir: yeni belirteç 6 saniyede gelirse aynısı bir kez yeniden gider (`resent`).
   * Gelmezse ya da o da geçersizse düşer: soru geçmişten çıkar, kart `reopen` ile yeniden açılır. */
  function ask(action, reopen, resent) {
    busy(true)
    var typing = line(log, "p", "typing", T.typing)
    log.scrollTop = log.scrollHeight
    var live = null
    var raw = ""
    var body = { messages: turns.slice(-20) }
    if (action) body.action = action
    stream("/embed/v1/chat/stream", body, function (event) {
      if (event.type === "step") {
        typing.textContent = T.steps[event.tool] || (String(event.tool).indexOf("skill:") === 0 ? T.skill : T.tool)
      } else if (event.type === "status") {
        typing.textContent = event.text + "…"
      } else if (event.type === "queued") {
        typing.textContent = event.position ? T.queued.replace("{n}", String(event.position)) : T.tool // 0: sıra geldi (CAK)
      } else if (event.type === "delta") {
        if (!live) {
          typing.remove()
          live = bubble("bot", "")
          live.setAttribute("aria-busy", "true")
        }
        raw += event.text
        live.textContent = shown(raw)
        log.scrollTop = log.scrollHeight
      }
    }).then(function (data) {
      typing.remove()
      if (live) live.removeAttribute("aria-busy")
      // Onay bekleyen cevap konuşmaya eklenmez: karar aynı soruyla gider (son ileti kullanıcının)
      if (!data.pending_action && data.answer) turns.push({ role: "assistant", content: data.answer })
      answer(data, live)
      if (data.files && data.files.length) fileList(data.files)
      if (data.pending_action) approvalCard(data.pending_action)
      if (data.dry_run && data.dry_run.length) {
        line(log, "p", "dry", T.dry.replace("{tools}", data.dry_run.join(", ")))
      }
    }).catch(function (e) {
      typing.remove()
      if (live) live.remove()
      var expired = e.code === "embed_session_invalid"
      function drop() { if (action) reopen(); else turns.pop() }
      if (expired && !resent && window.parent !== window) {
        setStatus(T.renewing)
        waiting = { resend: function () { ask(action, reopen, true) }, timer: setTimeout(function () {
          waiting = null
          setStatus("")
          drop()
          bubble("err", MESSAGES.embed_session_invalid)
          busy(false)
        }, 6000) }
        window.parent.postMessage({ type: "hisar:token-expired" }, "*")
        return
      }
      if (!action || expired) drop()
      // Kurumun işaretli ret metni aynen (KYR C); yoksa pencerenin kendi metni (tarafa göre; yazmadan sonra yeniden
      // deneme önermeyen hâli, KDT); yoksa sunucunun açıklaması; o da yoksa genel. Kural adı gösterilmez (KSD2 K2).
      var after = e.write && !e.tenant && (T.after_write[e.code + "_" + e.side] || T.after_write[e.code])
      var blocked = e.code === "content_blocked" && (e.tenant || (e.side && MESSAGES["content_blocked_" + e.side]))
      var known = after || blocked || MESSAGES[e.code]
      if (known || !e.write) bubble("err", known || (typeof e.detail === "string" && e.detail.slice(0, 300)) || T.generic)
      if (e.write) bubble("err", e.write)
    }).then(function () {
      if (!waiting) busy(false)
    })
  }

  window.addEventListener("message", function (e) {
    if (e.source !== window.parent || !originAllowed(e.origin)) return
    var data = e.data || {}
    if (data.type === "hisar:token" && typeof data.token === "string" && data.token.indexOf("hes_") === 0) {
      token = data.token
      if (waiting) {
        var resend = waiting.resend
        clearTimeout(waiting.timer)
        waiting = null
        setStatus("")
        resend()
      }
    }
  })

  form.addEventListener("submit", function (e) {
    e.preventDefault()
    var text = input.value.trim()
    if (!text || send.disabled) return
    turns.push({ role: "user", content: text })
    bubble("user", text)
    input.value = ""
    ask()
  })
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault()
      form.requestSubmit()
    }
  })

  api("/embed/v1/session").then(function (s) {
    origins = s.allowed_origins || []
    document.getElementById("title").textContent = s.assistant_name
    // Asistan avatarı (ADR-039): yalnızca sunucunun ürettiği data URL (WebP ya da SVG) kabul edilir
    if (s.avatar && /^data:image\/(webp|svg\+xml);base64,[A-Za-z0-9+/=]+$/.test(s.avatar)) {
      var avatar = document.getElementById("avatar")
      avatar.src = s.avatar
      avatar.hidden = false
      document.querySelector(".logo").hidden = true
    }
  }).catch(function () {
    busy(true)
    setStatus(MESSAGES.embed_session_invalid)
  })
})()
