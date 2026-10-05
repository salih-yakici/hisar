/* Hisar gömme SDK'sı (ADR-020).
 *   <script src="https://api.<alan>/embed/v1/widget.js"></script>
 *   Hisar.mount({ target: "#asistan", lang: "tr", getToken: () => fetch("/hisar-token").then(r => r.json()).then(d => d.token) })
 * lang: "tr" (varsayılan) | "en" — pencerenin dili.
 * getToken müşterinin KENDİ arka ucunu çağırır; o da API anahtarıyla POST /v1/embed/sessions yapar.
 * API anahtarı asla tarayıcıya konmaz. */
(function () {
  "use strict"
  var script = document.currentScript
  var base = new URL(script && script.src ? script.src : location.href).origin

  function mount(opts) {
    opts = opts || {}
    var target = typeof opts.target === "string" ? document.querySelector(opts.target) : opts.target
    if (!target) throw new Error("Hisar: hedef öğe bulunamadı")
    var getToken = opts.getToken || (opts.token ? function () { return opts.token } : null)
    if (!getToken) throw new Error("Hisar: token ya da getToken gerekli")

    var iframe = document.createElement("iframe")
    var lang = opts.lang === "en" ? "en" : "tr"
    iframe.title = opts.title || (lang === "en" ? "Assistant" : "Asistan")
    iframe.referrerPolicy = "no-referrer"
    iframe.style.cssText = "display:block;width:100%;height:" + (opts.height || 560) + "px;border:1px solid rgba(0,0,0,.08);border-radius:14px;background:transparent"

    function onMessage(e) {
      if (e.source !== iframe.contentWindow || e.origin !== base) return
      if (e.data && e.data.type === "hisar:token-expired" && opts.getToken) {
        Promise.resolve(opts.getToken()).then(function (t) {
          iframe.contentWindow.postMessage({ type: "hisar:token", token: t }, base)
        })
      }
    }
    window.addEventListener("message", onMessage)

    Promise.resolve(getToken()).then(function (t) {
      var theme = opts.theme === "light" || opts.theme === "dark" ? "&theme=" + opts.theme : ""
      iframe.src = base + "/embed/v1/frame?t=" + encodeURIComponent(t) + theme + "&lang=" + lang
      target.appendChild(iframe)
    })

    return {
      iframe: iframe,
      destroy: function () {
        window.removeEventListener("message", onMessage)
        iframe.remove()
      },
    }
  }

  window.Hisar = { mount: mount, version: "1" }
})()
